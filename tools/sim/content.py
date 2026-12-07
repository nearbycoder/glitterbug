"""Reads the game's tuning straight out of the C# so the sim always matches the code.

Content.cs is parsed in full (tools, upgrades, buildings, vehicles, station costs, bounty table, goods prices,
achievements, collectible cash). The handful of formula constants that live in other files are also pulled out with
regular expressions, and every value carries the file:line it came from so the report can cite it.
If a pattern stops matching (someone restructured the code) the parser fails loudly instead of guessing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "game" / "Assets" / "Scripts"


@dataclass
class Src:
    """A value and where it lives."""
    value: object
    file: str
    line: int

    def cite(self) -> str:
        return f"{self.file}:{self.line}"


def _read(rel: str) -> list[str]:
    return (SCRIPTS / rel).read_text().splitlines()


def _num(tok: str) -> float:
    tok = tok.strip().rstrip("fFdD")
    return float(tok)


def _val(tok: str):
    tok = tok.strip()
    if tok.startswith('"'):
        return tok.strip('"')
    if tok in ("true", "false"):
        return tok == "true"
    try:
        return _num(tok)
    except ValueError:
        return tok


def _fields(body: str) -> dict:
    """`a = 1, b = .2f, c = "x"` up to `desc =` (descriptions hold commas)."""
    body = body.split("desc =")[0]
    out = {}
    # ids/names may be strings; numbers may be like .17f
    for m in re.finditer(r'(\w+)\s*=\s*("[^"]*"|[-\w.]+)', body):
        out[m.group(1)] = _val(m.group(2))
    return out


def _find(lines: list[str], pattern: str, rel: str, group: int = 1) -> Src:
    rx = re.compile(pattern)
    for i, l in enumerate(lines):
        m = rx.search(l)
        if m:
            return Src(_num(m.group(group)), rel, i + 1)
    raise ValueError(f"pattern not found in {rel}: {pattern}")


@dataclass
class Content:
    tools: list = field(default_factory=list)
    upgrades: list = field(default_factory=list)
    buildings: list = field(default_factory=list)
    vehicles: list = field(default_factory=list)
    achievements: list = field(default_factory=list)
    goods_mult: list = field(default_factory=list)
    bounty: list = field(default_factory=list)
    station_cost: list = field(default_factory=list)
    price_per_kg: float = 1.0
    balloons: int = 120
    wrecks: int = 24
    balloon_cash: tuple = (60, 7, 25)   # a + i % b * c
    wreck_cash: tuple = (400, 120)      # a + i * b
    k: dict = field(default_factory=dict)   # formula constants from other files, as Src
    lines: dict = field(default_factory=dict)  # id -> Src line for Content.cs entries

    def tool(self, id):
        return next(t for t in self.tools if t["id"] == id)

    def up(self, id):
        return next(u for u in self.upgrades if u["id"] == id)

    def bld(self, id):
        return next(b for b in self.buildings if b["id"] == id)

    def veh(self, id):
        return next(v for v in self.vehicles if v["id"] == id)

    def K(self, name) -> float:
        return float(self.k[name].value)


def upgrade_cost(u: dict, lvl: int) -> float:
    """Content.cs UpgradeDef.Cost: Math.Round(cost * grow^lvl / 5) * 5 (C# rounds half to even)."""
    x = u["cost"] * u["grow"] ** lvl / 5
    return round(x) * 5  # Python's round is banker's rounding, like Math.Round


def load() -> Content:
    c = Content()
    rel = "Core/Content.cs"
    L = _read(rel)
    text = "\n".join(L)

    def line_of(s: str) -> int:
        for i, l in enumerate(L):
            if s in l:
                return i + 1
        return 0

    for kind, dest in (("ToolDef", c.tools), ("UpgradeDef", c.upgrades), ("BuildDef", c.buildings), ("VehicleDef", c.vehicles)):
        for m in re.finditer(r"new " + kind + r" \{(.*?)\}", text, re.S):
            f = _fields(m.group(1))
            if "id" not in f:
                continue
            f["_line"] = text[: m.start()].count("\n") + 1
            dest.append(f)
    for t in c.tools:
        t.setdefault("build", False)
        for k in ("halfW", "halfD", "cap", "reach"):
            t.setdefault(k, 0.0)
    for u in c.upgrades:
        u.setdefault("needs", None)
    for b in c.buildings:
        b.setdefault("needs", None)
        b.setdefault("power", 0.0)
        b.setdefault("store", 0)

    def arr(name):
        m = re.search(name + r"\s*=\s*\{([^}]*)\}", text)
        return [_num(x) for x in m.group(1).split(",")], text[: m.start()].count("\n") + 1

    c.goods_mult, gl = arr("GoodsMult")
    c.bounty, bl = arr("Bounty")
    c.station_cost, sl = arr("StationCost")
    c.lines.update(GoodsMult=Src(c.goods_mult, rel, gl), Bounty=Src(c.bounty, rel, bl), StationCost=Src(c.station_cost, rel, sl))
    c.price_per_kg = _find(L, r"PricePerKg\s*=\s*([\d.]+)", rel).value
    m = re.search(r"Balloons\s*=\s*(\d+),\s*Wrecks\s*=\s*(\d+)", text)
    c.balloons, c.wrecks = int(m.group(1)), int(m.group(2))
    m = re.search(r"BalloonCash\(int i\) => ([\d.]+) \+ i % (\d+) \* ([\d.]+)", text)
    c.balloon_cash = (float(m.group(1)), int(m.group(2)), float(m.group(3)))
    c.lines["BalloonCash"] = Src(c.balloon_cash, rel, line_of("BalloonCash(int i)"))
    m = re.search(r"WreckCash\(int i\) => ([\d.]+) \+ i \* ([\d.]+)", text)
    c.wreck_cash = (float(m.group(1)), float(m.group(2)))
    c.lines["WreckCash"] = Src(c.wreck_cash, rel, line_of("WreckCash(int i)"))

    # achievements: A("id", "name", "desc", "icon", s => <expr>, goal, reward)
    for m in re.finditer(r'A\("(\w+)", "[^"]*", "[^"]*", "[^"]*", s => (.*?), ([\d.e]+), ([\d.e]+)\)', text):
        expr = m.group(2)
        g = re.search(r's\.Get\("(\w+)"\)', expr)
        b = re.search(r's\.Built\("(\w+)"\)', expr)
        h = re.search(r's\.Has\("([\w:]+)"\)', expr)
        if g:
            stat = g.group(1)
        elif b:
            stat = "built_" + b.group(1)
        elif h:
            stat = "has_" + h.group(1)
        elif "s.earned" in expr:
            stat = "earned"
        else:
            raise ValueError("unknown achievement expr " + expr)
        c.achievements.append(dict(id=m.group(1), stat=stat, goal=float(m.group(3)), reward=float(m.group(4)),
                                   _line=text[: m.start()].count("\n") + 1))

    # ---------- formula constants from the other files ----------
    k = c.k
    G = _read("World/Glitter.cs")
    k["KgPerPlot"] = _find(G, r"KgPerPlot = ([\d.]+)f?", "World/Glitter.cs")
    k["CleanAt"] = _find(G, r"CleanAt = ([\d.]+)f", "World/Glitter.cs")
    P = _read("World/Planet.cs")
    k["R"] = _find(P, r"const float R = ([\d.]+)", "World/Planet.cs")
    S = _read("Core/State.cs")
    sr = "Core/State.cs"
    k["width_per"] = _find(S, r"WidthMult => 1 \+ ([\d.]+)f", sr)
    k["bins_per"] = _find(S, r"CapMult => 1 \+ ([\d.]+)f", sr)
    k["walk"] = _find(S, r"Walk => ([\d.]+)f", sr)
    k["boots_per"] = _find(S, r"Walk => [\d.]+f \* \(1 \+ ([\d.]+)f", sr)
    k["jet_time"] = _find(S, r"JetTime => ([\d.]+)f", sr)
    k["fuel_per"] = _find(S, r"JetTime => [\d.]+f \* \(1 \+ ([\d.]+)f", sr)
    k["market_per"] = _find(S, r"Market => \(1 \+ ([\d.]+) \*", sr)
    k["bun_per"] = _find(S, r"BunSpeed => 1 \+ ([\d.]+)f", sr)
    k["bug_per"] = _find(S, r"BugSpeed => 1 \+ ([\d.]+)f", sr)
    k["brood_base"] = _find(S, r"Brood => (\d+) \+", sr)
    k["refine_per"] = _find(S, r"RefineSpeed => 1 \+ ([\d.]+)f", sr)
    k["petal_per"] = _find(S, r"PetalPower => 1 \+ ([\d.]+)f", sr)
    PL = _read("Player/Player.cs")
    pr = "Player/Player.cs"
    k["sprint"] = _find(PL, r"sprinting \? ([\d.]+)f : 1\) \* \(sweeping", pr)
    k["sweep_slow"] = _find(PL, r"sweeping \? ([\d.]+)f : 1\);", pr)
    k["jet_speed"] = _find(PL, r"if \(jetting\) spd \*= ([\d.]+)f", pr)
    k["fuel_refill"] = _find(PL, r"grounded \? ([\d.]+)f : [\d.]+f", pr)
    B = _read("World/Bots.cs")
    br = "World/Bots.cs"
    k["BunCap"] = _find(B, r"BunCap = ([\d.]+)", br)
    k["BugCap"] = _find(B, r"BugCap = ([\d.]+)", br)
    k["bun_speed"] = _find(B, r"float spd = ([\d.]+)f \* S\.BunSpeed", br)
    k["bun_mow_mult"] = _find(B, r"Walk\(b, b\.path\[b\.step\], spd \* ([\d.]+)f, dt, false\)\) b\.step\+\+;\s*$", br)
    k["bun_rings"] = _find(B, r"NearDirty\(b\.home\.p\.plot, (\d+), true\)", br)
    k["bun_lane"] = _find(B, r"Mow\(b, p, ([\d.]+)f\);\s*$", br)
    k["bun_idle"] = _find(B, r"b\.t = ([\d.]+)f;\s*$", br)
    k["bug_speed"] = _find(B, r"float spd = ([\d.]+)f \* S\.BugSpeed", br)
    k["bug_fly_mult"] = _find(B, r"spd \* ([\d.]+)f, dt, true\)\) b\.state = Do\.Mow", br)
    k["bug_rings"] = _find(B, r"NearDirty\(b\.home\.p\.plot, (\d+) \+", br)
    k["bug_rings_per"] = _find(B, r'S\.Lvl\("bugwings"\) \* ([\d.]+)f\)', br)
    # the second Mow(b, p, lane) call is the bug's
    lanes = [(i, l) for i, l in enumerate(B) if re.search(r"Mow\(b, p, [\d.]+f\);", l)]
    k["bug_lane"] = Src(_num(re.search(r"Mow\(b, p, ([\d.]+)f\)", lanes[1][1]).group(1)), br, lanes[1][0] + 1)
    k["bug_lob"] = _find(B, r"if \(b\.t < ([\d.]+)f\) break;", br)
    k["catcher_range"] = _find(B, r"NearestCatcher\(b\.pos, ([\d.]+)\)", br)
    N = _read("World/Net.cs")
    nr = "World/Net.cs"
    k["sift_rate"] = _find(N, r"Mathf\.Min\(n\.glitter, ([\d.]+)f \* S\.RefineSpeed", nr)
    k["fuse_rate"] = _find(N, r"n\.sequins\), ([\d.]+)f \* S\.RefineSpeed", nr)
    k["bulb_cap"] = _find(N, r"energyCap \+= ([\d.]+)", nr)
    k["launch_every"] = _find(N, r"n\.launchT = ([\d.]+);", nr)
    W = _read("World/World.cs")
    wr = "World/World.cs"
    k["cannon_use_r"] = _find(W, r"AddUse\(st\.Mouth, ([\d.]+)f", wr)
    k["magnet_r"] = _find(W, r"sqrMagnitude < (\d+) \* \d+ && Game\.I\.S\.rack\.Count", wr)
    k["swish_bonus"] = _find(W, r"float bonus = f\.byPlayer \? ([\d.]+)f", wr)
    k["car_unload_r"] = _find(W, r"sqrMagnitude < (\d+) \* \d+ \? c\.load", wr)
    k["base_clear_r"] = _find(W, r"Planet\.I\.Near\(d, (\d+), near\)", wr)
    k["cannon_off_base"] = _find(W, r"Offset\(d, i == 0 \? (\d+) : (\d+), 0\)", wr, 1)
    k["cannon_off"] = _find(W, r"Offset\(d, i == 0 \? (\d+) : (\d+), 0\)", wr, 2)
    V = _read("World/Vehicles.cs")
    k["veh_sprint"] = _find(V, r"In\.Sprint \? ([\d.]+)f : 1", "World/Vehicles.cs")
    SK = _read("World/Sky.cs")
    k["day_len"] = _find(SK, r"DayLength = ([\d.]+)", "World/Sky.cs")
    return c


def apply_overrides(c: Content, ov: dict) -> Content:
    """What-if values without touching the C#. Keys: tool.<id>.<field>, up.<id>.<field>, bld.<id>.<field>,
    veh.<id>.<field>, ach.<id>.reward|goal, k.<constant>, arr.<goods_mult|bounty|station_cost|balloon_cash|wreck_cash>."""
    for key, val in ov.items():
        if key.startswith("_"):
            continue
        parts = key.split(".")
        kind = parts[0]
        if kind == "tool":
            c.tool(parts[1])[parts[2]] = val
        elif kind == "up":
            c.up(parts[1])[parts[2]] = val
        elif kind == "bld":
            c.bld(parts[1])[parts[2]] = val
        elif kind == "veh":
            c.veh(parts[1])[parts[2]] = val
        elif kind == "ach":
            next(a for a in c.achievements if a["id"] == parts[1])[parts[2]] = val
        elif kind == "k":
            c.k[parts[1]] = Src(val, "override", 0)
        elif kind == "arr":
            setattr(c, parts[1], tuple(val) if parts[1] in ("balloon_cash", "wreck_cash") else list(val))
        else:
            raise KeyError(key)
    return c


if __name__ == "__main__":
    c = load()
    for t in c.tools:
        print(t)
    for u in c.upgrades:
        print(u["id"], [upgrade_cost(u, l) for l in range(int(u["max"]))])
    for b in c.buildings:
        print(b)
    for v in c.vehicles:
        print(v)
    for a in c.achievements:
        print(a)
    for n, s in c.k.items():
        print(f"{n:16} {s.value:>8}  {s.cite()}")
