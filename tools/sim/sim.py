"""The economy and pacing simulation: one competent player, a fresh save, until Pompom is 100% clean.

The world is the real plot graph (planet.py). Glitter is tracked per plot. Bots run event by event with the timings
their state machines in World/Bots.cs produce; the player runs trip by trip (sweep, carry, fire). Prices, stats and
formulas come from content.py, which parses the C#. Everything the code can't tell us (how well a person sweeps, how
long a menu takes) is a named assumption in `Assume` below, so it can be argued with.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

import numpy as np

from content import Content, upgrade_cost
from planet import Planet, hex_mow_path


@dataclass
class Assume:
    """Player-skill and layout assumptions. None of these are in the game code."""
    foot_eff: float = .75        # share of the brush's width that becomes new clean ground (overlap, swing, edges, 99% mop-up)
    veh_eff: float = .75         # same for ride-ons (driven in spirals round a cannon, so few U-turns)
    pack_time: float = .6        # s per manual pack (right click) without Auto-Pack
    deliver_time: float = 2.5    # s at the cannon per trip (press E, watch the shot)
    car_overhead: float = 4.0    # s per car trip (get in/out)
    build_time: float = 6.0      # s to aim and place one building
    reloc_cap: float = 45.0      # s, most a single relocation walk costs (teleport + walk)
    hutches_per_pad: int = 4     # hutches chained to one Launch Pad
    hutch_cap: int = 12          # most hutches a person keeps moving along the frontier
    jet_share: float = .8        # how much of the ideal jet speed-up a player gets while travelling
    light_day: float = .85       # mean sunflower light while the sun is up (Net.cs:374 clamp01(dot*2.5+.15))
    day_frac: float = .53        # share of a day with light > 0 at a typical spot (Sky.cs:68-72 orbit)
    refine_bug_share: float = .25  # share of Glitterbug jars that land in a refining network's Catcher (45 m range)
    balloon_hold: float = 1.5    # s, untie (Collect.cs:81 holdTime .9 + stop)
    wreck_hold: float = 3.5      # s, survey (Collect.cs:65 holdTime 2.5 + stop)
    detour: float = 20.0         # s to fetch a collectible in ground the bots cleaned
    spot_chance: float = .35     # chance you notice such a collectible without the Party Radar
    swish_no_magnet: float = .5  # share of rack jars thrown in for a Swish! before the Cannon Magnet
    qol_frac_money: float = .2   # buy fun/QoL items when they cost under this share of cash...
    qol_income_s: float = 150.0  # ...and under this many seconds of income
    horizon_k: float = 1.0       # skip buys whose payback exceeds this x the estimated time left
    stations_as_coded: bool = False  # True: W/S/E share one spot (Planet.cs:31-33 as written)
    max_minutes: float = 900.0
    shop_every: int = 1          # visit the locker every Nth trip
    explorer: bool = False       # True: spend the opening minutes running a tour of all wrecks and balloons


def relaxed() -> Assume:
    """A less optimal person: sloppier lanes, slower building, a pause at the locker, and they shop every other trip."""
    return Assume(foot_eff=.6, veh_eff=.6, build_time=10, deliver_time=5, car_overhead=7, detour=30, shop_every=2)


QOL = {"spring", "jet", "fuel", "arm"}   # no economic effect in the sim beyond the jetpack's travel speed-up


@dataclass
class Bot:
    kind: str           # "bun" or "bug"
    home: "Bld"
    plot: int = -1
    at: int = -1        # last plot (for flight distance)
    busy: bool = False
    ver: int = 0


@dataclass
class Bld:
    kind: str
    plot: int
    bots: list = field(default_factory=list)
    idle_since: float = -1


class Sim:
    def __init__(self, c: Content, a: Assume | None = None, seed=1, log=False):
        self.c, self.a = c, a or Assume()
        self.rng = np.random.default_rng(seed)
        K = c.K
        self.P = Planet(K("R"), K("base_clear_r"), K("cannon_off_base"), K("cannon_off"), self.a.stations_as_coded,
                        balloons=c.balloons, wrecks=c.wrecks)
        P = self.P
        self.kgp = K("KgPerPlot")
        self.rho = self.kgp / P.area
        self.kg = np.full(P.n, self.kgp)
        self.clean = P.reserved.copy()
        self.kg[self.clean] = 0
        self.claimed = np.zeros(P.n, bool)
        self.occ = P.reserved.copy()          # Net.cs:46 station rings can't be built on
        self.n_clean = int(self.clean.sum())
        self.t = 0.0
        self.money = 0.0
        self.earned = 0.0
        self.lvl = {u["id"]: 0 for u in c.upgrades}
        self.owned = {"toothbrush"}
        self.ever = set()
        self.open = [True, False, False, False]
        self.blds: list[Bld] = []
        self.bots: list[Bot] = []
        self.heap = []
        self.ref = dict(sifter=0, fuser=0, sunflower=0, bulb=0, catcher=0)
        self.pads = 0
        self.stat = {}
        self.done = set()
        self.first = {}       # first time each building / vehicle / station appeared
        self.purchases = []   # (t, label, cost, cat)
        self.timeline = []    # per minute
        self.next_rec = 0.0
        self.balloon_at = {}
        for i, p in enumerate(P.balloon_plot):
            self.balloon_at.setdefault(int(p), []).append(("b", i))
        for i, p in enumerate(P.wreck_plot):
            self.balloon_at.setdefault(int(p), []).append(("w", i))
        self.backlog = []     # collectibles in bot-cleaned ground, not yet fetched
        self.got_b = np.zeros(c.balloons, bool)
        self.got_w = np.zeros(c.wrecks, bool)
        self.ptr = [0, 0, 0, 0]  # per-station first possibly-dirty index in its distance order
        self.mow_bun = hex_mow_path(P.area, K("bun_lane"))
        self.mow_bug = hex_mow_path(P.area, K("bug_lane"))
        self.log = log
        self.player_kg_rate = 0.0
        self.last_trip = None
        # collectibles inside the pre-cleaned station grounds are picked up on the first walk out
        for p in np.where(self.clean)[0]:
            for kind, i in self.balloon_at.get(int(p), []):
                self.backlog.append((kind, i, int(p)))

    # ------------------------------------------------------------------ derived stats (Core/State.cs:101-116)
    def L(self, id):
        return self.lvl[id]

    def width_mult(self, lv=None):
        return 1 + self.c.K("width_per") * (lv or self.lvl)["width"]

    def cap_mult(self, lv=None):
        return 1 + self.c.K("bins_per") * (lv or self.lvl)["bins"]

    def market(self, lv=None):
        return 1 + self.c.K("market_per") * (lv or self.lvl)["market"]

    def bounty(self, lv=None):
        b = self.c.bounty
        return b[min((lv or self.lvl)["bounty"], len(b) - 1)]

    def bun_speed(self, lv=None):
        return 1 + self.c.K("bun_per") * (lv or self.lvl)["bunturbo"]

    def bug_speed(self, lv=None):
        return 1 + self.c.K("bug_per") * (lv or self.lvl)["bugwings"]

    def brood(self, lv=None):
        return int(self.c.K("brood_base")) + (lv or self.lvl)["bugbrood"]

    def bug_rings(self, lv=None):
        # Bots.cs:244 9 + Mathf.RoundToInt(lvl * 2.5f); Unity rounds half to even
        return int(self.c.K("bug_rings")) + int(round((lv or self.lvl)["bugwings"] * self.c.K("bug_rings_per")))

    def walk(self, lv=None):
        return self.c.K("walk") * (1 + self.c.K("boots_per") * (lv or self.lvl)["boots"])

    def run_speed(self, lv=None):
        lv = lv or self.lvl
        v = self.walk(lv) * self.c.K("sprint")
        if lv["jet"] > 0:
            fly = self.c.K("jet_time") * (1 + self.c.K("fuel_per") * lv["fuel"])
            share = fly / (fly + 1 / self.c.K("fuel_refill"))
            v *= 1 + (self.c.K("jet_speed") - 1) * share * self.a.jet_share
        return v

    # ------------------------------------------------------------------ requirements (State.Met, State.cs:92-98)
    def met(self, need):
        if not need:
            return True
        if need.startswith("b:"):
            return need[2:] in self.ever
        if need in self.lvl:
            return self.lvl[need] > 0
        return need in self.owned

    # ------------------------------------------------------------------ the frontier
    def frontier(self, kg_need, open_=None, take=False):
        """Nearest dirty, unclaimed plots to the best open cannon, until kg_need. Returns (station, plots, d_first, d_last)."""
        open_ = open_ or self.open
        best = None
        for s in range(4):
            if not open_[s]:
                continue
            o = self.P.order[s]
            while self.ptr[s] < len(o) and self.clean[o[self.ptr[s]]]:
                self.ptr[s] += 1
            i = self.ptr[s]
            while i < len(o) and (self.clean[o[i]] or self.claimed[o[i]]):
                i += 1
            if i >= len(o):
                continue
            d0 = self.P.cannon_dist[s][o[i]]
            if best is None or d0 < best[1]:
                best = (s, d0, i)
        if best is None:
            return None
        s, d0, i = best
        o = self.P.order[s]
        plots, got = [], 0.0
        while i < len(o) and got < kg_need:
            p = o[i]
            if not self.clean[p] and not self.claimed[p]:
                plots.append(p)
                got += self.kg[p]
            i += 1
        dl = self.P.cannon_dist[s][plots[-1]]
        return s, plots, d0, dl

    # ------------------------------------------------------------------ player trips
    def foot_plan(self, lv=None, owned=None, d=None):
        """Which tools to fill and how long it takes. Returns (kg, sweep_s, kg_rack_jars)."""
        lv, owned = lv or self.lvl, owned or self.owned
        tools = [t for t in self.c.tools if t["id"] in owned and not t["build"]]
        wm, cm = self.width_mult(lv), self.cap_mult(lv)
        v_sweep = self.walk(lv) * self.c.K("sweep_slow")

        def rate(t):
            return self.rho * 2 * t["halfW"] * wm * self.a.foot_eff * v_sweep

        tools.sort(key=rate, reverse=True)
        best = tools[0]
        rack = 1 + lv["rack"]
        kg = best["cap"] * cm * (rack + 1)
        s = kg / rate(best) + (0 if lv["autopack"] else rack * self.a.pack_time)
        jars = best["cap"] * cm * rack
        travel = d if d is not None else 0
        for t in tools[1:]:
            r = rate(t)
            if r * 1.0 > kg / (s + travel + self.a.deliver_time):
                kg += t["cap"] * cm
                s += t["cap"] * cm / r
        return kg, s, jars

    def car_plan(self, vid, lv=None):
        v = self.c.veh(vid)
        lv = lv or self.lvl
        speed = v["speed"] * self.c.K("veh_sprint")
        rate = self.rho * 2 * v["halfW"] * self.width_mult(lv) * self.a.veh_eff * speed
        kg = v["cap"] * self.cap_mult(lv)
        return kg, kg / rate, speed

    def trip_options(self, lv=None, owned=None, open_=None):
        """Every way to do the next trip, with its estimated $/s. Uses the live frontier."""
        lv, owned, open_ = lv or self.lvl, owned or self.owned, open_ or self.open
        out = []
        M, B = self.market(lv), self.bounty(lv)
        swish = (self.c.K("swish_bonus") - 1) * (1 if lv["magnet"] else self.a.swish_no_magnet)
        use_r = self.c.K("cannon_use_r")
        # foot
        kg, s, jars = self.foot_plan(lv, owned)
        f = self.frontier(kg, open_)
        if f is None:
            return []
        st, plots, d0, dl = f
        travel = (max(0, d0 - use_r) + max(0, dl - use_r)) / self.run_speed(lv)
        kg, s, jars = self.foot_plan(lv, owned, travel)
        T = s + travel + self.a.deliver_time
        kg = min(kg, sum(self.kg[p] for p in plots))
        money = kg * M + jars * M * swish + kg / self.kgp * B
        out.append(dict(mode="foot", kg=kg, T=T, rate=money / T, travel=travel, d0=d0, dl=dl, jars=jars))
        if "garage" in self.ever:
            r = self.c.K("car_unload_r")
            for v in self.c.vehicles:
                if "v:" + v["id"] not in owned:
                    continue
                kg, s, speed = self.car_plan(v["id"], lv)
                f = self.frontier(kg, open_)
                st, plots, d0, dl = f
                kg = min(kg, sum(self.kg[p] for p in plots))
                travel = (max(0, d0 - r) + max(0, dl - r)) / speed
                T = s * kg / self.car_plan(v["id"], lv)[0] + travel + self.a.car_overhead + self.a.deliver_time
                money = kg * M + kg / self.kgp * B
                out.append(dict(mode=v["id"], kg=kg, T=T, rate=money / T, travel=travel, d0=d0, dl=dl, jars=0))
        return out

    def player_income(self, **kw):
        o = self.trip_options(**kw)
        return max((x["rate"] for x in o), default=0.0)

    # ------------------------------------------------------------------ bots (World/Bots.cs)
    def bun_time(self, home, plot, lv=None):
        bs = self.bun_speed(lv)
        spd = self.c.K("bun_speed") * bs
        mow = spd * self.c.K("bun_mow_mult")
        cap = self.c.K("BunCap") * bs
        kg = self.kg[plot]
        frac = kg / self.kgp
        d = max(1.0, self.P.arc(home, plot) - 1.6)      # door is 1.6 m in front of the hutch (Bots.cs:208)
        trips = max(1, math.ceil(kg / cap - 1e-6))
        return (self.c.K("bun_idle") + d / spd + self.mow_bun * frac / mow + trips * d / spd
                + (trips - 1) * (d / spd + 2.5 / mow)), kg

    def bug_time(self, frm, plot, lv=None):
        spd = self.c.K("bug_speed") * self.bug_speed(lv)
        fly = spd * self.c.K("bug_fly_mult")
        frac = self.kg[plot] / self.kgp
        d = self.P.arc(frm, plot)
        return .3 + d / fly + self.mow_bug * frac / spd + self.c.K("bug_lob"), self.kg[plot]

    def bot_pick(self, b: Bot):
        home = b.home.plot
        k = int(self.c.K("bun_rings")) if b.kind == "bun" else self.bug_rings()
        r = self.P.rings(home, k)
        ok = ~(self.clean[r] | self.claimed[r] | self.occ[r])
        i = int(np.argmax(ok))
        return int(r[i]) if ok[i] else -1

    def bot_start(self, b: Bot, now):
        p = self.bot_pick(b)
        if p < 0:
            b.busy = False
            b.plot = -1
            if b.home.idle_since < 0 and all(not x.busy for x in b.home.bots):
                b.home.idle_since = now
            return
        b.plot = p
        self.claimed[p] = True
        if b.kind == "bun":
            dt, _ = self.bun_time(b.home.plot, p)
        else:
            dt, _ = self.bug_time(b.at if b.at >= 0 else b.home.plot, p)
        b.busy = True
        b.ver += 1
        b.home.idle_since = -1
        heapq.heappush(self.heap, (now + dt, id(b), b.ver, b))

    def bot_done(self, b: Bot, now):
        p = b.plot
        self.claimed[p] = False
        if not self.clean[p]:
            self.finish_plot(p, who=1, now=now)
        b.at = p
        b.plot = -1
        self.bot_start(b, now)

    # ------------------------------------------------------------------ cleaning and money
    def earn(self, v):
        self.money += v
        self.earned += v

    def sell(self, kg, goods=0, bonus=1.0):
        if kg <= 0:
            return 0
        v = kg * self.c.price_per_kg * self.c.goods_mult[goods] * self.market() * bonus
        self.inc("kg", kg)
        self.earn(v)
        return v

    def finish_plot(self, p, who, now):
        """Glitter.Finish + Game.OnCleared (Game.cs:74-88): sell the glitter, pay the bounty."""
        kg = self.kg[p]
        self.kg[p] = 0
        self.clean[p] = True
        self.n_clean += 1
        if who == 1:
            self.sell(kg)
            self.bot_kg += kg
            self.inc("plots_bots")
        else:
            self.inc("plots_me")
        self.earn(self.bounty())
        self.stat["pct"] = math.floor(self.n_clean / self.P.n * 1000) / 10
        for kind, i in self.balloon_at.get(p, []):
            if who == 0:
                self.collect(kind, i)
                self.player_time += self.a.balloon_hold if kind == "b" else self.a.wreck_hold
            else:
                self.backlog.append((kind, i, p))

    def collect(self, kind, i):
        if kind == "b":
            if self.got_b[i]:
                return
            self.got_b[i] = True
            a, m, c = self.c.balloon_cash
            self.earn(a + i % m * c)
            self.inc("balloons")
        else:
            if self.got_w[i]:
                return
            self.got_w[i] = True
            a, b = self.c.wreck_cash
            self.earn(a + i * b)
            self.inc("wrecks")

    def inc(self, k, v=1.0):
        self.stat[k] = self.stat.get(k, 0) + v

    # ------------------------------------------------------------------ time
    def advance(self, dt):
        end = self.t + dt
        while self.heap and self.heap[0][0] <= end:
            tt, _, ver, b = heapq.heappop(self.heap)
            if ver != b.ver or not b.busy:
                continue
            self.t = tt
            self.record()
            self.bot_done(b, tt)
        self.t = end
        self.record()

    def record(self):
        while self.t >= self.next_rec:
            self.timeline.append(dict(t=self.next_rec, pct=self.n_clean / self.P.n * 100, money=self.money, earned=self.earned,
                                      bots=sum(1 for b in self.bots), hives=self.count("hive"), hutches=self.count("hutch"),
                                      income=(self.earned - self._last_earned) / 60 if hasattr(self, "_last_earned") else 0,
                                      est=getattr(self, "income_est", 0)))
            self._last_earned = self.earned
            self.next_rec += 60

    def count(self, kind):
        return sum(1 for b in self.blds if b.kind == kind)

    # ------------------------------------------------------------------ refining (World/Net.cs:366-413)
    def refine_sat(self, ref, lv):
        pp = 1 + self.c.K("petal_per") * lv["petals"]
        use = 2 * ref["sifter"] + 4 * ref["fuser"]   # Content.cs BuildDef.power
        if use <= 0:
            return 0
        p_day = ref["sunflower"] * self.c.bld("sunflower")["power"] * pp * self.a.light_day
        day_sat = min(1, p_day / use)
        day_s = self.c.K("day_len") * self.a.day_frac
        night_s = self.c.K("day_len") - day_s
        stored = min(ref["bulb"] * self.c.K("bulb_cap"), max(0, p_day - use) * day_s)
        night_sat = min(1, stored / (use * night_s))
        return self.a.day_frac * day_sat + (1 - self.a.day_frac) * night_sat

    def net_cap(self, ref=None):
        """Store of the refining network (Content.cs BuildDef.store, summed in Net.cs:340): what one trip can drop in."""
        ref = ref or self.ref
        b = self.c.bld
        return (b("pad")["store"] + ref["catcher"] * b("catcher")["store"]
                + ref["sifter"] * b("sifter")["store"] + ref["fuser"] * b("fuser")["store"])

    def refine_gain(self, ref=None, lv=None, supply=None):
        """Extra $/s from refining: sifters turn glitter (x1) into sequins (x3), fusers turn 1 glitter + 1 sequin into
        2 gems (x7). `supply` is glitter kg/s reaching the refining network."""
        ref, lv = ref or self.ref, lv or self.lvl
        if supply is None:
            trip = self.last_trip["T"] if self.last_trip else 120
            foot = self.player_kg_rate * min(1, self.net_cap(ref) / max(1, self.player_kg_rate * trip))
            supply = foot + self.a.refine_bug_share * self.bot_kg_rate_est(lv)
        sat = self.refine_sat(ref, lv)
        rs = 1 + self.c.K("refine_per") * lv["refine"]
        s = min(ref["sifter"] * self.c.K("sift_rate") * rs * sat, supply)
        f = min(ref["fuser"] * self.c.K("fuse_rate") * rs * sat, s, max(0, supply - s))
        g = self.c.goods_mult
        gain = s * (g[1] - g[0]) + f * (2 * g[2] - g[0] - g[1])
        return gain * self.c.price_per_kg * self.market(lv), s, f

    # ------------------------------------------------------------------ income estimates for the buyer
    def bun_rate(self, lv=None, d=8.0):
        bs = self.bun_speed(lv)
        spd = self.c.K("bun_speed") * bs
        mow = spd * self.c.K("bun_mow_mult")
        cap = self.c.K("BunCap") * bs
        trips = math.ceil(self.kgp / cap - 1e-6)
        T = self.c.K("bun_idle") + d / spd + self.mow_bun / mow + trips * d / spd + (trips - 1) * (d / spd + 2.5 / mow)
        return 1 / T  # plots per second

    def bug_rate(self, lv=None, d=7.0):
        spd = self.c.K("bug_speed") * self.bug_speed(lv)
        T = .3 + d / (spd * self.c.K("bug_fly_mult")) + self.mow_bug / spd + self.c.K("bug_lob")
        return 1 / T

    def plot_value(self, lv=None):
        return self.kgp * self.c.price_per_kg * self.market(lv) + self.bounty(lv)

    def bot_kg_rate_est(self, lv=None):
        n_bun = sum(1 for b in self.bots if b.kind == "bun" and b.busy)
        n_bug = sum(1 for b in self.bots if b.kind == "bug" and b.busy)
        return self.kgp * (n_bun * self.bun_rate(lv) + n_bug * self.bug_rate(lv))

    def bots_income(self, lv=None, extra_bugs=0, extra_buns=0):
        lv = lv or self.lvl
        n_bun = sum(1 for b in self.bots if b.kind == "bun" and b.busy) + extra_buns
        n_bug = sum(1 for b in self.bots if b.kind == "bug" and b.busy) + extra_bugs
        return self.plot_value(lv) * (n_bun * self.bun_rate(lv) + n_bug * self.bug_rate(lv))

    def income(self, lv=None, owned=None, open_=None, ref=None):
        lv = lv or self.lvl
        p = self.player_income(lv=lv, owned=owned, open_=open_)
        b = self.bots_income(lv)
        g = self.refine_gain(ref=ref, lv=lv)[0] if (ref or self.ref)["sifter"] else 0
        return p + b + g

    # ------------------------------------------------------------------ building spots
    def best_spot(self, rings, avoid_cover=True, near_station=False, near=-1, radius=60.0):
        """A clean, free plot with the most dirty plots within `rings`, preferring ground no other building covers.
        near: only look within `radius` metres of that plot (moving a hutch along the frontier)."""
        P = self.P
        free = self.clean & ~self.occ
        if near >= 0:
            free = free & (P.dir @ P.dir[near] > math.cos(radius / P.R))
        dirty = ~self.clean
        if not dirty.any():
            return -1, 0
        # frontier: free clean plots with a dirty neighbour (cheap test via the plot graph)
        cand = np.where(free)[0]
        if len(cand) == 0:
            return -1, 0
        fr = cand[dirty[P.nbarr[cand]].any(1)]
        if len(fr) == 0:
            fr = cand
        if len(fr) > 500:
            fr = list(self.rng.choice(fr, 500, replace=False))
        fr = np.array(fr)
        cosr = math.cos(P.ring_radius(rings) / P.R)
        covered = np.zeros(P.n, bool)
        if avoid_cover:
            for b in self.blds:
                if b.kind in ("hutch", "hive") and b.idle_since < 0:
                    k = int(self.c.K("bun_rings")) if b.kind == "hutch" else self.bug_rings()
                    covered[P.rings(b.plot, k)] = True
        free_dirty = np.where(dirty & ~covered & ~self.claimed)[0]
        other_dirty = np.where(dirty & (covered | self.claimed))[0]
        near = (P.dir[fr] @ P.dir[free_dirty].T > cosr).sum(1) if len(free_dirty) else np.zeros(len(fr))
        near2 = (P.dir[fr] @ P.dir[other_dirty].T > cosr).sum(1) if len(other_dirty) else np.zeros(len(fr))
        score = near + .25 * near2
        if near_station:
            dmin = np.min([P.cannon_dist[s][fr] for s in range(4) if self.open[s]], axis=0)
            score = score - dmin / 30
        i = int(np.argmax(score))
        return int(fr[i]), float(near[i] + .25 * near2[i])

    def station_dist(self, plot):
        return min(self.P.cannon_dist[s][plot] for s in range(4) if self.open[s])

    def mark(self, what):
        self.first.setdefault(what, self.t)

    def place(self, kind, plot):
        self.mark(kind)
        b = Bld(kind, plot)
        self.blds.append(b)
        self.occ[plot] = True
        self.ever.add(kind)
        self.inc("ever_" + kind)
        if kind == "hutch":
            self.add_bot(Bot("bun", b))
        elif kind == "hive":
            for _ in range(self.brood()):
                self.add_bot(Bot("bug", b))
        self.stat["bugs"] = max(self.stat.get("bugs", 0), sum(1 for x in self.bots if x.kind == "bug"))
        return b

    def add_bot(self, bot):
        bot.home.bots.append(bot)
        self.bots.append(bot)
        self.bot_start(bot, self.t + (2.0 if bot.kind == "bug" else 1.5))

    def remove(self, b: Bld):
        for bot in b.bots:
            if bot.plot >= 0:
                self.claimed[bot.plot] = False
            bot.busy = False
            bot.ver += 1
            self.bots.remove(bot)
        self.blds.remove(b)
        self.occ[b.plot] = False

    def move(self, b: Bld, plot):
        """Pack up (full refund, Net.cs:221-229) and rebuild elsewhere: costs the player time, not money."""
        old = b.plot
        bots = b.bots
        for bot in bots:
            if bot.plot >= 0:
                self.claimed[bot.plot] = False
            bot.busy = False
            bot.ver += 1
        self.occ[old] = False
        b.plot = plot
        self.occ[plot] = True
        b.idle_since = -1
        for bot in bots:
            bot.at = -1
            self.bot_start(bot, self.t + 1.5)
        return self.move_time(old, plot)

    def move_time(self, old, new):
        travel = self.P.arc(old, new) / self.run_speed() + 10  # chained: you walk from one building to the next
        return min(self.a.reloc_cap, travel) + 2 * self.a.build_time

    # ------------------------------------------------------------------ buying
    def buy(self, label, cost, cat):
        assert self.money >= cost - 1e-6, (label, cost, self.money)
        self.money -= cost
        self.purchases.append((self.t, label, cost, cat))
        self.inc("upgrades")
        if self.log:
            print(f"{self.t / 60:7.1f} min  {self.pct():5.1f}%  buy {label:28} ${cost:>9,.0f}  income~${self.income_est:,.1f}/s")

    def pct(self):
        return self.n_clean / self.P.n * 100

    def time_left_est(self, income):
        dirty_kg = float(self.kg.sum())
        kg_rate = income / max(.5, self.plot_value() / self.kgp)
        return dirty_kg / max(kg_rate, 1e-3)

    def candidates(self, base):
        """Everything you could buy right now, each with its cost, estimated extra $/s and how to apply it."""
        out = []
        c = self.c
        lv0 = self.lvl
        for u in c.upgrades:
            lvl = lv0[u["id"]]
            if lvl >= u["max"] or not self.met(u["needs"]):
                continue
            cost = upgrade_cost(u, lvl)
            lv = dict(lv0)
            lv[u["id"]] += 1
            if u["id"] in QOL and u["id"] != "jet" and u["id"] != "fuel":
                out.append(dict(label=f"{u['id']} {lvl + 1}", cost=cost, gain=0.0, cat="qol", kind=("up", u["id"])))
                continue
            if u["id"] == "radar":
                val = sum((c.wreck_cash[0] + i * c.wreck_cash[1]) if k == "w" else 135 for k, i, _ in self.unseen)
                rest = (c.balloons - self.got_b.sum()) * 135 + sum(c.wreck_cash[0] + i * c.wreck_cash[1] for i in range(c.wrecks) if not self.got_w[i])
                gain = (val + .3 * rest) / 1800
                out.append(dict(label="radar", cost=cost, gain=gain, cat="upgrade", kind=("up", "radar")))
                continue
            if u["id"] in ("refine", "petals"):
                g = self.refine_gain(lv=lv)[0] - self.refine_gain()[0] if self.ref["sifter"] else 0
            elif u["id"] in ("bunturbo", "bugwings"):
                g = self.bots_income(lv) - self.bots_income()
            elif u["id"] == "bugbrood":
                g = self.count("hive") * self.plot_value() * self.bug_rate()
            else:
                g = self.income(lv=lv) - base
            cat = "qol" if u["id"] in QOL else "upgrade"
            out.append(dict(label=f"{u['id']} {lvl + 1}", cost=cost, gain=g, cat=cat, kind=("up", u["id"])))
        for t in c.tools:
            if t["id"] in self.owned or t["cost"] <= 0:
                continue
            if t["build"]:
                continue  # bought as part of a building bundle
            g = self.player_income(owned=self.owned | {t["id"]}) - self.player_income()
            out.append(dict(label=t["id"], cost=t["cost"], gain=g, cat="tool", kind=("tool", t["id"])))
        p_inc = self.player_income()
        # hutches: one at a time; a Launch Pad (and the Wrench) for every few, so their cost is shared out in the score
        spot, n = self.best_spot(int(c.K("bun_rings")))
        if spot >= 0 and n >= 4 and self.count("hutch") < self.a.hutch_cap:
            hut = self.count("hutch")
            pad = hut >= self.pads * self.a.hutches_per_pad
            pre = self.prereqs(["hutch"] + (["pad"] if pad else []))
            cost = self.pre_cost(pre) + c.bld("hutch")["cost"] + (c.bld("pad")["cost"] if pad else 0)
            shared = (self.pre_cost(pre) + (c.bld("pad")["cost"] if pad else 0)) * (1 - 1 / self.a.hutches_per_pad)
            rate = self.bun_rate()
            life = n / rate
            # hutches sit on the frontier you sweep anyway, so moving one is a short detour
            g = self.plot_value() * rate - p_inc * (self.a.build_time + 15) / life
            bonus = self.first_bonus(["hutch"] + (["pad"] if pad else [])) + shared
            out.append(dict(label="hutch" + ("+pad" if pad else "") + self.pre_label(pre),
                            cost=cost, gain=g, cat="building", kind=("hutch", spot, pad, 1, pre), bonus=bonus))
        # hive
        spot, n = self.best_spot(self.bug_rings())
        if spot >= 0 and n >= 8:
            pre = self.prereqs(["hive"])
            cost = self.pre_cost(pre) + c.bld("hive")["cost"]
            rate = self.bug_rate() * self.brood()
            life = n / rate
            g = self.plot_value() * rate - p_inc * (self.a.build_time + 30) / life
            out.append(dict(label="hive" + self.pre_label(pre), cost=cost, gain=g, cat="building", kind=("hive", spot, pre),
                            bonus=self.first_bonus(["hive"])))
        # garage + vehicles
        for v in c.vehicles:
            if "v:" + v["id"] in self.owned:
                continue
            pre = self.prereqs(["garage"]) + ([] if "garage" in self.ever else ["garage"])
            cost = v["cost"] + self.pre_cost(pre)
            own = self.owned | {"v:" + v["id"]}
            ev = self.ever
            self.ever = ev | {"garage"}
            g = self.player_income(owned=own) - p_inc
            self.ever = ev
            out.append(dict(label=v["id"] + self.pre_label(pre), cost=cost, gain=g, cat="vehicle", kind=("veh", v["id"], pre),
                            bonus=self.first_bonus(["drive"] + (["hutch"] if "hutch" in pre else []))))
        # stations (any order; costs are per station, Content.cs StationCost)
        for s in range(1, 4):
            if self.open[s]:
                continue
            o = list(self.open)
            o[s] = True
            g = self.player_income(open_=o) - p_inc
            out.append(dict(label=f"station {['BASE', 'WEST', 'SOUTH', 'EAST'][s]}", cost=c.station_cost[s], gain=g,
                            cat="station", kind=("station", s)))
        # refining bundles (a Catcher in the network so you and the bugs can drop glitter in)
        bundles = [("sifter+sunflower", dict(sifter=1, sunflower=1)), ("sunflower", dict(sunflower=1)),
                   ("bulb", dict(bulb=1)), ("fuser+2 sunflowers", dict(fuser=1, sunflower=2)),
                   ("sifter+sunflower+2 bulbs", dict(sifter=1, sunflower=1, bulb=2)), ("sifter", dict(sifter=1)),
                   ("catcher", dict(catcher=1))]
        for name, add in bundles:
            pre = self.prereqs(list(add) + ["catcher"])
            pre = [p for p in pre if p not in add]
            if not self.ref["catcher"] and "catcher" not in pre:
                pre.append("catcher")
            r = dict(self.ref)
            for kk, vv in add.items():
                r[kk] += vv
            for x in pre:
                if x in r:
                    r[x] += 1
            if not r["sifter"]:
                continue
            cost = sum(c.bld(kk)["cost"] * vv for kk, vv in add.items()) + self.pre_cost(pre)
            g = self.refine_gain(ref=r)[0] - (self.refine_gain()[0] if self.ref["sifter"] else 0)
            out.append(dict(label="refine: " + name + self.pre_label(pre), cost=cost, gain=g, cat="refining",
                            kind=("ref", add, pre), bonus=self.first_bonus(list(add))))
        return out

    def first_bonus(self, ids):
        """Achievement cash a purchase triggers straight away (Content.cs achievements), which a player counts as a discount."""
        stat = {"hutch": ("built_hutch", 1), "pad": ("launches", 1), "hive": ("built_hive", 1), "drive": ("drive", 1),
                "sifter": ("sequins", 1), "fuser": ("gems", 1)}
        v = 0.0
        for i in ids:
            if i not in stat:
                continue
            st, val = stat[i]
            for a in self.c.achievements:
                if a["stat"] == st and a["goal"] <= val and a["id"] not in self.done:
                    v += a["reward"]
        return v

    def prereqs(self, ids):
        """Buildings that must have been built once first (State.Met 'b:' needs, Content.cs BuildDef.needs), and the wrench."""
        out = []
        for bid in ids:
            need = self.c.bld(bid)["needs"]
            chain = []
            while need and need.startswith("b:"):
                x = need[2:]
                if x not in self.ever and x not in out and x not in chain:
                    chain.append(x)
                need = self.c.bld(x)["needs"]
            out += reversed(chain)
        if "wrench" not in self.owned:
            out = ["wrench"] + out
        return out

    def pre_cost(self, pre):
        return sum(self.c.tool("wrench")["cost"] if x == "wrench" else self.c.bld(x)["cost"] for x in pre)

    @staticmethod
    def pre_label(pre):
        return "".join("+" + x for x in pre)

    def build_pre(self, pre):
        t = 0.0
        for x in pre:
            if x == "wrench":
                self.owned.add("wrench")
                self.mark("wrench")
                continue
            self.ever.add(x)
            self.mark(x)
            self.inc("ever_" + x)
            t += self.a.build_time
            if x == "pad":
                self.pads += 1
            elif x in self.ref:
                self.ref[x] += 1
            elif x == "hutch":
                spot, n = self.best_spot(int(self.c.K("bun_rings")))
                if spot >= 0:
                    self.place("hutch", spot)
                    if self.count("hutch") > self.pads * self.a.hutches_per_pad:
                        self.pads += 0  # a lone hutch: you collect its jar by hand now and then (not modelled)
        return t

    def apply(self, cand):
        k = cand["kind"]
        self.buy(cand["label"], cand["cost"], cand["cat"])
        if k[0] == "up":
            self.lvl[k[1]] += 1
            if k[1] == "bugbrood":
                for h in [b for b in self.blds if b.kind == "hive"]:
                    while len(h.bots) < self.brood():
                        self.add_bot(Bot("bug", h))
                self.stat["bugs"] = max(self.stat.get("bugs", 0), sum(1 for x in self.bots if x.kind == "bug"))
            return 0
        if k[0] == "tool":
            self.owned.add(k[1])
            self.mark(k[1])
            return 0
        if k[0] == "station":
            self.open[k[1]] = True
            self.mark("station")
            self.inc("stations")
            return 0
        t = self.build_pre(k[-1])
        if k[0] == "hutch":
            _, spot, pad, n, _ = k
            if pad:
                self.pads += 1
                self.ever.add("pad")
                self.mark("pad")
            for j in range(n):
                if j or self.occ[spot] or not self.clean[spot]:
                    spot, _ = self.best_spot(int(self.c.K("bun_rings")))
                if spot < 0:
                    break
                self.place("hutch", spot)
            self.inc("launches")
            return t + self.a.build_time * (n + pad) + min(self.a.reloc_cap, self.station_dist(spot) / self.run_speed())
        if k[0] == "hive":
            _, spot, _ = k
            if self.occ[spot] or not self.clean[spot]:
                spot, _ = self.best_spot(self.bug_rings())
            self.place("hive", spot)
            return t + self.a.build_time + min(self.a.reloc_cap, self.station_dist(spot) / self.run_speed())
        if k[0] == "veh":
            self.ever.add("garage")
            self.mark("garage")
            self.mark("v:" + k[1])
            self.owned.add("v:" + k[1])
            self.inc("drive")
            return t + self.a.build_time
        if k[0] == "ref":
            _, add, _ = k
            for kk, vv in add.items():
                self.ref[kk] += vv
                self.ever.add(kk)
                self.mark(kk)
            return t + self.a.build_time * sum(add.values())
        return t

    def shop(self):
        """Greedy buyer: pick the item with the best (time to afford + payback); buy it if we can, else save up."""
        spent_time = 0.0
        placed = 0
        for _ in range(12):
            base = self.income()
            self.income_est = base
            cands = self.candidates(base)
            left = self.time_left_est(base)
            best, bscore = None, 1e18
            late = None
            for cd in cands:
                if cd["cat"] == "qol" or cd["gain"] <= 1e-6:
                    continue
                payback = max(1.0, cd["cost"] - cd.get("bonus", 0)) / cd["gain"]
                if payback > self.a.horizon_k * left:
                    # won't pay for itself before the end, but still cleans faster: buy it with idle cash
                    if cd["cost"] <= self.money and (late is None or cd["gain"] / cd["cost"] > late["gain"] / late["cost"]):
                        late = cd
                    continue
                wait = max(0.0, cd["cost"] - self.money) / max(base, 1e-3)
                score = wait + payback
                if score < bscore:
                    best, bscore = cd, score
            if best is None and late is not None:
                best = late
            if best is None or best["cost"] > self.money:
                self.saving_for = best
                break
            if best["cat"] == "building":
                placed += 1
                if placed > 2:
                    break
            spent_time += self.apply(best)
        # fun stuff with spare cash
        for cd in self.candidates(self.income()):
            if cd["cat"] == "qol" and cd["cost"] <= self.money * self.a.qol_frac_money and cd["cost"] <= self.income_est * self.a.qol_income_s:
                spent_time += self.apply(cd)
        return spent_time

    def tend(self):
        """Move idle hives to fresh dirt one by one; move idle hutches in a batch once half of them have run dry (one walk
        along the frontier). Pack up (full refund) anything with no worthwhile spot left."""
        spent = 0.0
        p_inc = self.player_income()
        idle_h = [b for b in self.blds if b.kind == "hutch" and b.idle_since >= 0 and not any(x.busy for x in b.bots)]
        hut = self.count("hutch")
        batch = len(idle_h) >= max(1, hut // 2)
        if batch and idle_h:
            spent += 10
        for b in list(self.blds):
            if b.kind not in ("hutch", "hive") or b.idle_since < 0:
                continue
            if any(x.busy for x in b.bots):
                b.idle_since = -1
                continue
            if b.kind == "hutch" and not batch:
                continue
            rings = int(self.c.K("bun_rings")) if b.kind == "hutch" else self.bug_rings()
            spot, n = self.best_spot(rings, near=b.plot if b.kind == "hutch" else -1)
            rate = self.bun_rate() if b.kind == "hutch" else self.bug_rate() * self.brood()
            per = self.plot_value() * rate
            life = max(1e-6, n / rate)
            if b.kind == "hutch":
                move_s = 2 * self.a.build_time + (self.P.arc(b.plot, spot) / self.run_speed() if spot >= 0 else 1e9) * .3
            else:
                move_s = self.move_time(b.plot, spot) if spot >= 0 else 1e9
            worth = per - p_inc * move_s / life > 0 or (self.pct() > 97 and n >= 1)
            if spot >= 0 and n >= 1 and worth:
                self.move(b, spot)
                spent += move_s
                self.inc("relocations")
            else:
                self.remove(b)
                self.earn(self.c.bld(b.kind)["cost"])  # Net.cs:226 full refund (counts as earned, like the game)
                self.inc("refunds")
                if b.kind == "hutch" and self.pads > 0 and self.count("hutch") <= (self.pads - 1) * self.a.hutches_per_pad:
                    self.pads -= 1
                    self.earn(self.c.bld("pad")["cost"])
                spent += 8
        return spent

    def fetch_backlog(self):
        """Collectibles in ground someone else cleaned: you spot some by eye, the Party Radar shows the rest."""
        spent = 0.0
        for kind, i, p in self.backlog:
            hold = self.a.balloon_hold if kind == "b" else self.a.wreck_hold
            if self.lvl["radar"] or self.rng.random() < self.a.spot_chance:
                self.collect(kind, i)
                spent += hold + self.a.detour
            else:
                self.unseen.append((kind, i, p))
        self.backlog = []
        if self.lvl["radar"] and self.unseen:
            for kind, i, p in self.unseen:
                self.collect(kind, i)
                spent += self.a.detour
            self.unseen = []
        return spent

    def achievements(self):
        s = self.stat
        s["earned"] = self.earned
        s["built_hutch"] = self.count("hutch")
        s["built_hive"] = self.count("hive")
        s["has_v:bertha"] = 1 if "v:bertha" in self.owned else 0
        s.setdefault("nightplot", 0)
        if self.t > self.c.K("day_len") * .5 and s.get("plots_me", 0) > 0:
            s["nightplot"] = 1
        for a in self.c.achievements:
            if a["id"] in self.done:
                continue
            if s.get(a["stat"], 0) >= a["goal"]:
                self.done.add(a["id"])
                if a["reward"] > 0:
                    self.earn(a["reward"])
                self.purchases.append((self.t, "job: " + a["id"], -a["reward"], "reward"))

    # ------------------------------------------------------------------ the main loop
    def trip(self):
        opts = self.trip_options()
        if not opts:
            return False
        o = max(opts, key=lambda x: x["rate"])
        if o["mode"] == "foot":
            kg_need = o["kg"]
        else:
            kg_need = self.car_plan(o["mode"])[0]
        f = self.frontier(kg_need)
        st, plots, d0, dl = f
        for p in plots:
            self.claimed[p] = True
        self.player_time = 0.0
        self.bot_kg = 0.0
        t0 = self.t
        self.advance(o["T"])
        got = 0.0
        for p in plots:
            self.claimed[p] = False
            if self.clean[p]:
                continue
            take = min(self.kg[p], kg_need - got)
            if take <= 0:
                break
            got += take
            if take >= self.kg[p] - self.kgp * (1 - self.c.K("CleanAt")) - 1e-9:
                self.kg[p] = take  # sell what we took; finish_plot zeroes it
                self.finish_plot(p, 0, self.t)
                self.kg[p] = 0
            else:
                self.kg[p] -= take
        # deliver
        if o["mode"] == "foot":
            jars = min(o["jars"], got)
            swish = 1 if self.lvl["magnet"] else self.a.swish_no_magnet
            self.sell(got - jars * swish)
            self.sell(jars * swish, bonus=self.c.K("swish_bonus"))
            if jars > 0:
                self.inc("swish", (1 + self.lvl["rack"]) * swish)
            self.inc("walk", o["travel"] * self.run_speed() + got / self.rho / max(.2, 2 * .3))
            if self.lvl["jet"]:
                self.inc("fly", o["travel"] * .5)
        else:
            self.sell(got)
        dur = max(1e-6, self.t - t0)
        # only jars and tool bins you carry can go into a Catcher (Net.cs:237-248); ride-ons empty into cannons
        foot = min(got, self.net_cap()) if o["mode"] == "foot" else 0.0
        if self.ref["sifter"]:
            sup = foot + self.a.refine_bug_share * self.bot_kg
            g, s_, f = self.refine_gain(supply=sup / dur)
            self.earn(g * dur)
            self.inc("sequins", s_ * dur)
            self.inc("gems", 2 * f * dur)
        self.player_kg_rate = .6 * self.player_kg_rate + .4 * foot / dur
        self.inc("shots")
        self.last_trip = o
        if self.player_time:
            self.advance(self.player_time)
        return True

    def explore(self):
        """Greedy nearest-neighbour tour of every wreck and balloon from Base, on foot, at starting speed."""
        P = self.P
        todo = [("w", i, int(p)) for i, p in enumerate(P.wreck_plot)] + [("b", i, int(p)) for i, p in enumerate(P.balloon_plot)]
        at = int(P.order[0][0])
        dist = 0.0
        while todo:
            j = min(range(len(todo)), key=lambda k: P.arc(at, todo[k][2]))
            kind, i, p = todo.pop(j)
            dist += P.arc(at, p)
            at = p
            self.collect(kind, i)
            self.advance(self.a.balloon_hold if kind == "b" else self.a.wreck_hold)
        dist += P.cannon_dist[0][at]
        self.advance(dist / self.run_speed())
        self.inc("walk", dist)
        self.purchases.append((self.t, f"explorer tour done ({dist:,.0f} m)", 0, "note"))

    def run(self):
        self.income_est = 0.0
        self.saving_for = None
        self.unseen = []
        if self.a.explorer:
            self.explore()
        trips = 0
        while self.n_clean < self.P.n and self.t < self.a.max_minutes * 60:
            trips += 1
            dt = self.shop() if trips % self.a.shop_every == 0 else 0.0
            dt += self.tend()
            dt += self.fetch_backlog()
            if dt:
                self.advance(dt)
            self.achievements()
            if not self.trip():
                # nothing left the player can reach: wait for bots
                if not self.heap:
                    break
                self.advance(10)
            self.achievements()
        self.achievements()
        self.record()
        return self
