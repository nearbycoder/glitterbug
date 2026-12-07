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
    sc.view_settings.exposure = -0.7
    # the night sky: deep indigo with pink and teal haze. Reflections see a bright pastel studio instead, so chrome reads.
    w = bpy.data.worlds.new('Night'); sc.world = w
    nt = w.node_tree; N = nt.nodes; L = nt.links; bg = N['Background']
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ')
    L.new(tc.outputs['Generated'], sep.inputs[0])
    sky = N.new('ShaderNodeValToRGB'); r = sky.color_ramp
    r.elements[0].position = .38; r.elements[0].color = srgb('#5A2A6E'); r.elements[1].position = .72; r.elements[1].color = srgb('#120E2E')
    L.new(sep.outputs['Z'], sky.inputs['Fac'])
    neb = N.new('ShaderNodeTexNoise'); neb.inputs['Scale'].default_value = 2.2; neb.inputs['Detail'].default_value = 6; neb.inputs['Roughness'].default_value = .62
    L.new(tc.outputs['Generated'], neb.inputs['Vector'])
    nr = N.new('ShaderNodeValToRGB'); q = nr.color_ramp
    q.elements[0].position = .45; q.elements[0].color = (0, 0, 0, 1); q.elements[1].position = .78; q.elements[1].color = srgb('#B0307E')
    e = q.elements.new(.66); e.color = srgb('#3A2462')
    L.new(neb.outputs['Fac'], nr.inputs['Fac'])
    add = N.new('ShaderNodeMix'); add.data_type = 'RGBA'; add.blend_type = 'ADD'; S(add.inputs, 'Factor_Float').default_value = .5
    L.new(sky.outputs['Color'], S(add.inputs, 'A_Color')); L.new(nr.outputs['Color'], S(add.inputs, 'B_Color'))
    studio = N.new('ShaderNodeValToRGB'); t = studio.color_ramp
    t.elements[0].position = 0; t.elements[0].color = srgb('#B98AD6'); t.elements[1].position = .75; t.elements[1].color = srgb('#3A2A70')
    e = t.elements.new(.28); e.color = srgb('#E6D6F6')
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


def mirror_ball(centre, radius, seg=150, tints=None):
    """Pompom tiled over in little square mirrors, each tipped a touch, with dark grout between."""
    me = bpy.data.meshes.new('Ball'); bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=radius)
    bmesh.ops.inset_individual(bm, faces=list(bm.faces), thickness=radius * .0042, depth=radius * .004)
    bm.to_mesh(me); bm.free()
    ball = link(bpy.data.objects.new('Ball', me)); ball.location = centre
    ball.rotation_euler = (math.radians(-62), math.radians(0), math.radians(14))
    # tiles are the inset faces (the small, square-ish ones); grout is the thin ring around each
    areas = sorted(p.area for p in me.polygons); cut = areas[len(areas) // 2] * .5
    tile = bpy.data.materials.new('Mirror'); nt = tile.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Metallic'].default_value = 1; b.inputs['Base Color'].default_value = srgb('#F2EEFF')
    attr = nt.nodes.new('ShaderNodeAttribute'); attr.attribute_name = 'rough'; attr.attribute_type = 'GEOMETRY'
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = .04; mr.inputs['To Max'].default_value = .22
    nt.links.new(attr.outputs['Fac'], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], b.inputs['Roughness'])
    tint = nt.nodes.new('ShaderNodeAttribute'); tint.attribute_name = 'tint'; tint.attribute_type = 'GEOMETRY'
    nt.links.new(tint.outputs['Color'], b.inputs['Base Color'])
    grout = bpy.data.materials.new('Grout'); g = grout.node_tree.nodes['Principled BSDF']
    g.inputs['Base Color'].default_value = srgb('#1A1030'); g.inputs['Roughness'].default_value = .7
    me.materials.append(tile); me.materials.append(grout)
    rough = me.attributes.new('rough', 'FLOAT', 'FACE'); tintA = me.attributes.new('tint', 'FLOAT_COLOR', 'FACE')
    rr = random.Random(3)
    tints = [srgb(h) for h in (tints or ('#6C6090', '#6C6090', '#5A4E80', '#8A5A8C', '#4E6A8C', '#7A6A60', '#7C68A8'))]
    for p in me.polygons:
        p.use_smooth = False
        p.material_index = 0 if p.area > cut else 1
        rough.data[p.index].value = rr.random()
        tintA.data[p.index].color = rr.choice(tints)
    return ball


