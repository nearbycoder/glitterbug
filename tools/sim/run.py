"""Run the GLITTERBUG economy sim and print a pacing report.

    uv run run.py                       # current numbers, intended station layout
    uv run run.py --as-coded            # W/S/E stations where Planet.cs actually puts them (all on one spot)
    uv run run.py --log                 # every purchase as it happens
    uv run run.py --json out.json       # timeline + purchases for plotting
    uv run run.py --seeds 5             # spread over random seeds (collectible spots, spot sampling)
"""
from __future__ import annotations

import argparse
import json
import statistics
import time

import content
from sim import Assume, Sim, relaxed

MILESTONES = [  # (label, key in Sim.first)
    ("Hex Wrench", "wrench"), ("first hutch", "hutch"), ("Push Broom", "pushbroom"), ("Wide Broom", "widebroom"),
    ("first station repair", "station"), ("Garage", "garage"), ("Puff Scooter", "v:scooter"), ("first Sifter", "sifter"),
    ("first hive", "hive"), ("Mega Broom", "megabroom"), ("Hoovercraft", "v:hoover"), ("first Fuser", "fuser"),
    ("Glitter Vac", "vac"), ("Big Bertha", "v:bertha"),
]
PCTS = [5, 10, 25, 50, 75, 90, 99, 100]


def fmt(t):
    if t is None:
        return "never"
    return f"{t / 60:.1f} min"


def milestones(s: Sim) -> dict:
    out = {}
    buys = [p for p in s.purchases if p[3] not in ("reward", "note")]
    out["first purchase"] = buys[0][0] if buys else None
    for name, key in MILESTONES:
        out[name] = s.first.get(key)
    for pc in PCTS:
        out[f"{pc}% clean"] = next((r["t"] for r in s.timeline if r["pct"] >= pc - 1e-9), None)
    if s.n_clean >= s.P.n:
        out["100% clean"] = s.t
    return out


def gaps(s: Sim, early_end=60 * 60):
    """Stretches with nothing bought (rewards don't count)."""
    buys = [p[0] for p in s.purchases if p[3] not in ("reward", "note")]
    pts = [0.0] + buys + [s.t]
    out = []
    for a, b in zip(pts, pts[1:]):
        limit = 4 * 60 if a < early_end else 12 * 60
        if b - a > limit:
            pct_a = next((r["pct"] for r in s.timeline if r["t"] >= a), 100)
            pct_b = next((r["pct"] for r in s.timeline if r["t"] >= b), 100)
            out.append((a, b, pct_a, pct_b))
    return out


def never_bought(s: Sim):
    c = s.c
    names = []
    for t in c.tools:
        if t["cost"] > 0 and t["id"] not in s.owned:
            names.append(f"tool {t['id']} (${t['cost']:,.0f})")
    for u in c.upgrades:
        if s.lvl[u["id"]] < u["max"]:
            names.append(f"{u['id']} {s.lvl[u['id']]}/{int(u['max'])}")
    for v in c.vehicles:
        if "v:" + v["id"] not in s.owned:
            names.append(f"vehicle {v['id']} (${v['cost']:,.0f})")
    for b in ("sifter", "fuser", "sunflower", "bulb", "catcher", "hive", "hutch", "garage", "pad"):
        if b not in s.ever:
            names.append(f"building {b}")
    for i, o in enumerate(s.open):
        if not o:
            names.append(f"station {['BASE', 'WEST', 'SOUTH', 'EAST'][i]} (${c.station_cost[i]:,.0f})")
    return names


def phases(s: Sim):
    """Purchases per 10-minute block, and how many minutes of income the money on hand was worth."""
    out = []
    end = s.t
    blk = 0
    while blk * 600 < end:
        a, b = blk * 600, (blk + 1) * 600
        n = sum(1 for p in s.purchases if a <= p[0] < b and p[3] not in ("reward", "note"))
        tl = [r for r in s.timeline if a <= r["t"] < b]
        pct = tl[-1]["pct"] if tl else 100
        inc = (sum(x["income"] for x in tl) / len(tl)) if tl else 0
        out.append((a / 60, b / 60, n, pct, inc, tl[-1]["money"] if tl else 0, tl[-1]["hives"] if tl else 0,
                    tl[-1]["hutches"] if tl else 0))
        blk += 1
    return out


