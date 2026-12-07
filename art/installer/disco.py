"""Renders the Mac installer's backdrop: GLITTERBUG in holographic chrome over Pompom as a mirror-ball planet, at night.

  blender -b --factory-startup -P art/installer/disco.py           writes macos/art/backdrop.png (1640x1040, the window at 2x)"""
import bpy, bmesh, math, os, random
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'macos', 'art')
FONT = os.path.join(ROOT, 'game', 'Assets', 'Resources', 'Fonts', 'Fredoka-Bold.ttf')
W, H = 1640, 1040
SAMPLES = int(os.environ.get('SAMPLES', '160'))


def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for x in c) + (1.0,)


def link(o): bpy.context.scene.collection.objects.link(o); return o


def S(sockets, ident): return next(x for x in sockets if x.identifier == ident)


def emission(name, colour, strength):
    m = bpy.data.materials.new(name); nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = srgb(colour); e.inputs['Strength'].default_value = strength
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs[0])
    return m


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'METAL'; prefs.get_devices()
        for d in prefs.devices: d.use = True
        sc.cycles.device = 'GPU'
    except Exception as e: print('GPU off', e)
    sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.image_settings.file_format = 'PNG'
    try: sc.view_settings.view_transform = 'AgX'
    except TypeError: pass
    try: sc.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError: pass
    # the night sky: deep indigo with pink and teal haze. Reflections see a bright pastel studio instead, so chrome reads.
    w = bpy.data.worlds.new('Night'); sc.world = w
    nt = w.node_tree; N = nt.nodes; L = nt.links; bg = N['Background']
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ')
    L.new(tc.outputs['Generated'], sep.inputs[0])
    sky = N.new('ShaderNodeValToRGB'); r = sky.color_ramp
    r.elements[0].position = .42; r.elements[0].color = srgb('#4A2070'); r.elements[1].position = .7; r.elements[1].color = srgb('#0C0A26')
    L.new(sep.outputs['Z'], sky.inputs['Fac'])
    neb = N.new('ShaderNodeTexNoise'); neb.inputs['Scale'].default_value = 2.2; neb.inputs['Detail'].default_value = 6; neb.inputs['Roughness'].default_value = .62
    L.new(tc.outputs['Generated'], neb.inputs['Vector'])
    nr = N.new('ShaderNodeValToRGB'); q = nr.color_ramp
    q.elements[0].position = .45; q.elements[0].color = (0, 0, 0, 1); q.elements[1].position = .78; q.elements[1].color = srgb('#B0307E')
    e = q.elements.new(.66); e.color = srgb('#1C5C78')
    L.new(neb.outputs['Fac'], nr.inputs['Fac'])
    add = N.new('ShaderNodeMix'); add.data_type = 'RGBA'; add.blend_type = 'ADD'; S(add.inputs, 'Factor_Float').default_value = .75
    L.new(sky.outputs['Color'], S(add.inputs, 'A_Color')); L.new(nr.outputs['Color'], S(add.inputs, 'B_Color'))
    studio = N.new('ShaderNodeValToRGB'); t = studio.color_ramp
    t.elements[0].position = 0; t.elements[0].color = srgb('#FFD3EC'); t.elements[1].position = .75; t.elements[1].color = srgb('#B9A2FF')
    e = t.elements.new(.3); e.color = srgb('#FFFFFF')
    L.new(sep.outputs['Z'], studio.inputs['Fac'])
    lp = N.new('ShaderNodeLightPath')
    pick = N.new('ShaderNodeMix'); pick.data_type = 'RGBA'
    L.new(lp.outputs['Is Camera Ray'], S(pick.inputs, 'Factor_Float'))
    L.new(studio.outputs['Color'], S(pick.inputs, 'A_Color')); L.new(S(add.outputs, 'Result_Color'), S(pick.inputs, 'B_Color'))
    L.new(S(pick.outputs, 'Result_Color'), bg.inputs['Color']); bg.inputs['Strength'].default_value = 1
    return sc