def holo_text(text, size, loc, rot):
    cu = bpy.data.curves.new(text, 'FONT'); cu.body = text; cu.font = bpy.data.fonts.load(FONT)
    cu.size = size; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    cu.extrude = size * .16; cu.bevel_depth = size * .045; cu.bevel_resolution = 5; cu.space_character = 1.04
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


def mosaic_mat(name, tints, tiles=15, edge='#3A2060', front=('#FFFFFF', '#E9DCFF')):
    """Disco-ball lettering: the surface cut into little square mirrors, each tipped at its own angle and tinted a touch,
    with dark grout between them."""
    m = bpy.data.materials.new(name); nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N['Principled BSDF']; b.inputs['Metallic'].default_value = 1
    tc = N.new('ShaderNodeTexCoord')
    sc = N.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'; S(sc.inputs, 'Scale').default_value = tiles
    L.new(tc.outputs['Object'], sc.inputs[0])
    fl = N.new('ShaderNodeVectorMath'); fl.operation = 'FLOOR'; L.new(sc.outputs[0], fl.inputs[0])
    fr = N.new('ShaderNodeVectorMath'); fr.operation = 'FRACTION'; L.new(sc.outputs[0], fr.inputs[0])
    rnd = N.new('ShaderNodeTexWhiteNoise'); rnd.noise_dimensions = '3D'; L.new(fl.outputs[0], rnd.inputs['Vector'])
    # grout: near the edge of a tile in x or z (the letters stand up in XZ)
    sp = N.new('ShaderNodeSeparateXYZ'); L.new(fr.outputs[0], sp.inputs[0])
    def edge_dist(o):
        a = N.new('ShaderNodeMath'); a.operation = 'SUBTRACT'; a.inputs[0].default_value = 1; L.new(sp.outputs[o], a.inputs[1])
        mn = N.new('ShaderNodeMath'); mn.operation = 'MINIMUM'; L.new(sp.outputs[o], mn.inputs[0]); L.new(a.outputs[0], mn.inputs[1])
        return mn
    ex, ey = edge_dist('X'), edge_dist('Y')
    mn = N.new('ShaderNodeMath'); mn.operation = 'MINIMUM'; L.new(ex.outputs[0], mn.inputs[0]); L.new(ey.outputs[0], mn.inputs[1])
    grout = N.new('ShaderNodeMath'); grout.operation = 'LESS_THAN'; grout.inputs[1].default_value = .075; L.new(mn.outputs[0], grout.inputs[0])
    # each tile tipped: normal + (random - .5) * k
    off = N.new('ShaderNodeVectorMath'); off.operation = 'SUBTRACT'; L.new(rnd.outputs['Color'], off.inputs[0]); off.inputs[1].default_value = (.5, .5, .5)
    k = N.new('ShaderNodeVectorMath'); k.operation = 'SCALE'; S(k.inputs, 'Scale').default_value = .3; L.new(off.outputs[0], k.inputs[0])
    geo = N.new('ShaderNodeNewGeometry')
    nn = N.new('ShaderNodeVectorMath'); nn.operation = 'ADD'; L.new(geo.outputs['Normal'], nn.inputs[0]); L.new(k.outputs[0], nn.inputs[1])
    nz = N.new('ShaderNodeVectorMath'); nz.operation = 'NORMALIZE'; L.new(nn.outputs[0], nz.inputs[0])
    L.new(nz.outputs[0], b.inputs['Normal'])
    # tint per tile from a small palette
    ramp = N.new('ShaderNodeValToRGB'); r = ramp.color_ramp; r.interpolation = 'CONSTANT'
    r.elements[0].color = srgb(tints[0]); r.elements[1].position = .99; r.elements[1].color = srgb(tints[-1])
    for i, c in enumerate(tints[1:-1]):
        e = r.elements.new((i + 1) / (len(tints) - 1)); e.color = srgb(c)
    L.new(rnd.outputs['Value'], ramp.inputs['Fac'])
    gcol = N.new('ShaderNodeMix'); gcol.data_type = 'RGBA'
    L.new(grout.outputs[0], S(gcol.inputs, 'Factor_Float')); L.new(ramp.outputs['Color'], S(gcol.inputs, 'A_Color'))
    S(gcol.inputs, 'B_Color').default_value = srgb(edge)
    L.new(S(gcol.outputs, 'Result_Color'), b.inputs['Base Color'])
    rough = N.new('ShaderNodeMapRange'); rough.inputs['To Min'].default_value = .03; rough.inputs['To Max'].default_value = .6
    L.new(grout.outputs[0], rough.inputs['Value']); L.new(rough.outputs['Result'], b.inputs['Roughness'])
    hot = N.new('ShaderNodeMath'); hot.operation = 'GREATER_THAN'; hot.inputs[1].default_value = .985
    L.new(rnd.outputs['Value'], hot.inputs[0])
    hot2 = N.new('ShaderNodeMath'); hot2.operation = 'MULTIPLY'; hot2.inputs[1].default_value = 4
    L.new(hot.outputs[0], hot2.inputs[0]); L.new(hot2.outputs[0], b.inputs['Emission Strength'])
    b.inputs['Emission Color'].default_value = srgb('#FFF6FC')
    met = N.new('ShaderNodeMath'); met.operation = 'SUBTRACT'; met.inputs[0].default_value = 1; L.new(grout.outputs[0], met.inputs[1])
    L.new(met.outputs[0], b.inputs['Metallic'])
    # the tiles go on the bevel and sides only; the front of each letter is smooth glossy candy, lighter at the top, so
    # the word reads at a glance
    vt = N.new('ShaderNodeVectorTransform'); vt.vector_type = 'NORMAL'; vt.convert_from = 'WORLD'; vt.convert_to = 'OBJECT'
    L.new(geo.outputs['Normal'], S(vt.inputs, 'Vector'))
    sz = N.new('ShaderNodeSeparateXYZ'); L.new(vt.outputs[0], sz.inputs[0])
    ab = N.new('ShaderNodeMath'); ab.operation = 'ABSOLUTE'; L.new(sz.outputs['Z'], ab.inputs[0])
    face = N.new('ShaderNodeMapRange'); face.inputs['From Min'].default_value = .86; face.inputs['From Max'].default_value = .97
    L.new(ab.outputs[0], face.inputs['Value'])
    top = N.new('ShaderNodeBsdfPrincipled'); top.inputs['Roughness'].default_value = .3
    top.inputs['Coat Weight'].default_value = .8; top.inputs['Coat Roughness'].default_value = .06
    sy = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sy.inputs[0])
    gy = N.new('ShaderNodeMapRange'); gy.inputs['From Min'].default_value = -.45; gy.inputs['From Max'].default_value = .45
    L.new(sy.outputs['Y'], gy.inputs['Value'])
    sh = N.new('ShaderNodeMix'); sh.data_type = 'RGBA'
    S(sh.inputs, 'A_Color').default_value = srgb(front[1]); S(sh.inputs, 'B_Color').default_value = srgb(front[0])
    L.new(gy.outputs['Result'], S(sh.inputs, 'Factor_Float')); L.new(S(sh.outputs, 'Result_Color'), top.inputs['Base Color'])
    L.new(S(sh.outputs, 'Result_Color'), top.inputs['Emission Color']); top.inputs['Emission Strength'].default_value = .22
    mix = N.new('ShaderNodeMixShader'); L.new(face.outputs['Result'], mix.inputs[0])
    L.new(b.outputs[0], mix.inputs[1]); L.new(top.outputs[0], mix.inputs[2])
    out = N['Material Output']; L.new(mix.outputs[0], out.inputs['Surface'])
    return m


