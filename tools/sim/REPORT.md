# Economy & pacing report (2026-12-07)

This report comes from `tools/sim` (see [README.md](README.md)). The target is
a 3-5 h run to 100% clean, with something new to buy every few minutes early on
and every ~10 minutes late. All times are in-game minutes.

Profiles:
- **sharp**: the default player.
- **relaxed**: `--relaxed`, a slower player who shops less often.
- **explorer**: `--explorer`, which opens with a tour of every wreck and balloon.
- **as-coded**: `--as-coded`, which places the W/S/E stations where Planet.cs
  really puts them today.

Each figure is the median of 5 seeds.

## Headline

| | before | after |
|---|---|---|
| sharp: 100% clean | 175 min | 176 min |
| relaxed: 100% clean | 246 min | 241 min |
| explorer: 100% clean | 124 min | 146 min |
| tracked items bought in most sharp runs | 5 of 14 | 12 of 14 |
| first building (Hex Wrench → Hutch) | 49 min | 12.6 min |
| robots' share of cleaned plots (seed 1) | 87% | 24% |
| cash idle at the end (seed 1) | ~$320k | ~$87k |

Total length was already about right. **How the time was spent was broken.**

## Problems found (before)

1. **The first building came very late.**
   - The Hex Wrench ($380) and Hutch ($650) + Pad ($1,100) only made sense once
     a Hive showed up, at about 49 min.
   - From ~33 to 56 min a sharp player bought nothing: four dead zones of 5-7 min
     in a row.
   - Hutches were so weak (BunCap 6 kg) that a sharp player built one in only
     2 of 5 runs.
2. **Hive snowball.** The first hive arrived at ~49 min. After that, hives cleared
   10%→96% in ~75 min, and every tool, vehicle and refinery was skipped.
   - Robots cleaned 87% of the planet.
   - Cash piled up to $250k-500k with nothing worth buying.
   - From 98 min to the end there were four dead zones of 14-24 min each.
3. **Never bought (sharp, 5/5 runs):** Mega Broom, Glitter Vac, Hoovercraft, Big
   Bertha, Sifter, Fuser, plus most of the upgrade lines. Refining was a trap:
   - A $5,500 Sifter at 0.5 kg/s
   - A 120 J bulb that ran out within a few seconds of night
4. **Last-1% slog.** 99%→100% took ~19 min. The hives were far away, the
   leftover plots were scattered, and there was nothing to buy.
5. **Collectible rewards swamped the economy.**
   - Balloons paid $60-210 each. Wrecks paid $400-3,160 each.
   - Completion achievements paid $6,000, $25,000 and $30,000.
   - An explorer tour in the first 18 min earned ~$120k and bought a hive at
     20 min, which won the game by 47 min (50%).
6. **The Frequent Flyer achievement could not be earned.** Its goal was 4 stations,
   but only 3 can be repaired (World.cs:254; Base counts as already open).
7. **Content bug: all three outer stations are in the same spot.** See *Bugs for
   follow-up* below. With the bug, the far stations are pointless.

## What changed

Only numbers were edited. No ids were renamed and no code was restructured. Each
edit outside Content.cs carries a `// tuned with tools/sim (was X)` comment.
I verified with `diff` that only numeric literals and trailing comments
changed. I could not compile, because no Unity or dotnet is available here.

### game/Assets/Scripts/Core/Content.cs

| line | item | old → new | why |
|---|---|---|---|
| 54 | `Bounty` array | {4,7,11,16,22,30,40} → {4,6,9,12,16,21,27} | flatter $/kg curve, so the end isn't an income runaway |
| 64 | pushbroom cost | 520 → 400 | first tool at ~6 min |
| 66 | widebroom cost | 2600 → 1600 | |
| 68 | megabroom cost | 14000 → 3500 | it was never bought; now ~40 min |
| 70 | vac cost / halfW / cap | 60000 / .95 / 260 → 12000 / 1.3 / 400 | gives it a case (still loses to ride-ons, see below) |
| 72 | wrench cost | 380 → 250 | first building at ~12 min |
| 80 | rack grow | 2.55 → 2.4 | |
| 82 | bins grow | 2.15 → 2.0 | |
| 84 | width grow | 2.6 → 2.3 | |
| 86 | boots grow | 2.4 → 2.2 | |
| 96 | market grow | 2.35 → 1.8 | market goes deeper, a steady mid-game sink |
| 98 | bounty grow | 2.6 → 2.4 | |
| 108 | bugwings cost / grow | 12000 / 2.5 → 25000 / 2.4 | slows the hive snowball |
| 110 | bugbrood cost / grow | 18000 / 2.8 → 45000 / 2.5 | slows the hive snowball |
| 121 | hutch cost | 650 → 250 | hutches become the early robot |
| 123 | pad cost | 1100 → 400 | |
| 125 | sunflower cost | 900 → 600 | |
| 127 | bulb cost | 1600 → 600 | |
| 129 | sifter cost | 5500 → 2500 | refining is worth doing (~54 min) |
| 131 | fuser cost | 26000 → 14000 | |
| 133 | catcher cost | 2200 → 1000 | |
| 135 | hive cost | 9000 → 22000 | hives become the late act (~106 min), not the 49-min win |
| 137 | garage cost | 3800 → 2000 | |
| 144 | scooter cost / cap | 4500 / 90 → 3500 / 150 | |
| 146 | hoover speed / cap | 12 / 300 → 11 / 600 | cost stays 30000 |
| 148 | bertha cost / speed / cap | 150000 / 8 / 1400 → 100000 / 10 / 3000 | a real endgame machine (~134 min) |
| 179 | balloon60 reward | 6000 → 1000 | collectibles no longer pay for the game |
| 180 | balloon120 reward | 25000 → 3000 | |
| 182 | wreck24 reward | 30000 → 4000 | |
| 183 | stations goal | 4 → 3 | it was impossible to earn |
| 225 | `BalloonCash` | `60 + i%7*25` → `20 + i%7*5` | $20-50 per balloon |
| 226 | `WreckCash` | `400 + i*120` → `100 + i*25` | $100-675 per wreck |