def camera():
    c = bpy.data.cameras.new('Cam'); c.lens = 50; c.sensor_width = 36
    o = link(bpy.data.objects.new('Cam', c)); o.location = (0, -14, 1.0)
    o.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.scene.camera = o


def area(name, loc, target, power, colour, size):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = power; d.size = size; d.color = srgb(colour)[:3]
    o = link(bpy.data.objects.new(name, d)); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o


def mirror_ball(centre, radius):
    """Pompom tiled over in little square mirrors, each tipped a touch, with dark grout between."""
    me = bpy.data.meshes.new('Ball'); bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=150, v_segments=75, radius=radius)
    bmesh.ops.inset_individual(bm, faces=list(bm.faces), thickness=radius * .0042, depth=radius * .004)
    bm.to_mesh(me); bm.free()
    ball = link(bpy.data.objects.new('Ball', me)); ball.location = centre
    ball.rotation_euler = (math.radians(-62), math.radians(0), math.radians(14))
    # tiles are the inset faces (the small, square-ish ones); grout is the thin ring around each
    areas = sorted(p.area for p in me.polygons); cut = areas[len(areas) // 2] * .5
    tile = bpy.data.materials.new('Mirror'); nt = tile.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Metallic'].default_value = 1; b.inputs['Base Color'].default_value = srgb('#F2EEFF')
    attr = nt.nodes.new('ShaderNodeAttribute'); attr.attribute_name = 'rough'; attr.attribute_type = 'GEOMETRY'
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = .02; mr.inputs['To Max'].default_value = .16
    nt.links.new(attr.outputs['Fac'], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], b.inputs['Roughness'])
    tint = nt.nodes.new('ShaderNodeAttribute'); tint.attribute_name = 'tint'; tint.attribute_type = 'GEOMETRY'
    nt.links.new(tint.outputs['Color'], b.inputs['Base Color'])
    grout = bpy.data.materials.new('Grout'); g = grout.node_tree.nodes['Principled BSDF']
    g.inputs['Base Color'].default_value = srgb('#1A1030'); g.inputs['Roughness'].default_value = .7
    me.materials.append(tile); me.materials.append(grout)
    rough = me.attributes.new('rough', 'FLOAT', 'FACE'); tintA = me.attributes.new('tint', 'FLOAT_COLOR', 'FACE')
    rr = random.Random(3)
    tints = [srgb(h) for h in ('#FFFFFF', '#FFFFFF', '#FFFFFF', '#FFD0EC', '#D0F6FF', '#FFF1C8', '#E2D6FF')]
    for p in me.polygons:
        p.use_smooth = False
        p.material_index = 0 if p.area > cut else 1
        rough.data[p.index].value = rr.random()
        tintA.data[p.index].color = rr.choice(tints)
    return ball


def holo_text(text, size, loc, rot):
    cu = bpy.data.curves.new(text, 'FONT'); cu.body = text; cu.font = bpy.data.fonts.load(FONT)
    cu.size = size; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    cu.extrude = size * .14; cu.bevel_depth = size * .05; cu.bevel_resolution = 5; cu.space_character = .97
    o = link(bpy.data.objects.new(text, cu)); o.location = loc
    o.rotation_euler = (math.radians(90), math.radians(-rot), 0)
    return o


def holo_mat(base='#F4ECFF', lo=300, hi=800, ior=1.6, name='Holo'):
    """Holographic chrome: a mirror with a thin oily film, so it shimmers rainbow as the surface turns."""
    m = bpy.data.materials.new(name); nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Metallic'].default_value = 1; b.inputs['Roughness'].default_value = .1
    b.inputs['Base Color'].default_value = srgb(base)
    b.inputs['Thin Film IOR'].default_value = ior
    # a little variation in the film across the letters, for more colours
    tc = nt.nodes.new('ShaderNodeTexCoord'); n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 1.4
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = lo; mr.inputs['To Max'].default_value = hi
    nt.links.new(tc.outputs['Object'], n.inputs['Vector']); nt.links.new(n.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], b.inputs['Thin Film Thickness'])
    return m