def hanging_ball(top, r):
    """A little mirror ball on a thread, beside the word."""
    ball = mirror_ball(top, r, 40, ('#E8E0FF', '#FFFFFF', '#FFC8EA', '#C8F4FF', '#FFF0C0'))
    ball.rotation_euler = (math.radians(70), math.radians(20), math.radians(30))
    th = bpy.data.curves.new('Thread', 'CURVE'); th.dimensions = '3D'; th.bevel_depth = .008
    sp = th.splines.new('POLY'); sp.points.add(1)
    sp.points[0].co = (top[0], top[1], top[2] + r, 1); sp.points[1].co = (top[0], top[1], 6.5, 1)
    t = link(bpy.data.objects.new('Thread', th)); th.materials.append(emission('Thread', '#B8A6E0', .6))
    return ball


def stars(n, seed=5):
    rr = random.Random(seed)
    mats = [emission('Star%d' % i, c, s) for i, (c, s) in enumerate([('#FFFFFF', 3), ('#FFE9B0', 2.5), ('#CFEFFF', 3), ('#FFC8EA', 2.5)])]
    base = bpy.data.meshes.new('Dot'); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); bm.to_mesh(base); bm.free()
    for i in range(n):
        o = link(bpy.data.objects.new('Dot', base.copy())); o.data.materials.append(rr.choice(mats))
        o.location = (rr.uniform(-16, 16), rr.uniform(16, 26), rr.uniform(-2, 12))
        s = rr.uniform(.01, .035) * (2.2 if rr.random() < .04 else 1); o.scale = (s, s, s)