### Other files (clearly marked constants)

| file:line | constant | old → new | why |
|---|---|---|---|
| World/Bots.cs:32 | `BunCap` | 6 → 12 | a bunbot made too few trips to be worth having |
| World/Net.cs:343 | bulb `energyCap +=` | 120 → 360 | a bulb lasted only seconds of night |
| World/Net.cs:398 | Sifter kg/s | .5 → 2 | a Sifter could not keep up with one jar |
| World/Net.cs:406 | Fuser kg/s | .35 → 1 | same problem as the Sifter |

To roll back, use `uv run run.py --overrides baseline_before.json`. It
reproduces the before numbers exactly.

## Milestones, before → after (median of 5 seeds; "n/5" = runs that reached it)

### Sharp (default)

| milestone | before | after |
|---|---|---|
| first purchase | 0.6 | 0.6 |
| Push Broom | 5.5 | 5.9 |
| Wide Broom | 19.1 | 18.9 |
| Hex Wrench | 48.7 | **12.6** |
| first hutch | 45.4 (2/5) | **12.6** |
| Mega Broom | never | **39.9** |
| first station repair | 33.6 | 48.5 |
| first Sifter | never | **53.7** |
| first Fuser | never | **74.1** (4/5) |
| Garage | 45.4 (2/5) | 92.7 |
| Hoovercraft | never | **92.7** |
| first hive | 49.2 | **106.3** |
| Big Bertha | never | **134.1** |
| Puff Scooter | 45.4 (2/5) | 50.6 (1/5) |
| Glitter Vac | never | never |
| 5% clean | 36 | 37 |
| 10% clean | 60 | 60 |
| 25% clean | 86 | 103 |
| 50% clean | 104 | 135 |
| 75% clean | 120 | 156 |
| 90% clean | 134 | 169 |
| 99% clean | 156 | 173 (2/5; others jump straight to 100) |
| **100% clean** | **174.8** | **176.0** |

### Relaxed

| milestone | before | after |
|---|---|---|
| Push Broom | 7.7 | 8.9 |
| Hex Wrench | 59.2 | 17.6 |
| first hutch | 226.6 | 17.6 |
| Mega Broom | never | 52.3 |
| first Sifter | never | 67.9 |
| first station repair | 230.6 (4/5) | 82.7 |
| Hoovercraft | never | 128.9 |
| first hive | 61.8 | 144.5 |
| first Fuser | never | 162.1 (4/5) |
| Big Bertha | never | 186.9 (1/5) |
| 10% / 50% / 90% | 75 / 143 / 189 | 79 / 174 / 223 |
| **100% clean** | **246.1** | **241.4** |

### Explorer (tours every wreck and balloon first, ~18 min)

| milestone | before | after |
|---|---|---|
| first hive | 20.4 | 104.2 |
| Hoovercraft | 19.5 | 49.8 |
| Big Bertha | never | 88.6 |
| 10% / 50% / 90% | 29 / 47 / 61 | 49 / 99 / 134 |
| **100% clean** | **124.4** | **145.8** |

### As-coded station placement

| milestone | before | after |
|---|---|---|
| Hex Wrench / hutch | 45.4 | 12.6 |
| first hive | 59.9 | 105.4 |
| Big Bertha | never | 135.3 |
| 50% / 90% | 105 / 130 | 141 / 173 |
| **100% clean** | **177.9** | **179.4** |

## After: shape of a sharp run (seed 1)

