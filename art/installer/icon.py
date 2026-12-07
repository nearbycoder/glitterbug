"""Renders the 3D app icon: a glossy bubblegum tile with a mirror ball on it, on a transparent background.

  blender -b --factory-startup -P art/installer/icon.py          writes macos/art/icon.png (then copy it to game/Assets/Art/AppIcon.png)
  LAYER=ball blender -b --factory-startup -P art/installer/icon.py   writes macos/art/icon-ball.png, the mirror ball alone: the
                                                                     foreground of the macOS 26 icon (macos/Glitterbug.icon)"""
import bpy, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'art', 'blender'))
from common import srgb  # noqa: E402
sys.path.insert(0, HERE)
import disco  # noqa: E402  (the installer's mirror ball)

OUT = os.path.join(ROOT, 'macos', 'art')
os.makedirs(OUT, exist_ok=True)
FONT = os.path.join(ROOT, 'game', 'Assets', 'Resources', 'Fonts', 'Fredoka-Bold.ttf')


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    try: sc.view_settings.view_transform = 'Standard'
    except TypeError: pass
    sc.view_settings.look = 'None'
    w = bpy.data.worlds.new('W'); sc.world = w
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = srgb('#F4E8FF'); bg.inputs['Strength'].default_value = .9
    return sc


def light(name, loc, power, colour='#FFFFFF', size=3):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = power; d.size = size; d.color = srgb(colour)[:3]
    o = bpy.data.objects.new(name, d); bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o


def S(sockets, ident):
    return next(x for x in sockets if x.identifier == ident)


def candy(name, face, side, flecks=True):
    """Glossy candy letters: the front face in one colour with pearly glitter flecks, the bevel and sides darker."""
    m = bpy.data.materials.new(name)
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N['Principled BSDF']
    b.inputs['Roughness'].default_value = .28
    b.inputs['Coat Weight'].default_value = .6; b.inputs['Coat Roughness'].default_value = .08
    geo = N.new('ShaderNodeNewGeometry')
    tc = N.new('ShaderNodeTexCoord')
    sep = N.new('ShaderNodeSeparateXYZ')
    vt = N.new('ShaderNodeVectorTransform'); vt.vector_type = 'NORMAL'; vt.convert_from = 'WORLD'; vt.convert_to = 'OBJECT'
    L.new(geo.outputs['Normal'], S(vt.inputs, 'Vector')); L.new(vt.outputs[0], sep.inputs[0])
    front = N.new('ShaderNodeMapRange'); front.inputs['From Min'].default_value = .55; front.inputs['From Max'].default_value = .9
    ab = N.new('ShaderNodeMath'); ab.operation = 'ABSOLUTE'
    L.new(sep.outputs['Z'], ab.inputs[0]); L.new(ab.outputs[0], front.inputs['Value'])
    # a soft top-to-bottom shade on the face, lighter at the top
    sy = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sy.inputs[0])
    gy = N.new('ShaderNodeMapRange'); gy.inputs['From Min'].default_value = -.6; gy.inputs['From Max'].default_value = .7
    L.new(sy.outputs['Y'], gy.inputs['Value'])
    shade = N.new('ShaderNodeMix'); shade.data_type = 'RGBA'
    S(shade.inputs, 'A_Color').default_value = srgb(face[1]); S(shade.inputs, 'B_Color').default_value = srgb(face[0])
    L.new(gy.outputs['Result'], S(shade.inputs, 'Factor_Float'))
    col = S(shade.outputs, 'Result_Color')
    if flecks:
        vo = N.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 95
        L.new(tc.outputs['Object'], vo.inputs['Vector'])
        dots = N.new('ShaderNodeMapRange'); dots.inputs['From Min'].default_value = .16; dots.inputs['From Max'].default_value = .08
        L.new(vo.outputs['Distance'], dots.inputs['Value'])
        hue = N.new('ShaderNodeValToRGB'); r = hue.color_ramp
        r.elements[0].color = srgb('#FFFFFF'); r.elements[1].color = srgb('#B8F0FF')
        e = r.elements.new(.5); e.color = srgb('#FFE38A')
        L.new(vo.outputs['Color'], hue.inputs['Fac'])
        mixf = N.new('ShaderNodeMix'); mixf.data_type = 'RGBA'
        L.new(dots.outputs['Result'], S(mixf.inputs, 'Factor_Float')); L.new(col, S(mixf.inputs, 'A_Color')); L.new(hue.outputs['Color'], S(mixf.inputs, 'B_Color'))
        col = S(mixf.outputs, 'Result_Color')
        L.new(dots.outputs['Result'], b.inputs['Emission Strength'])
        L.new(hue.outputs['Color'], b.inputs['Emission Color'])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    S(mix.inputs, 'A_Color').default_value = srgb(side)
    L.new(front.outputs['Result'], S(mix.inputs, 'Factor_Float')); L.new(col, S(mix.inputs, 'B_Color'))
    L.new(S(mix.outputs, 'Result_Color'), b.inputs['Base Color'])
    return m