def sparkle(loc, r, colour, strength=2.5):
    me = bpy.data.meshes.new('Spark'); bm = bmesh.new()
    vs = [bm.verts.new((math.cos(i * math.pi / 4 + math.pi / 2) * (r if i % 2 == 0 else r * .2), 0,
                        math.sin(i * math.pi / 4 + math.pi / 2) * (r if i % 2 == 0 else r * .2))) for i in range(8)]
    bm.faces.new(vs); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new('Spark', me)); o.location = loc
    me.materials.append(emission('Spark' + colour, colour, strength))
    return o


def lights():
    # the disco lights the mirrors catch: a ring of coloured panels above and around the ball, out of shot
    for name, loc, col, p in [('Pink', (-7, -6, 4), '#FF5FB4', 900), ('Mint', (7, -6, 3), '#40F0C0', 700),
                              ('Butter', (-2, -9, 2), '#FFD86B', 300), ('Lilac', (-4, 4, 8), '#A07BFF', 900),
                              ('Sky', (5, 3, 7), '#5FC4FF', 800)]:
        area(name, loc, (0, 2, -4), p, col, 1.2)
    # a pink rim along the planet's horizon, from behind it
    area('Horizon', (0, 16, -0.5), (0, 6, -2.5), 2600, '#FF8AD0', 14)
    # a soft key on the logo, and a rim behind it
    area('Key', (-3, -9, 7), (0, 0, 3), 420, '#FFF4EA', 4)
    area('Rim', (0, 4, 6), (0, 0, 3), 700, '#FF9AD8', 6)


def build():
    sc = setup(); camera(); lights(); stars(260)
    mirror_ball((0, 6, -13.4), 11.2)
    g = holo_text('GLITTER', 1.15, (-.35, 0, 3.08), 4); b = holo_text('BUG', 1.38, (.62, 0, 1.95), 4)
    g.data.materials.append(mosaic_mat('MirrorG', ('#D8CCF4', '#F2ECFF', '#C8B6F0', '#FFD6EE', '#CFF2FF', '#E8DEFF'), 20,
                                       front=('#FFFFFF', '#E4D4FF')))
    b.data.materials.append(mosaic_mat('MirrorB', ('#FF7CC0', '#FFA8D8', '#F05AAE', '#FFC0E2', '#FF8FCB'), 17,
                                       front=('#FFC2E4', '#FF5AAE')))
    plum = bpy.data.materials.new('Outline'); pb = plum.node_tree.nodes['Principled BSDF']
    pb.inputs['Base Color'].default_value = srgb('#1C0F33'); pb.inputs['Roughness'].default_value = .5
    # a thick dark outline hugging each word, then a neon tube round that
    for o, col in ((g, '#FF4FAE'), (b, '#7FE8FF')):
        for name, off, depth, mat in (('Outline', .075, .2, plum), ('Neon', .125, .4, emission('Neon' + col, col, 1.6))):
            cu = o.data.copy(); cu.offset = cu.size * off; cu.extrude = cu.size * .05; cu.bevel_depth = cu.size * .02
            cu.materials.clear(); cu.materials.append(mat)
            n = link(bpy.data.objects.new(o.name + name, cu)); n.location = o.location + Vector((0, depth, 0)); n.rotation_euler = o.rotation_euler
    hanging_ball((2.8, -.3, 3.0), .52)
    # little lights to make the mirror tiles glint
    for loc, col, pw in [((-4, -6, 5), '#FFB0E0', 260), ((4, -6, 4), '#A8F0FF', 220), ((0, -7, 7), '#FFF0C8', 200)]:
        d = bpy.data.lights.new('Glint', 'POINT'); d.energy = pw; d.color = srgb(col)[:3]; d.shadow_soft_size = .1
        o = link(bpy.data.objects.new('Glint', d)); o.location = loc
    for x, z, r, c in [(-3.1, 3.95, .32, '#FFE38A'), (2.85, 1.6, .22, '#FFFFFF'), (2.2, 3.9, .16, '#BFF0FF'), (-3.9, 1.0, .12, '#FFC8EA'),
                      (3.9, 3.2, .1, '#FFFFFF')]:
        sparkle((x, -.5, z), r, c)
    sc.render.filepath = os.path.join(OUT, 'backdrop.png')
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    build()