| minutes | buys | % clean | income $/s | cash | hives | hutches |
|---|---|---|---|---|---|---|
| 0-10 | 11 | 1.9 | 2.0 | 158 | 0 | 0 |
| 10-20 | 8 | 2.8 | 6.1 | 56 | 0 | 4 |
| 20-30 | 10 | 4.0 | 8.5 | 2,435 | 0 | 4 |
| 30-40 | 3 | 5.3 | 7.0 | 1,912 | 0 | 4 |
| 40-50 | 5 | 7.3 | 11.6 | 1,541 | 0 | 4 |
| 50-60 | 8 | 10.7 | 28.9 | 1,913 | 0 | 4 |
| 60-70 | 3 | 13.8 | 23.3 | 5,660 | 0 | 4 |
| 70-80 | 3 | 17.1 | 22.3 | 14,554 | 0 | 4 |
| 80-90 | 0 | 19.9 | 19.1 | 23,034 | 0 | 4 |
| 90-100 | 3 | 24.8 | 36.8 | 9,971 | 0 | 0 |
| 100-110 | 6 | 31.8 | 66.8 | 4,435 | 1 | 0 |
| 110-120 | 3 | 40.3 | 73.1 | 25,080 | 2 | 0 |
| 120-130 | 1 | 49.1 | 76.4 | 63,748 | 2 | 0 |
| 130-140 | 5 | 59.2 | 123.3 | 3,791 | 3 | 0 |
| 140-150 | 2 | 68.1 | 85.7 | 17,512 | 3 | 0 |
| 150-160 | 4 | 77.3 | 80.5 | 20,800 | 3 | 0 |
| 160-170 | 4 | 95.9 | 273.6 | 68,877 | 4 | 0 |
| 170-180 | 0 | 99.7 | 62.0 | 87,480 | 4 | 0 |

Dead zones after the change (gaps with no purchase longer than 4 min in the
first hour or 12 min after it):

| from | to | length | % clean |
|---|---|---|---|
| 33.5 min | 39.5 min | 6.0 min | 4.7-5.7% |
| 42.4 min | 46.9 min | 4.5 min | 6.3-7.3% |
| 79.6 min | 93.7 min | 14.1 min | 17-22% |

In seed 1 before the change, there were four 5-7 min gaps between 33 and 56 min,
then four gaps of 14-24 min from 98 min to the end.

The 80-94 min gap is the player saving ~$30k for the Hoovercraft and then the
hive. A Garage and Scooter route would fill it, but the sharp buyer usually skips
the Scooter (see below).

Plot split: the player cleaned 7,672 plots and robots 2,415, where before it was
1,273 and 8,814. Robots are now a boost, not the whole game.

## Remaining issues (not fixed by numbers alone)

- **Glitter Vac is never worth buying.** Even at $12k with 1.3 half-width and 400 kg,
  the Hoovercraft ($30k, 600 kg, faster) dominates it.
  - It needs a role ride-ons don't have. Options: let it empty into
    Catchers/refining, or give it a real pull radius (World.cs:363 magnet is 14 m).
  - Otherwise, cut it.
- **The Puff Scooter is usually skipped** (1/5 sharp, 2/5 relaxed). Its 150 kg
  load and the garage walk don't beat a well-upgraded broom. A cheaper scooter
  (~$2k) or a speed bump would make it the 50-min "first vehicle" moment.
- **QoL items (Spring, Arm, Autopack, Magnet) have no economic value.** They're
  bought only from spare cash. That's fine, but each needs to feel good in hand.
- **Unbought endgame sinks:** bunturbo 2-4, bugwings 2-4, bugbrood 2-3, refine
  1-4, petals 1-3, market 7-8, rack 4+, boots 5-6.
  - That's intended as end-of-run cash sinks.
  - If 100% should need them, the late costs need cutting by about 3×.
- **Explorer is still ~30 min faster** (146 vs 176). Collectibles are intentionally
  still worth hunting, but less so than before (was 50 min faster).
- **Sharp total is 2.9 h; relaxed is 4.0 h.** A typical player should land in the
  3-5 h target. Pushing it longer means raising costs across the board, not
  adding gates.

## Bugs for follow-up (not fixed; not numeric)

1. **Station directions, World/Planet.cs:31-33.**
   - SOUTH is `Quaternion.Euler(0,0,100) * Quaternion.Euler(0,120,0) * Vector3.up`.
     EAST is the same with 240.
   - The Y rotation is applied to `up` first, and turning `up` around the Y axis
     does nothing. SOUTH and EAST therefore land on the same point as WEST.
     `--as-coded` models this.
   - Fix: swap the order for SOUTH:
     `Quaternion.Euler(0,120,0) * Quaternion.Euler(0,0,100) * Vector3.up`.
     Do the same for EAST with 240.
2. **Refunds count as earnings, World/Net.cs:226.** The pack-up refund goes through
   `Earn`, which raises `earned`, so the Party Budget achievements can be farmed
   by building and packing up. Their rewards are $0, so the impact is low, but it
   should use a non-earning add.
3. **Achievement text, Content.cs:183.** It still says "Reopen all four
   stations." Now that the goal is 3, it should say three, or "every station".
4. **docs/DESIGN.md is out of date.** It still lists a bounty rising to $40 and a
   ~2 h target.

## Model assumptions worth challenging

- `foot_eff` .75 / `pack` .6: how much of the ideal sweep a person really gets.
  This sets the absolute times. The relaxed profile is the sensitivity check.
- Robots mow whole rings perfectly, and moving a hutch or hive costs at most 45 s
  of walking.
- Achievement-unlocked items are bought on payback alone. QoL is bought from
  spare cash only.
- No playtest data yet. Once real sessions exist, fit `foot_eff` to them and
  re-run.