def stars(n, seed=5):
    rr = random.Random(seed)
    mats = [emission('Star%d' % i, c, s) for i, (c, s) in enumerate([('#FFFFFF', 8), ('#FFE9B0', 7), ('#CFEFFF', 8), ('#FFC8EA', 7)])]
    base = bpy.data.meshes.new('Dot'); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); bm.to_mesh(base); bm.free()
    for i in range(n):
        o = link(bpy.data.objects.new('Dot', base.copy())); o.data.materials.append(rr.choice(mats))
        o.location = (rr.uniform(-16, 16), rr.uniform(16, 26), rr.uniform(-2, 12))
        s = rr.uniform(.012, .05) * (3 if rr.random() < .04 else 1); o.scale = (s, s, s)


def sparkle(loc, r, colour, strength=6):
    me = bpy.data.meshes.new('Spark'); bm = bmesh.new()
    vs = [bm.verts.new((math.cos(i * math.pi / 4 + math.pi / 2) * (r if i % 2 == 0 else r * .2), 0,
                        math.sin(i * math.pi / 4 + math.pi / 2) * (r if i % 2 == 0 else r * .2))) for i in range(8)]
    bm.faces.new(vs); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new('Spark', me)); o.location = loc
    me.materials.append(emission('Spark' + colour, colour, strength))
    return o


def lights():
    # the disco lights the mirrors catch: a ring of coloured panels above and around the ball, out of shot
    for name, loc, col, p in [('Pink', (-7, -6, 5), '#FF5FB4', 2600), ('Mint', (7, -6, 4), '#40F0C0', 2200),
                              ('Butter', (0, -9, 7), '#FFD86B', 1400), ('Lilac', (-4, 4, 8), '#A07BFF', 1800),
                              ('Sky', (5, 3, 7), '#5FC4FF', 1800)]:
        area(name, loc, (0, 2, -4), p, col, 3)
    # a soft key on the logo, and a rim behind it
    area('Key', (-3, -9, 6), (0, 0, 3), 900, '#FFF4EA', 5)
    area('Rim', (0, 4, 6), (0, 0, 3), 1200, '#FF9AD8', 6)


def build():
    sc = setup(); camera(); lights(); stars(420)
    mirror_ball((0, 6, -12.2), 11.2)
    g = holo_text('GLITTER', 1.15, (-.35, 0, 3.08), 4); b = holo_text('BUG', 1.38, (.62, 0, 1.95), 4)
    g.data.materials.append(holo_mat('#FBF6FF', 250, 900, 1.9, 'Holo'))
    # neon tubes round each word, just behind it
    for o, col in ((g, '#FF4FAE'), (b, '#7FE8FF')):
        cu = o.data.copy(); cu.offset = cu.size * .09; cu.extrude = cu.size * .03; cu.bevel_depth = cu.size * .02
        cu.materials.clear(); cu.materials.append(emission('Neon' + col, col, 2.2))
        n = link(bpy.data.objects.new(o.name + 'Neon', cu)); n.location = o.location + Vector((0, .35, 0)); n.rotation_euler = o.rotation_euler
    b.data.materials.append(holo_mat('#FF8CC8', 200, 600, 1.7, 'HoloPink'))
    for x, z, r, c in [(-3.1, 3.95, .32, '#FFE38A'), (2.85, 1.6, .22, '#FFFFFF'), (2.2, 3.9, .16, '#BFF0FF'), (-3.9, 1.0, .12, '#FFC8EA'),
                      (3.9, 3.2, .1, '#FFFFFF')]:
        sparkle((x, -.5, z), r, c)
    sc.render.filepath = os.path.join(OUT, 'backdrop.png')
    bpy.ops.render.render(write_still=True)


build()
