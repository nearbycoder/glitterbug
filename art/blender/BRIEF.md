# Shared brief for every Blender model script

Read `docs/DESIGN.md` (especially "Art direction for models") first.

- Toolkit: `art/blender/common.py` and `art/blender/kit.py` (box, cyl, sphere, lathe, tube, sweep, prism, rrect, blob, bevel, bake_ao, text,
  bulb, pack, ship, studio, preview, sheet, gallery...). Read them. **Do not edit them**; put any new helper in your own script.
- Start each script with
  `import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from kit import *`
  and run it with `blender -b --factory-startup -P art/blender/<file>.py` from the repo root (`ONLY=name1,name2` env to do just some models
  if you support `want(name)`).
- Use only palette material names from `common.py` PALETTE. Units are metres. Z is up and **−Y is the front**.
- Bake vertex AO with `bake_ao` like the existing helpers expect (vertex colour layer `Col`, R = AO) so props look grounded in Unity.
- Export each model with `ship(name, objs, sub)`, which writes `game/Assets/Art/Models/<sub>/<name>.fbx`. Moving parts must be separate
  objects with the exact names given in your task, pivots placed where they turn. Use `pack({...}, pivots={...})` to join parts.
  Empties (`bpy.data.objects.new(name, None)`) are exported too and are how you mark attachment points.
- Render previews into `art/previews/<your group>/` (studio lighting via `studio()` + `preview()` or `gallery()`/`sheet()`), then **look at
  every preview image yourself** (Read the PNG) and iterate until it is genuinely good: appealing silhouette, readable at a distance, chunky
  toy proportions, glossy pastel look, clean bevels, nothing floating or intersecting badly, faces cute and friendly. Aim for "this is from a
  polished commercial game" quality. At least two improvement passes per model.
- Do not touch anything under `game/` other than the FBX files you export, do not start Unity, and do not commit to git.
- When done, reply with a table: model, file, triangle count, named parts and pivots, size in metres, plus the path of a contact sheet image
  showing all your models.
