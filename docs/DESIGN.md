# Glitterbug: design

The universe turned 13.8 billion and threw its birthday party on Pompom, a tiny pastel planet. The guests have gone. The glitter has not.
You are a Temporary Glitter Remediation Technician (Disposable Grade) for **TidyCorp Galactic Janitorial**. Your supervisor is **M.O.P.**
(Management Operations Protocol), a hovering cleaning robot with a screen for a face and a mop for hair. Clean the whole planet.

The game follows the loop of a first-person "clean the whole moon" incremental. Every name, model, line, sound and rule here is our own,
and several of its pain points are fixed on purpose (see *Our spin*).

## The planet
- **Pompom**: radius 150 m, about 940 m around. Low gravity (3.2 m/s²). You can walk all the way round in about three minutes.
- The surface is cut into **10,242 plots** (a Goldberg hex sphere: icosphere level 5, so 10,230 hexes and 12 pentagons). Each plot is about 5.6 m across.
- Each plot holds about **16 kg of glitter**, shown as a 32×32 mask in one big atlas texture. A plot counts as clean at **99%**.
- Under the glitter the planet is bright and alive: mint turf, lilac rock, peach dunes and butter sand, in four biomes. A plot that finishes
  **blooms**: flowers pop up and confetti bursts, so progress is visible from orbit.
- Day and night come from Pompom's spin: the sun crosses the sky every 8 minutes. The night side is deep violet and the glitter there glows.
- **Four stations** (Base at the north pole, then West, South and East) have fast-travel pads once you visit them.

## The loop
1. **Sweep.** Hold Fire to sweep. The tool's footprint (width × depth) removes glitter wherever it passes and fills the tool's container.
   Each tool has its own container, so switching tools carries more (as in the source game).
2. **Pack.** A full tool packs into a **Glitter Jar**, which goes onto your back rack (it holds 1 jar at first, then more with upgrades).
3. **Deliver.** Walk the jars to the **Glitter Cannon** at Base, or throw one in from range (a "Swish!" pays a 10% bonus). The cannon fires
   it into space toward the Party Planet, and you get paid per kg.
4. **Upgrade** at the Supply Locker: new tools, width, capacity, rack size, move speed, jump, sale price, plot bounty and so on.
5. **Build** with the Hex Wrench on any clean plot. Buildings snap to plots, and buildings on neighbouring plots join into a **network**
   automatically, with glowing tubes between them. There are no conveyors to place and no inputs to face the wrong way.
6. **Automate** with **Bunbots** (bunny robot vacuums that clean the ring of plots around their hutch), then **Glitterbugs**: roaming
   ladybug robots that find the nearest dirty plot, clean it and lob the jar to the nearest Catcher (or straight to space at the raw price,
   so they never get stuck).
7. **Refine** in a network: a **Sifter** turns glitter into **sequins** (×3 value); a **Fuser** turns 1 glitter + 1 sequin into
   2 **disco gems** (×7 value each). Machines need power from **Sunflowers** (solar flowers that follow the sun) and **Bulbs** (batteries).
   A network sells through its **Launch Pad**.
8. **Drive** from the **Garage**: Puff Scooter (ride-on sweeper), Hoovercraft (hover vacuum), Big Bertha (six-wheel mega vacuum).
9. **Explore** for **120 lost balloons** (each bunch is tied to a present: pop it for cash and a guest card) and **24 party wrecks**
   (crashed party floats from famous guests: survey them for lore and cash).
10. **Finish.** At 100% Pompom shines like a mirror ball. The Party Planet sees it, decides the party is back on, and the whole galaxy
    returns with fresh glitter. Credits roll, then "Encore": play on or start a new shift with a pay multiplier.

## Our spin (fixes to the source game's pain points)
- No 10,000-deposit grind. Achievements reward play, not chores.
- Robots can't jam: a Glitterbug with nowhere to deliver ships its jar to space at the raw price.
- A plot finished by anyone counts for you, and plots always resolve; nothing sticks at 0%.
- The planet map works anywhere, with waypoints and a Party Radar upgrade for balloons. Balloons float high, so they can be spotted.
- Buildings snap to plots and join by adjacency, so nothing can be built facing the wrong way.
- Small and round: the horizon is close, the curve is visible, and the jetpack shows you the whole little world.

## Money and pacing
- Glitter sells for $1/kg to start. Sequins are worth 3×, gems 7×. Market upgrades add up to +40%.
- Finishing a plot pays a bounty: $4, rising to $27 with upgrades.
- Target pace (sharp player, from `tools/sim`): first upgrade within 60 s; Push Broom ~6 min; Hex Wrench and first Bunbot
  ~13 min; Wide Broom ~19 min; Mega Broom ~40 min; Sifter ~54 min; Hoovercraft ~93 min; first Bug Hive ~106 min;
  Big Bertha ~134 min; 50% clean ~135 min; 100% ~3 h (a relaxed player ~4 h).
- Robots help without taking over: they clean about a quarter of the planet in a typical run.
- `Content.cs` holds every price and stat. `tools/sim` plays the economy offline (`uv run run.py`) and
  `tools/sim/REPORT.md` explains the current tuning.

## Controls
Keyboard and mouse, Xbox controller, and touch. The HUD always names the button for whatever was used last.

| Action | Keys | Pad |
| --- | --- | --- |
| Move, jump, run | WASD, Space, Shift | Left stick, A, click stick |
| Sweep / place / drive | Left mouse | RT |
| Pack jar / rotate build | Right mouse | LT |
| Use / deliver / talk | E | X |
| Throw jar | F | B |
| Switch tool | 1-8, wheel | LB / RB |
| Supply Locker (upgrades) | Tab | Y |
| Map | M | View |
| Journal (jobs, guests, wrecks, medals) | J | D-pad up |
| Pause | Esc | Menu |

Ride-on cleaners fill a hopper as they sweep; park or drive within about 15 m of any open cannon and fire to empty it.

## Code map
- `game/` is the Unity 6000.3.29f1 project (URP 17.3). `SceneBuilder` (editor) makes the scene from code.
- `World/Planet.cs` builds the hex sphere, terrain and plot lookup. `World/Glitter.cs` owns the glitter mask atlas and plot counts.
- `Player/` covers movement on a sphere, the view model, tools and jars. `Core/Content.cs` lists tools, upgrades, buildings and achievements.
- `World/Net.cs` runs the building networks, power and refining. `World/Bots.cs` runs every Bunbot and Glitterbug.
- `Dev/` holds the bot that plays the whole game, the screenshot tour and the controller test.
- `art/blender/*.py` makes every model. Run `blender -b --factory-startup -P art/blender/<file>.py`.

## Art direction for models
Pastel space-age toys: glossy enamel plastics (mint, lilac, peach, bubblegum, butter, sky) on cream bodies, chrome trim, round glowing bulbs,
big friendly bevels, chunky proportions. No grime, no wear. Faces are simple and expressive (round eyes, small smile).
Everything should read clearly at 30 m in bright sun and at night under its own lights.
- Units are metres. Blender is Z up with **−Y the front**. Export through `kit.ship(name, objs, sub)`, which writes FBX to
  `game/Assets/Art/Models/<sub>/<name>.fbx`.
- Use only palette materials from `common.py`, by name (Unity maps them to its own materials).
- Moving parts are separate objects with sensible pivots (for example `Petals`, `Wheel_FL`, `Barrel`, `Head`, `Fan`).
- Budgets: hero props up to 12k triangles, buildings up to 20k, robots seen in hundreds (Glitterbug, Bunbot) under 1.5k.
