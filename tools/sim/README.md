# GLITTERBUG economy / pacing sim

An offline model of one competent player going from a fresh save to a 100% clean
planet. It reads the live numbers from `game/Assets/Scripts/Core/Content.cs` and
uses formula constants transcribed from the other C# files, each one tagged
with the `file:line` it came from. Results and the tuning pass are in
[REPORT.md](REPORT.md).

## Run

```sh
cd tools/sim
uv run run.py                         # one run (seed 1): milestones, 10-min phases, dead zones, purchase log
uv run run.py --seeds 5               # median / min / max over 5 seeds
uv run run.py --relaxed --seeds 5     # a less optimal player
uv run run.py --explorer              # opens with a tour of every wreck and balloon
uv run run.py --as-coded              # W/S/E stations where Planet.cs:31-33 really puts them (see REPORT)
uv run run.py --overrides baseline_before.json   # the tuning as it was before this pass
uv run run.py --log                   # print every event
uv run run.py --json out.json         # dump the timeline
uv run python content.py              # print every parsed value and constant with its source line
```

It needs only numpy; `uv` sets up the venv from `pyproject.toml`.

### What-if values

`--overrides FILE` takes a JSON object. Keys starting with `_` are comments.

| key | meaning |
|---|---|
| `tool.<id>.<field>` | a ToolDef field (`cost`, `halfW`, `cap`, …) |
| `up.<id>.<field>` | an UpgradeDef field (`cost`, `grow`, `max`) |
| `bld.<id>.<field>` | a BuildDef field |
| `veh.<id>.<field>` | a VehicleDef field |
| `ach.<id>.goal` / `ach.<id>.reward` | an achievement |
| `arr.<name>` | an array or formula: `bounty`, `balloon_cash` [base, mod, step], `wreck_cash` [base, step] |
| `k.<name>` | a formula constant from `content.K` (e.g. `k.BunCap`, `k.bulb_cap`, `k.sift_rate`) |

`baseline_before.json` rebuilds the pre-tuning game. It reproduces the before
numbers exactly.

## Files

- `content.py`: parses Content.cs with regexes (tools, upgrades, buildings,
  vehicles, arrays, achievements, the BalloonCash/WreckCash formulas). It also
  holds `K`, the constants copied by hand from the other scripts as
  `Src(value, file, line)`. When you change a constant in C#, change it here too.
- `planet.py`: builds the same level-5 icosphere as Planet.cs (R=150, 10,242
  plots). It also places the stations, cannons, reserved grounds and collectibles,
  and provides BFS rings and robot mow-path lengths.
- `sim.py`: the event-driven model (`Sim`) and the player assumptions
  (`Assume`, `relaxed()`).
- `run.py`: the CLI and the report tables.

## How the model works

- **Plots.** Each plot holds `KgPerPlot` of glitter and counts as clean at `CleanAt`.
  The player takes the nearest dirty plots outward from the closest cannon.
  Station grounds start clean (World.cs:183).
- **Player trips.** Each trip is: walk out, sweep until the bin is full, walk back
  to a cannon, and launch. The model uses these sources:
  - Sweep rate: tool width × WidthMult × walk speed × `foot_eff` (State.cs:101-116,
    Player.cs:105).
  - Sprint and jetpack: Player.cs:105-106.
  - Magnet: World.cs:363.
  - Cannon range: World.cs:157.

  The player rides a vehicle when that is faster. A ride-on empties only into
  cannons (World.cs:239).
- **Robots.**
  - Bunbots mow hex rings around their hutch (Bots.cs:172-199).
  - Bugbots fly rings around their hive and lob to a Catcher (Bots.cs:236-278).
  - When the nearby rings run out, the hutch or hive is moved. That costs a
    walk and some build time, and has a cap.
- **Refining.**
  - The jar haul from on-foot trips feeds Sifters and Fusers, limited by the
    network store.
  - Sunflowers charge bulbs in daylight (Net.cs:343-421, Sky.cs:13).
  - Achieved value is multiplied by the market multiplier.
- **Buyer.**
  - The buyer is greedy. Each option is scored as
    `wait-to-afford + (cost − immediate bonus) / income gain`.
  - Options include tools, upgrades, buildings with their prerequisite bundles,
    vehicles, station repairs and single hutches.
  - Late in the run it also spends idle cash when nothing pays back.
- **Collectibles.** Balloons and wrecks are collected when the player passes
  within a detour of them (`spot_chance`). The radar collects the rest. With
  `--explorer`, the player opens with a full tour.

## Assumptions you can change (`sim.Assume`)

| field | default | meaning |
|---|---|---|
| `foot_eff` / `veh_eff` | .75 | share of the ideal sweep rate a person achieves |
| `pack` | .6 | how densely a trip packs a sweep path |
| `deliver` | 2.5 s | time to dump at a cannon |
| `build_time` | 6 s | time to place one building |
| `reloc_cap` | 45 s | cap on the walk to move a hutch or hive |
| `hutch_cap` | 12 | most hutches the player bothers to keep |
| `light_day`, `day_frac` | .85, .53 | sunlight model |
| `shop_every` | 1 | shop every Nth trip |

`--relaxed` sets `foot_eff` .6, `build_time` 10 s and `shop_every` 2.

## Limits

- No physics, no pathing around obstacles, no UI time.
- Robots mow whole rings and never miss a plot.
- Quality-of-life items (spring, arm, autopack, magnet) are bought only out of
  spare cash, since their value is time and comfort rather than money.
- `as-coded` vs intended station spots: by default the model places the W/S/E
  stations where the design means them to be. `--as-coded` reproduces the
  current Planet.cs bug.