def report(s: Sim, title="", show_buys=True) -> str:
    L = []
    m = milestones(s)
    L.append(f"### {title}\n")
    L.append(f"Total time to 100%: **{fmt(s.t if s.n_clean >= s.P.n else None)}** "
             f"(sim stopped at {s.t / 60:.1f} min, {s.pct():.1f}% clean). Earned ${s.earned:,.0f}.\n")
    L.append("| milestone | time |\n|---|---|")
    for k, v in m.items():
        L.append(f"| {k} | {fmt(v)} |")
    L.append("")
    ps = phases(s)
    L.append("| minutes | buys | % clean at end | income $/s | cash on hand | hives | hutches |\n|---|---|---|---|---|---|---|")
    for a, b, n, pct, inc, money, hv, hu in ps:
        L.append(f"| {a:.0f}-{b:.0f} | {n} | {pct:.1f} | {inc:,.1f} | {money:,.0f} | {hv} | {hu} |")
    L.append("")
    g = gaps(s)
    L.append("Dead zones (nothing bought for >4 min in the first hour, >12 min after):")
    if not g:
        L.append("- none")
    for a, b, pa, pb in g:
        L.append(f"- {a / 60:.1f} to {b / 60:.1f} min ({(b - a) / 60:.1f} min), {pa:.1f}% to {pb:.1f}% clean")
    L.append("")
    L.append("Never bought: " + (", ".join(never_bought(s)) or "nothing"))
    L.append("")
    st = s.stat
    L.append(f"Plots by player {st.get('plots_me', 0):,.0f}, by robots {st.get('plots_bots', 0):,.0f}; relocations "
             f"{st.get('relocations', 0):,.0f}, refunds {st.get('refunds', 0):,.0f}; balloons {int(s.got_b.sum())}/{len(s.got_b)}, "
             f"wrecks {int(s.got_w.sum())}/{len(s.got_w)}; achievements {len(s.done)}/{len(s.c.achievements)}.")
    rewards = sum(-p[2] for p in s.purchases if p[3] == "reward")
    L.append(f"Achievement rewards paid: ${rewards:,.0f}.")
    if show_buys:
        L.append("\n<details><summary>Purchase log</summary>\n\n| min | % | item | cost |\n|---|---|---|---|")
        for t, label, cost, cat in s.purchases:
            pct = next((r["pct"] for r in s.timeline if r["t"] >= t), 100)
            L.append(f"| {t / 60:.1f} | {pct:.1f} | {label} | {'+' if cost < 0 else ''}{abs(cost):,.0f} |")
        L.append("\n</details>")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-coded", action="store_true", help="put W/S/E stations where Planet.cs:31-33 really does")
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--json")
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--explorer", action="store_true", help="open with a run round every wreck and balloon")
    ap.add_argument("--relaxed", action="store_true", help="a less optimal player (see sim.relaxed)")
    ap.add_argument("--overrides", help="JSON of what-if values, e.g. baseline_before.json (see content.apply_overrides)")
    args = ap.parse_args()
    ov = json.load(open(args.overrides)) if args.overrides else {}
    runs = []
    for seed in range(1, args.seeds + 1):
        t0 = time.time()
        c = content.apply_overrides(content.load(), ov)
        a = relaxed() if args.relaxed else Assume()
        a.stations_as_coded, a.explorer = args.as_coded, args.explorer
        s = Sim(c, a, seed=seed, log=args.log).run()
        runs.append(s)
        if not args.quiet:
            print(report(s, f"seed {seed}{' (stations as coded)' if args.as_coded else ''}", show_buys=not args.log))
            print(f"\n(sim took {time.time() - t0:.1f} s)\n")
    if args.seeds > 1:
        ms = [milestones(s) for s in runs]
        print(f"| milestone | median | min | max | runs reaching it |\n|---|---|---|---|---|")
        for k in ms[0]:
            vals = [m[k] for m in ms if m[k] is not None]
            if not vals:
                print(f"| {k} | never | | | 0/{len(ms)} |")
                continue
            med = statistics.median([m[k] if m[k] is not None else 1e9 for m in ms])
            print(f"| {k} | {fmt(med) if med < 1e9 else 'never'} | {fmt(min(vals))} | {fmt(max(vals))} | {len(vals)}/{len(ms)} |")
    if args.json:
        s = runs[0]
        json.dump(dict(timeline=s.timeline, purchases=s.purchases, milestones=milestones(s)), open(args.json, "w"), indent=1,
                  default=float)


if __name__ == "__main__":
    main()