def sparkle(loc, r, colour):
    """A fat four-point star, the game's icon shape."""
    import bmesh
    me = bpy.data.meshes.new('Spark'); bm = bmesh.new()
    pts = []
    for i in range(8):
        a = i * math.pi / 4 + math.pi / 2; rr = r if i % 2 == 0 else r * .3
        pts.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, 0)))
    f = bm.faces.new(pts)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]: v.co.z -= r * .25
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('Spark', me); bpy.context.scene.collection.objects.link(o); o.location = loc
    m = candy('Spark' + colour, (colour, colour), '#E0559C', flecks=False)
    me.materials.append(m)
    return o


def camera(target, dist, ortho, tilt=10):
    c = bpy.data.cameras.new('Cam'); c.type = 'ORTHO'; c.ortho_scale = ortho
    o = bpy.data.objects.new('Cam', c); bpy.context.scene.collection.objects.link(o)
    a = math.radians(tilt)
    o.location = Vector(target) + Vector((0, -math.sin(a) * dist, math.cos(a) * dist))
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = o


def studio(sc):
    """Cycles, with a soft pastel studio for the mirrors to reflect: lilac above, pink at the horizon, plum below."""
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'METAL'; prefs.get_devices()
        for d in prefs.devices: d.use = True
        sc.cycles.device = 'GPU'
    except Exception as e: print('GPU off', e)
    sc.cycles.samples = int(os.environ.get('SAMPLES', '128')); sc.cycles.use_denoising = True
    nt = sc.world.node_tree; N = nt.nodes; L = nt.links; bg = N['Background']
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = N.new('ShaderNodeValToRGB'); r = ramp.color_ramp
    r.elements[0].position = .25; r.elements[0].color = srgb('#7A5AB8'); r.elements[1].position = .85; r.elements[1].color = srgb('#F6EEFF')
    e = r.elements.new(.52); e.color = srgb('#FF9ED2')
    e = r.elements.new(.66); e.color = srgb('#B9A0F0')
    L.new(sep.outputs['Z'], ramp.inputs['Fac']); L.new(ramp.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = .8


def app_icon():
    """The app icon: a glossy bubblegum tile with a mirror ball sat in the middle of it, on Apple's icon grid."""
    sc = fresh(); studio(sc)
    me = bpy.data.meshes.new('Tile')
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bm.to_mesh(me); bm.free()
    tile = bpy.data.objects.new('Tile', me); sc.collection.objects.link(tile)
    tile.scale = (2.0, 2.0, .42); tile.location = (0, 0, -.21)
    bpy.context.view_layer.update()
    with bpy.context.temp_override(object=tile, active_object=tile, selected_objects=[tile], selected_editable_objects=[tile]):
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bv = tile.modifiers.new('Round', 'BEVEL'); bv.width = .62; bv.segments = 14; bv.limit_method = 'NONE'
    for p in me.polygons: p.use_smooth = True
    me.materials.append(candy('Tile', ('#FFA2D2', '#FF6FB5'), '#C8408C'))
    x, y, r = BALL
    ball = disco.mirror_ball((x, y, r), r, 36, ('#F4F0FF', '#FFFFFF', '#FFC8EA', '#C8F4FF', '#FFF0C0', '#D8C8FF'))
    # the poles on the rim, top and bottom, so the bands of mirrors run straight across the ball
    ball.rotation_euler = (math.radians(-78), math.radians(14), 0)
    light('Key', (-3, -3, 6), 300, '#FFF6EC', 4)
    light('Fill', (3, -2, 3), 60, '#E6D8FF', 4)
    light('Rim', (1, 5, 3), 200, '#FFC2E6', 3)
    # small coloured lamps for the mirrors to catch
    for loc, col, pw in (((-2.5, -2, 4), '#FF7CC8', 120), ((2.6, -1.5, 3.5), '#7FE8FF', 110), ((0, -3, 5), '#FFE38A', 90)):
        light('Glint', loc, pw, col, .4)
    camera((0, -.05, 0), 12, 2.62, 12)
    sc.render.resolution_x = sc.render.resolution_y = 1024
    sc.render.filepath = os.path.join(OUT, 'icon.png')
    if os.environ.get('LAYER') == 'ball':
        # just the ball, from the same angle, for macOS to set on its own glassy tile
        tile.hide_render = True
        camera((x, y, r), 12, r * 2 / .62, 12)
        sc.render.filepath = os.path.join(OUT, 'icon-ball.png')
    bpy.ops.render.render(write_still=True)


BALL = (0, -.17, .76)   # x, y, radius: y is nudged down because the camera tilts, so the ball looks centred

if __name__ == '__main__':
    app_icon()
