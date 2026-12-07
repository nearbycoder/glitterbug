"""Glitterbug buildings: everything that snaps onto a hex plot, plus the plinth tile and the network tube.
Origins sit at ground centre (z = 0); fronts face -Y; every building carries a skirt down to z = -0.4 for sloped plots.
Run: blender -b --factory-startup -P art/blender/buildings.py   (ONLY=Cannon,Locker to build a subset, ONLY=sheet for the contact sheet)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from kit import *

SUB = 'Buildings'
PREV = os.path.join(ROOT, 'art', 'previews', 'buildings'); os.makedirs(PREV, exist_ok=True)
NAMES = ['BaseStation', 'Cannon', 'Locker', 'Catcher', 'Sifter', 'Fuser', 'LaunchPad', 'Sunflower', 'Bulb', 'Hutch', 'Garage', 'Teleporter', 'Station', 'Tube', 'Plinth']
REPORT = []

# ---------------------------------------------------------------- shape helpers
def fillet(pts, r, k=4):
    """Round the inside corners of a 2D polyline (r: one radius or one per point; 0 keeps a corner sharp)."""
    P = [Vector(p) for p in pts]; rs = r if isinstance(r, (list, tuple)) else [r]*len(P); out = [P[0]]
    for i in range(1, len(P)-1):
        a, p, b = P[i-1], P[i], P[i+1]
        if rs[i] <= 0: out.append(p); continue
        d1, d2 = a-p, b-p; s = p+d1.normalized()*min(rs[i], d1.length*.5); e = p+d2.normalized()*min(rs[i], d2.length*.5)
        out += [(1-t)**2*s+2*(1-t)*t*p+t*t*e for t in (j/k for j in range(k+1))]
    out.append(P[-1]); return [tuple(v) for v in out]

def paint(o, fn):
    """Per-face material from fn(face centre, face normal) in object space -> palette name."""
    names, idx = [], []
    for p in o.data.polygons:
        k = fn(p.center, p.normal)
        if k not in names: names.append(k)
        idx.append(names.index(k))
    o.data.materials.clear()
    for k in names: o.data.materials.append(mat(k))
    o.data.polygons.foreach_set('material_index', idx); o.data.update(); return o

def lath(name, prof, m, loc=(0, 0, 0), rot=(0, 0, 0), n=48, ang=40, scale=(1, 1, 1)):
    """kit.lathe with m either a palette name or fn(centre) -> name for bands."""
    o = lathe(name, prof, m if isinstance(m, str) else 'Cream', n=n, angle=ang)
    if callable(m): paint(o, m)
    return xform(o, loc, rot, scale)

def bands(*spec):
    """bands('Mint', .2, 'Cream') -> fn picking by height z: below .2 Mint, else Cream."""
    def f(c, n=None):
        for i in range(1, len(spec), 2):
            if c.z < spec[i]: return spec[i-1]
        return spec[-1]
    return f

def rbands(*spec):
    """Same as bands but by radius."""
    def f(c, n=None):
        r = math.hypot(c.x, c.y)
        for i in range(1, len(spec), 2):
            if r < spec[i]: return spec[i-1]
        return spec[-1]
    return f

def pad(r, top=.18, rim='Mint', deck='Cream', n=48, lip=.10):
    """Round foot with a skirt to z = -0.4: enamel rim, cream deck."""
    prof = fillet([(0, -.4), (r-.04, -.4), (r, -.30), (r, top-lip*.6), (r-lip, top), (r-lip*2, top), (r*.6, top), (r*.3, top), (0, top)], [0, 0, 0, .05, .05, 0, 0, 0, 0], 2)
    return lath('pad', prof, lambda c, n: deck if math.hypot(c.x, c.y) < r-lip*1.5 and c.z > top-.01 else rim, n=n)

def porthole(r, loc, d=(0, -1, 0), frame='Chrome', glass='Visor', n=16, roll=0, shine=None):
    """Chunky round window: chrome torus-ish frame and a glossy pane, facing d."""
    f = lathe('ph', [(r*.80, -.03), (r*1.04, -.03), (r*1.08, r*.12+.01), (r*.92, r*.22+.01), (r*.79, r*.10)], frame, n=n, angle=50)
    g = lathe('pg', [(r*.80, r*.06), (0, r*.12)], glass, n=n, angle=60)
    shine = prism('sh', [polar(r*.62, a) for a in range(110, 171, 30)]+[polar(r*.48, a) for a in range(170, 109, -30)], .004, 'White', bv=0)
    xform(shine, (0, 0, 0), (-90, 0, 0)); xform(shine, (0, 0, r*.125))
    if shine is None and glass.startswith('Glow'): bpy.data.objects.remove(shine); return aims([f, g], loc, d, roll)
    return aims([f, g, shine], loc, d, roll)

def stud(r, loc, d=(0, 0, 1), m='Chrome', n=12):
    return aim(lathe('sd', [(r, -r*.4), (r, r*.15), (r*.75, r*.55), (0, r*.65)], m, n=n, angle=60), loc, d)

def marquee(path, k, r, m=('Glow_Butter',), sock='Chrome', d=None, closed=False, n=8):
    """k bulbs along a polyline, facing d (or the path normal when d is None)."""
    P = []; path = [(q[0], 0, q[1]) if len(q) == 2 else q for q in path]
    for i, (p, t) in enumerate(along(path, k, closed, ends=not closed)):
        dd = d if d else (t.cross(Vector((0, 1, 0)))*-1)
        P += bulb(r, p, dd, m[i % len(m)], sock, n)
    return P

def col_white(o):
    while o.data.color_attributes: o.data.color_attributes.remove(o.data.color_attributes[0])
    a = o.data.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
    for x in a.data: x.color_srgb = (1, 1, 1, 1)
    return o

def empty(name, loc, parent=None, rot=None):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e); e.empty_display_size = .25; e.empty_display_type = 'ARROWS'
    M = Matrix.Translation(Vector(loc)) @ (rot.to_4x4() if rot is not None else Matrix())
    if parent: bpy.context.view_layer.update(); e.parent = parent; e.matrix_world = M
    else: e.matrix_world = M
    return e

def uv_plane(o, axes=(0, 2)):
    """0..1 UVs across the object's bounding box on two axes (for screens Unity draws on)."""
    me = o.data
    if not me.uv_layers: me.uv_layers.new(name='UVMap')
    vs = [v.co for v in me.vertices]; lo = [min(v[a] for v in vs) for a in axes]; hi = [max(v[a] for v in vs) for a in axes]
    for lp in me.loops:
        c = me.vertices[lp.vertex_index].co; me.uv_layers[0].data[lp.index].uv = ((c[axes[0]]-lo[0])/(hi[0]-lo[0]), (c[axes[1]]-lo[1])/(hi[1]-lo[1]))
    return o

def rr(w, h, rb, rt, k=8, cx=0, cy=0):
    """Rounded rectangle (XZ outline) with separate bottom and top corner radii."""
    pts = []
    for sx, sy, a0, r in ((1, 1, 0, rt), (-1, 1, 90, rt), (-1, -1, 180, rb), (1, -1, 270, rb)):
        for i in range(k+1):
            a = rad(a0+90*i/k); pts.append((cx+sx*(w/2-r)+r*math.cos(a), cy+sy*(h/2-r)+r*math.sin(a)))
    return pts

def arch(w, h, z0=0, k=12):
    """Door/tunnel outline: straight sides, semicircular top."""
    r = w/2; return [(-r, z0), (r, z0)]+[(r*math.cos(rad(180*i/k)), z0+h-r+r*math.sin(rad(180*i/k))) for i in range(k+1)]

def habitat(R, hd, hc, z0=.2, n=64, body='Cream', band='Mint', cap='Lilac', capz=.86, bandz=.5, k=14):
    """Drum of radius R and height hd standing on z0, topped by an elliptical dome of height hc. Smooth joint; bands by height."""
    ts = sorted(set([90*i/k for i in range(1, k)]+[math.degrees(math.asin(capz))]))
    prof = [(0, z0-.1), (R-.06, z0-.1), (R, z0), (R, z0+bandz*.5), (R, z0+bandz), (R, z0+hd*.6), (R, z0+hd)]+[(R*math.cos(rad(t)), z0+hd+hc*math.sin(rad(t))) for t in ts]+[(0, z0+hd+hc)]
    zc = z0+hd+hc*capz-1e-3
    return lath('hab', prof, lambda c, nn: band if c.z < z0+bandz else cap if c.z > zc else body, n=n, ang=35)

def dome_at(R, hd, hc, z0, t, a):
    """Point and outward normal on a habitat() dome at elevation t (deg) and azimuth a (deg)."""
    x, z = R*math.cos(rad(t)), z0+hd+hc*math.sin(rad(t)); nx, nz = hc*math.cos(rad(t)), R*math.sin(rad(t)); L = math.hypot(nx, nz)
    ca, sa = math.cos(rad(a)), math.sin(rad(a)); return Vector((x*ca, x*sa, z)), Vector((nx/L*ca, nx/L*sa, nz/L))

def frame_rr(outline, y, w, t, m):
    """Rounded moulding round an XZ outline at depth y (w: width outwards, t: thickness towards -Y)."""
    return frame('fr', outline, [(-w*.5, 0), (-w*.5, t*.7), (-w*.3, t), (w*.3, t), (w*.5, t*.7), (w*.5, 0)], m, y)

# ---------------------------------------------------------------- the plinth (also used as a prop in human-scale renders)
def make_plinth():
    R = 2.75
    prof = fillet([(0, -.5), (2.62, -.5), (2.70, -.42), (2.75, .12), (2.75, .17), (2.56, .335), (2.48, .35), (2.25, .35), (1.7, .35), (1.1, .35), (.5, .35), (0, .35)], [0, 0, 0, .02, .05, .05, .01, 0, 0, 0, 0, 0], 3)
    def pick(c, n):
        r = math.hypot(c.x, c.y)/math.cos(math.radians(30))     # hexagon: centres sit on edge midlines
        if c.z > .345 and r < 2.47: return 'Cream'
        if c.z < -.0 : return 'MintDark'
        return 'Mint'
    P = [lath('plinth', prof, pick, n=6, ang=35)]
    # a groove ring inset into the deck, and chrome studs at each corner and mid edge
    groove = [(1.98, .352), (2.04, .358), (2.10, .352)]
    P.append(lath('gv', [(1.96, .348), (1.99, .360), (2.09, .360), (2.12, .348)], 'Mint', n=6, ang=35))
    for i in range(6):
        a = 60*i; P.append(stud(.085, (2.32*math.cos(rad(a)), 2.32*math.sin(rad(a)), .35), m='Chrome'))
        a = 60*i+30; P.append(stud(.06, (1.80*math.cos(rad(a)), 1.80*math.sin(rad(a)), .35), m='Chrome'))
    return P

# ---------------------------------------------------------------- finishing and renders
def prep_mats():
    for m in bpy.data.materials: m.use_backface_culling = True
    g = bpy.data.materials.get('Glass')
    if g: g.surface_render_method = 'BLENDED'; g.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .13

def sky():
    sc = bpy.context.scene; w = bpy.data.worlds.get('sky')
    if not w:
        w = bpy.data.worlds.new('sky'); w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']
        tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
        ramp = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(sep.outputs['Z'], ramp.inputs[0]); e = ramp.color_ramp.elements
        e[0].position = .5; e[0].color = srgb('#F7DDF0'); e[1].position = .62; e[1].color = srgb('#9FC6FF'); nt.links.new(ramp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .45
    sc.world = w

def human(path, objs, look_z, dist=8, yaw=-25, on_plinth=True, size=(1280, 720), fov=60):
    """What a 1.6 m tall player sees from `dist` metres away (building lifted onto its plinth unless on_plinth is False)."""
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE'; T = []; lift = .35 if on_plinth else 0
    if on_plinth:
        T += make_plinth(); bake_ao(T, .4, 16, ground=0)
    roots = [o for o in objs if o.parent is None]
    for o in roots: o.location.z += lift
    g = col_white(cyl('ground', 80, .2, 'Turf', (0, 0, -.1), bv=0, n=96)); T.append(g); prep_mats(); sky()
    l = bpy.data.lights.new('sun', 'SUN'); l.energy = 4.6; l.angle = rad(4); l.color = (1, .96, .9); so = bpy.data.objects.new('sun', l); sc.collection.objects.link(so)
    so.rotation_euler = Vector((.62, -.55, .78)).to_track_quat('Z', 'Y').to_euler(); T.append(so)
    cam = Vector((dist*math.sin(rad(yaw)), -dist*math.cos(rad(yaw)), 1.6)); look = Vector((0, 0, look_z+lift))
    c = bpy.data.cameras.new('c'); c.sensor_fit = 'VERTICAL'; c.angle_y = rad(fov); c.clip_start = .05; c.clip_end = 500; co = bpy.data.objects.new('c', c); sc.collection.objects.link(co)
    co.location = cam; co.rotation_euler = (look-cam).to_track_quat('-Z', 'Y').to_euler(); sc.camera = co; T.append(co)
    sc.render.resolution_x, sc.render.resolution_y = size; sc.render.resolution_percentage = 100; sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.filepath = path; sc.render.image_settings.file_format = 'PNG'; bpy.ops.render.render(write_still=True)
    for o in T: bpy.data.objects.remove(o)
    for o in roots: o.location.z -= lift

def fin(name, groups, pivots=None, moving=(), empties=(), ao=.6, view=(6, 1.2), back=True, fp=None, on_plinth=True, post=None):
    """Pack, bake AO (moving parts separately so they leave no baked shadow), export, render the studio views and the human-scale view."""
    objs = pack(groups, pivots); still = [o for o in objs if o.name not in moving]
    if post: post(objs)
    bpy.context.view_layer.update()
    bake_ao(still, ao, 32, ground=0)
    for o in objs:
        if o.name in moving: bake_ao([o], ao, 32, others=still, ground=0)
    E = [e(objs) if callable(e) else e for e in empties]
    ship(name, objs+E, SUB)
    t = tris(objs); xs = [(o.matrix_world @ v.co) for o in objs for v in o.data.vertices]
    lo = Vector([min(v[i] for v in xs) for i in range(3)]); hi = Vector([max(v[i] for v in xs) for i in range(3)]); rmax = max(math.hypot(v.x, v.y) for v in xs)
    REPORT.append((name, t, [o.name for o in objs], [e.name for e in E], lo, hi, rmax))
    print(f'REPORT {name} tris={t} bbox={tuple(round(x, 2) for x in lo)}..{tuple(round(x, 2) for x in hi)} footprint_diam={rmax*2:.2f} parts={[o.name for o in objs]} empties={[e.name for e in E]}')
    if view is None:
        S = max(hi.z-max(lo.z, -.1), rmax*2*.9); view = (S*2.05+1.0, (max(lo.z, 0)+hi.z)*.45)
    d, lz = view; look = (0, 0, lz)
    shoot(f'{PREV}/{name}.png', (d*.50, -d*.84, lz+d*.32), look, 50, (800, 640))
    if back: shoot(f'{PREV}/{name}_back.png', (-d*.62, d*.74, lz+d*.42), look, 50, (640, 512))
    if fp is not False: human(f'{PREV}/{name}_fp.png', objs+E, *(fp or (min(2.2, hi.z*.42),)), on_plinth=on_plinth)
    return objs

# ================================================================ 15. Plinth
if want('Plinth'):
    reset(); P = make_plinth()
    fin('Plinth', {'Plinth': P}, ao=.5, view=(9, 0), fp=(.2,), on_plinth=False)

# ================================================================ 14. Tube
if want('Tube'):
    reset(); G = []; C = []
    G.append(lath('gl', [(.150, -.43), (.150, -.2), (.150, 0), (.150, .2), (.150, .43)], 'Glass', n=28, ang=60))     # open sleeve, faces out
    for s in (-1, 1):
        prof = fillet([(0, .375), (.140, .375), (.165, .40), (.165, .425), (.180, .44), (.180, .48), (.170, .5), (0, .5)], [0, 0, .01, 0, .006, .006, 0, 0], 2)
        o = lath('col', prof, lambda c, n: 'Lilac' if .432 < c.z < .446 or c.z > .499 else 'Chrome', n=28)
        if s < 0: xform(o, scale=(1, 1, -1)); o.data.flip_normals()
        G.append(o)
    for o in G: xform(o, rot=(-90, 0, 0))
    k = 40; C.append(tube('core', [(0, -.5+i/k, 0) for i in range(k+1)], .035, 'Glow_Lilac', 10, radii=[.030+.010*math.cos(i/k*TAU*4)**2 for i in range(k+1)]))
    fin('Tube', {'Glass': G, 'Core': C}, ao=.15, view=(2.2, 0), fp=False)


# ================================================================ 1. BaseStation
if want('BaseStation'):
    reset(); M = []; DS = []; Z0 = .2; R = 3.7; HD = 2.0; HC = 3.2; TOP = Z0+HD+HC
    M.append(pad(6.4, Z0, rim='Mint', deck='Cream', n=48, lip=.16))
    M.append(lath('walk', [(4.75, Z0-.02), (4.80, Z0+.014), (5.45, Z0+.014), (5.50, Z0-.02)], 'Lilac', n=56))
    M.append(habitat(R, HD, HC, Z0, n=48, cap='Lilac', capz=.84, k=8))
    M.append(torus('trim', R+.03, .08, 'Chrome', (0, 0, Z0+HD), n=48, k=5))
    M.append(torus('trim2', R*math.cos(math.asin(.84))+.03, .06, 'Chrome', (0, 0, Z0+HD+HC*.84), n=40, k=5))
    for a in [x*30+15 for x in range(12)]:
        if abs(((a+90+180) % 360)-180) < 28: continue
        p = Vector((R*math.cos(rad(a)), R*math.sin(rad(a)), Z0+1.15)); M += porthole(.40, p, p.xy.to_3d().normalized(), glass='Glow_Butter', n=14)
    for a in [22.5+45*x for x in range(8)]:
        if abs(((a+90+180) % 360)-180) < 40: continue
        p, nrm = dome_at(R, HD, HC, Z0, 30, a); M += porthole(.32, p, nrm, glass='Visor', n=14)
    for a in [45*x for x in range(8)]:
        if a == 270: continue
        M.append(tube('rib', [dome_at(R, HD, HC, Z0, t, a)[0]+dome_at(R, HD, HC, Z0, t, a)[1]*.02 for t in range(2, 57, 7)], .065, 'Lilac', 6))
    for sx in (-1, 1):
        M.append(lath('planter', fillet([(0, Z0), (.40, Z0), (.48, Z0+.45), (.52, Z0+.50), (.46, Z0+.52), (0, Z0+.48)], [0, .04, .04, .02, .02, 0], 2), lambda c, n: 'Butter' if c.z > Z0+.44 else 'Bubblegum', (sx*1.95, -5.35, 0), n=12))
        for q, (dx, dy, dz, r) in enumerate(((0, 0, .78, .36), (.18, -.1, .64, .26), (-.17, .06, .66, .27))):
            M.append(sphere('shrub', r, 'Leaf' if q == 0 else 'Leaf_Dark', (sx*1.95+dx, -5.35+dy, Z0+dz), u=10, v=6))
    M.append(box('path', (1.9, 1.2, .03), 'Lilac', (0, -5.75, Z0+.0), bv=.012))
    # side pods with link tunnels
    for sx, cap in ((-1, 'Mint'), (1, 'Bubblegum')):
        PR, PX = 1.3, 5.05
        pod = habitat(PR, .95, 1.25, Z0, n=24, cap=cap, capz=.40, bandz=.35, k=7); xform(pod, (sx*PX, 0, 0)); M.append(pod)
        M.append(torus('pt', PR+.02, .05, 'Chrome', (sx*PX, 0, Z0+.95), n=24, k=5))
        M.append(cyl('tun', .55, .9, 'Cream', (sx*(R+.15), 0, Z0+.85), (0, 90, 0), bv=.02, n=24))
        M.append(torus('tc', .58, .06, 'Chrome', (sx*(PX-PR-.02), 0, Z0+.85), (0, 90, 0), n=16, k=5))
        for a in (-45, 45):
            d = Vector((sx*math.cos(rad(a)), math.sin(rad(a)), 0)); M += porthole(.26, Vector((sx*PX, 0, Z0+.55))+d*PR, d, glass='Glow_Butter', n=14)
        M += bulb(.10, (sx*PX, 0, Z0+.95+1.25-.02), (0, 0, 1), 'Glow_Pink', 'Chrome', 12)
    # front vestibule with the door
    VW, VH, VF = 2.7, 3.0, -5.15
    M.append(prism('vest', arch(VW, VH, Z0-.05, 14), 1.9, 'Lilac', (0, VF+.95, 0), bv=.08, seg=3))
    M.append(frame_rr(arch(VW+.06, VH+.03, Z0-.04, 14)[1:]+[(-VW/2-.03, Z0-.04)], VF, .16, .10, 'Chrome'))
    DW, DH = 1.7, 2.55
    M.append(prism('door', arch(DW, DH, Z0, 14), .08, 'Sky', (0, VF-.02, 0), bv=.02, seg=2))
    M.append(frame_rr(arch(DW+.04, DH+.02, Z0, 14)[1:]+[(-DW/2-.02, Z0)], VF-.06, .14, .07, 'Chrome'))
    M.append(box('split', (.05, .03, DH-.05), 'Chrome', (0, VF-.07, Z0+DH/2), bv=.012))
    for sx in (-1, 1): M += porthole(.20, (sx*.42, VF-.06, Z0+1.65), (0, -1, 0), glass='Visor', n=16)
    for sx in (-1, 1): M.append(box('hand', (.05, .06, .5), 'Chrome', (sx*.13, VF-.1, Z0+1.05), bv=.02, seg=2))
    M += bulb(.11, (0, VF-.02, Z0+DH+.22), (0, -1, 0), 'Glow_Mint', 'Chrome', 12)
    # TIDYCORP marquee sign on the vestibule roof
    S = [prism('sign', rr(5.0, 1.30, .38, .38, 6), .22, 'Plum', bv=.05, seg=2), frame_rr(rr(5.08, 1.38, .41, .41, 5), -.11, .12, .08, 'Chrome'),
         text('TIDYCORP', .66, .10, 'Butter', (0, -.14, -.02), bv=0, sp=1.06, res=1)]
    S += marquee(rr(4.78, 1.10, .27, .27), 18, .055, ('Glow_Butter', 'Glow_Pink'), 'Chrome', (0, -1, 0), closed=True, n=6)
    for o in flatten(S):
        if o.name.startswith(('bs', 'bl')): xform(o, (0, -.13, 0))
    for sx in (-1, 1): S += [cyl('leg', .07, .55, 'Chrome', (sx*1.0, 0, -.8), bv=.01, n=12), box('foot', (.34, .5, .08), 'Lilac', (sx*1.0, 0, -1.05), bv=.03, seg=2)]
    place(S, (0, 0, 0), (-8, 0, 0)); place(S, (0, VF+.78, Z0+VH+1.12)); M += S
    # antenna mast; the radar dish spins about Z on top of it
    MT = TOP+.95
    M.append(lath('mast', fillet([(0, TOP-.1), (.42, TOP-.1), (.42, TOP+.10), (.16, TOP+.18), (.09, TOP+.30), (.09, MT-.2), (.15, MT-.12), (.15, MT), (0, MT)], [0, 0, .05, .05, .04, .03, .03, .02, 0], 2), lambda c, n: 'Lilac' if c.z < TOP+.16 else 'Chrome', n=16))
    DS.append(lath('turn', fillet([(0, MT), (.26, MT), (.26, MT+.12), (0, MT+.12)], [0, .03, .03, 0], 2), 'Bubblegum', n=24))
    for sx in (-1, 1): DS.append(box('fork', (.06, .14, .52), 'Chrome', (sx*.20, 0, MT+.36), bv=.025, seg=2))
    dish = lath('dish', [(0, -.02), (.30, .02), (.58, .11), (.85, .27), (.89, .31), (.86, .34), (.58, .17), (.30, .08), (0, .05)], lambda c, n: 'Chrome' if math.hypot(c.x, c.y) > .84 else ('Cream' if n.z > 0 else 'Bubblegum'), n=36, ang=50)
    hub = cyl('hub', .12, .14, 'Chrome', (0, 0, -.05), bv=.02, n=16)
    feed = [tube('st', [(.62*math.cos(rad(a)), .62*math.sin(rad(a)), .13), (0, 0, .62)], .018, 'Chrome', 6) for a in (90, 210, 330)]+list(bulb(.06, (0, 0, .60), (0, 0, 1), 'Glow_Pink', 'Chrome', 10))
    D2 = [dish, hub]+feed; place(D2, rot=(42, 0, 0)); place(D2, (0, -.05, MT+.62)); DS += D2
    for sx in (-1, 1): DS.append(cyl('axle', .07, .14, 'Chrome', (sx*.24, 0, MT+.62), (0, 90, 0), bv=.01, n=12))
    # landing lights round the deck
    for i in range(14):
        a = 360*i/14+12.86
        p = (5.95*math.cos(rad(a)), 5.95*math.sin(rad(a)), Z0)
        if abs(((a+90+180) % 360)-180) < 9: continue
        M += bulb(.09, p, (0, 0, 1), ('Glow_Mint', 'Glow_Pink')[i % 2], 'Chrome', 6)
    fin('BaseStation', {'BaseStation': M, 'Dish': DS}, pivots={'Dish': (0, 0, MT)}, moving=('Dish',), ao=1.2, view=(22, 2.6), fp=(2.6, 14.4), on_plinth=False)

# ================================================================ 2. Cannon
if want('Cannon'):
    reset(); M = []; B = []; Z0 = .2; PIV = Vector((0, .18, 2.5)); ELEV = 62; RB = .64; CX = .92
    MD = Vector((0, -.70, .71)).normalized(); MC = Vector((0, -1.40, 1.42))
    def cutter(grow=0):
        c = lath('cut', [(r+grow if r else 0, z) for r, z in [(0, -1.2), (.36, -1.2), (.41, -.78), (.59, -.42), (.81, -.14), (.93, -.03), (1.0, .6), (0, .6)]], 'Cream', n=40); return aim(c, MC, MD)
    def carve(o, grow=0):
        md = o.modifiers.new('bo', 'BOOLEAN'); md.object = cutter(grow); md.operation = 'DIFFERENCE'; md.solver = 'EXACT'; cut = md.object; apply_mods(o); bpy.data.objects.remove(cut); return o
    M.append(pad(2.08, Z0, rim='LilacDark', deck='Cream', lip=.10))
    M.append(carve(lath('base', fillet([(0, Z0-.05), (1.70, Z0-.05), (1.82, Z0+.20), (1.86, .62), (1.80, .98), (1.55, 1.12), (1.05, 1.14), (0, 1.14)], [0, .03, .12, .2, .12, .1, 0, 0], 4), bands('Lilac', .70, 'Cream'), n=48)))
    M.append(carve(torus('bt', 1.87, .055, 'Chrome', (0, 0, .70), n=48, k=6), -.004))
    for i in range(16):
        a = 360*i/16+11.25
        if abs(((a+90+180) % 360)-180) < 34: continue
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0)); M += bulb(.07, d*1.84+Vector((0, 0, .44)), d, ('Glow_Pink', 'Glow_Butter')[i % 2], 'Chrome', 8)
    M.append(carve(lath('ring', fillet([(0, 1.10), (1.30, 1.10), (1.30, 1.24), (0, 1.24)], [0, .04, .04, 0], 2), 'Chrome', n=40), -.004))     # 4 mm chrome lip proud of the cream cut
    # cheek plates holding the trunnion, with sparkle badges
    ck = fillet([(-1.0, 1.15), (1.05, 1.15)]+[(PIV.y+.80*math.cos(rad(a)), PIV.z+.80*math.sin(rad(a))) for a in range(0, 181, 15)]+[(-1.0, 1.15)], [0, .2]+[0]*13+[.3, 0], 4)[:-1]
    for sx in (-1, 1):
        M.append(side('cheek', ck, .26, 'Mint', sx*CX, bv=.06, seg=3))
        M.append(lath('pin', fillet([(0, 0), (.34, 0), (.34, .10), (.22, .16), (0, .17)], [0, .03, .04, .04, 0], 3), lambda c, n: 'Bubblegum' if math.hypot(c.x, c.y) < .2 and c.z > .12 else 'Chrome', (sx*(CX+.11), PIV.y, PIV.z), (0, sx*90, 0), n=24))
        st = prism('star', star(.20, .08, 4, 90), .04, 'Butter', bv=.01, seg=1); xform(st, rot=(0, 0, sx*90)); xform(st, (sx*(CX+.14), -.35, 1.55)); M.append(st)
    # cradle sleeve the barrel slides through (part of the body, so it stays put on recoil)
    cr = lath('cradle', fillet([(RB+.04, -.34), (RB+.16, -.34), (RB+.16, .34), (RB+.04, .34)], [0, .05, .05, 0], 2), bands('Chrome', -.20, 'Butter', .20, 'Chrome'), n=40)
    xform(cr, rot=(-(90-ELEV), 0, 0)); xform(cr, PIV); M.append(cr)
    # hopper: a wide candy funnel mouth facing the player, set into the turret
    fun = lath('funnel', [(0, -1.15), (.36, -1.15), (.40, -.78), (.58, -.42), (.80, -.14), (.92, -.03), (.97, .05), (.92, .11), (.83, .07), (.58, -.28), (.36, -.60), (.31, -.78), (0, -.78)],
               lambda c, n: 'Chrome' if math.hypot(c.x, c.y) > .87 and c.z > -.08 else ('Glow_Pink' if c.z < -.76 and n.z > .5 else ('Candy_Butter' if n.x*c.x+n.y*c.y < 0 else ('Bubblegum' if int((math.atan2(c.y, c.x) % TAU)/TAU*16) % 2 else 'Candy_Pink'))), n=40, ang=40)
    F = [fun]
    for i in range(12):
        a = 30*i+15; d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0)); F += bulb(.045, d*.935+Vector((0, 0, .095)), Vector((0, 0, 1)), ('Glow_Butter', 'Glow_Pink')[i % 2], 'Chrome', 8)
    aims(F, MC, MD); M += F
    # barrel, built along +Z from its trunnion and tilted afterwards
    L0, L1 = -1.0, 3.05; tw = 1.15
    def rz(z): return RB-.10*(z+.55)/3.3
    bp = [(0, L0), (RB-.18, L0), (RB-.04, L0+.10), (RB, L0+.28), (RB, -.55)]+[(rz(z), z) for z in [-.55+.15*i for i in range(1, 23)] if z < 2.75]+[(rz(2.75), 2.75), (0, 2.75)]
    bar = lath('barrel', bp, 'Butter', n=48, ang=50)
    deform(bar, lambda v: Vector(Matrix.Rotation(v.z*tw, 3, 'Z') @ v) if v.z > -.56 else v)
    paint(bar, lambda c, n: 'Bubblegum' if c.z < -.54 else ('Butter' if int(((math.atan2(c.y, c.x)-c.z*tw) % TAU)/TAU*8) % 2 else 'Bubblegum'))
    B.append(bar)
    for z, w in ((-.52, .07), (.95, .06), (2.0, .06)):
        r = rz(z); B.append(lath('br', fillet([(r-.02, z-w), (r+.06, z-w), (r+.06, z+w), (r-.02, z+w)], [0, .025, .025, 0], 2), 'Chrome', n=40))
    r = rz(2.75); B.append(lath('muzzle', fillet([(r-.03, 2.70), (r+.05, 2.72), (r+.17, 2.92), (r+.19, L1), (r+.13, L1+.04), (r+.01, L1+.02), (r-.05, 2.96), (.0, 2.96)], [0, .04, .06, .03, .02, .02, .02, 0], 3), lambda c, n: 'Ink' if math.hypot(c.x, c.y) < r-.06 else 'Chrome', n=40))
    B.append(torus('glow', r+.05, .05, 'Glow_Pink', (0, 0, L1+.035), n=40, k=8))
    def tilt(objs):
        b = next(o for o in objs if o.name == 'Barrel'); b.location = PIV; b.rotation_euler = (rad(-(90-ELEV)), 0, 0)
    bar_of = lambda objs: next(o for o in objs if o.name == 'Barrel')
    fin('Cannon', {'Cannon': M, 'Barrel': B}, pivots={'Barrel': (0, 0, 0)}, moving=('Barrel',), post=tilt, ao=.8, view=None,
        empties=[lambda objs: empty('Mouth', MC), lambda objs: empty('Muzzle', bar_of(objs).matrix_world @ Vector((0, 0, L1)), bar_of(objs), Euler((rad(-(90-ELEV)), 0, 0)).to_matrix())], fp=(2.6,))

# ================================================================ 3. Locker
if want('Locker'):
    reset(); M = []; DP = []; Z0 = .15; W, D, H = 1.5, .95, 1.75; FY = -D/2
    M.append(pad(1.18, Z0, 'Mint', 'Cream', lip=.08))
    M.append(cuts(prism('body', rr(W, H, .10, .22), D, 'Lilac', (0, 0, Z0+H/2), bv=.06, seg=3), y=[-.2, .2], z=[Z0+.5, Z0+1.0, Z0+1.5]))
    M.append(cuts(prism('face', rr(W-.16, H-.14, .06, .14), .05, 'Cream', (0, FY-.01, Z0+H/2), bv=.02, seg=2), x=[-.4, 0, .4], z=[Z0+.5, Z0+1.0, Z0+1.5]))
    # crown sign with bulbs
    CZ = Z0+H-.02; cw, ch = 1.46, .44
    crown = [(-cw/2, 0), (cw/2, 0)]+[(cw/2*math.cos(rad(a)), ch*math.sin(rad(a))) for a in range(0, 181, 10)]
    M.append(cuts(prism('crown', fillet(crown+[crown[0]], [0, .05]+[0]*19+[.05, 0], 2)[:-1], .80, 'Bubblegum', (0, .02, CZ), bv=.05, seg=3), x=[-.45, -.15, .15, .45], z=[CZ+.15, CZ+.3]))
    M.append(text('TIDYCORP', .11, .04, 'White', (0, -.395, CZ+.13), res=1))
    for i in range(9):
        a = 10+160*i/8; M += bulb(.04, (math.cos(rad(a))*(cw/2-.09), -.385, CZ+math.sin(rad(a))*(ch-.08)+.0), (0, -1, 0), ('Glow_Butter', 'Glow_Pink')[i % 2], 'Chrome', 8)
    M += bulb(.07, (0, .02, CZ+ch+.0), (0, 0, 1), 'Glow_Mint', 'Chrome', 10)
    # screen
    SZ = Z0+1.22; sw, sh = 1.06, .66
    M.append(prism('bez', rr(sw+.14, sh+.14, .09, .09), .05, 'Plum', (0, FY-.04, SZ), bv=.015, seg=2))
    M.append(frame_rr(rr(sw+.16, sh+.16, .10, .10, cy=SZ), FY-.06, .05, .04, 'Chrome'))
    scr = prism('Display', rr(sw, sh, .05, .05), .02, 'Screen', (0, FY-.07, SZ), bv=0); uv_plane(scr); DP.append(scr)
    # button deck, coin slot, pickup bin
    BZ = Z0+.70
    M.append(prism('bp', rr(.66, .36, .07, .07), .05, 'Plum', (-.30, FY-.04, BZ), bv=.015, seg=2))
    for j, row in enumerate((('Coral', 'Butter', 'Mint'), ('Sky', 'Bubblegum', 'Lilac'))):
        for i, m in enumerate(row):
            p = Vector((-.50+.20*i, FY-.065, BZ+.08-.16*j))
            M.append(aim(lathe('bb', [(.07, -.01), (.075, .012), (.07, .02)], 'Chrome', n=16), p, (0, -1, 0)))
            M.append(aim(lathe('bt', fillet([(.058, .0), (.058, .035), (0, .052)], [0, .02, 0], 3), m, n=16, angle=60), p+Vector((0, -.012, 0)), (0, -1, 0)))
    M.append(prism('cs', rr(.26, .36, .05, .05), .05, 'Chrome', (.36, FY-.04, BZ), bv=.015, seg=2))
    M.append(box('slot', (.035, .03, .15), 'Ink', (.36, FY-.068, BZ+.06), bv=.012))
    M.append(place(coin(.055, .02, 'Gold', 'G', detail=1, n=16), (.36, FY-.07, BZ-.09), (90, 0, 0)))
    M.append(prism('bin', rr(.86, .26, .06, .06), .05, 'Ink', (0, FY-.035, Z0+.30), bv=.012, seg=2))
    M.append(frame_rr(rr(.90, .30, .08, .08, cy=Z0+.30), FY-.05, .05, .035, 'Chrome'))
    M.append(prism('flap', rr(.80, .16, .03, .03), .02, 'Visor', (0, FY-.06, Z0+.33), (12, 0, 0), bv=.005))
    # TidyCorp sparkle badges on the sides, little feet
    for sx in (-1, 1):
        bd = [cyl('bd', .26, .05, 'Bubblegum', (0, 0, 0), (90, 0, 0), bv=.015, n=28), prism('star', star(.19, .07, 4, 90), .03, 'Butter', (0, -.035, 0), bv=.008, seg=1), torus('br', .26, .02, 'Chrome', (0, -.01, 0), (90, 0, 0), n=28, k=6)]
        place(bd, rot=(0, 0, sx*90)); place(bd, (sx*(W/2+.025), 0, Z0+1.15)); M += bd
    for sx in (-1, 1):
        for sy in (-1, 1): M.append(lath('ft', fillet([(0, Z0-.02), (.10, Z0-.02), (.12, Z0+.04), (0, Z0+.06)], [0, .02, .02, 0], 2), 'Chrome', (sx*.6, sy*.33, 0), n=12))
    fin('Locker', {'Locker': M, 'Display': DP}, ao=.5, view=None, fp=(1.3,))

# ================================================================ 4. Catcher
if want('Catcher'):
    reset(); M = []; Z0 = .15; DZ = 2.42; TILT = 14
    M.append(pad(1.35, Z0, 'Sky', 'Cream', lip=.09))
    M.append(lath('drum', fillet([(0, Z0-.05), (.95, Z0-.05), (1.0, Z0+.12), (1.0, .80), (.92, .96), (.40, 1.02), (0, 1.02)], [0, .03, .08, .14, .12, 0, 0], 3), bands('SkyDark', Z0+.18, 'Sky', .84, 'Cream'), n=40))
    M.append(torus('dt', 1.0, .045, 'Chrome', (0, 0, .82), n=40, k=6))
    M += porthole(.27, (0, -1.0, .52), (0, -1, 0), glass='Crystal_Lilac')
    for z in (1.55, 1.95): M.append(torus('pc', .15, .035, 'Chrome', (0, 0, z), n=20, k=6))
    for a in (-35, 35): d = Vector((math.sin(rad(a)), -math.cos(rad(a)), 0)); M += bulb(.05, d*1.0+Vector((0, 0, .52)), d, 'Glow_Mint', 'Chrome', 8)
    M.append(lath('pole', fillet([(0, .98), (.28, .98), (.28, 1.12), (.15, 1.20), (.14, DZ-.42), (.19, DZ-.36), (.17, DZ-.28), (0, DZ-.26)], [0, .03, .04, .04, .03, .03, .03, 0], 3), lambda c, n: 'Mint' if c.z < 1.17 or c.z > DZ-.43 else 'Sky', n=24))
    M.append(sphere('ball', .16, 'Chrome', (0, 0, DZ-.27), u=20, v=12))
    D = []
    prof = [(0, -.36), (.16, -.36), (.20, -.26), (.45, -.17), (.75, -.02), (.98, .16), (1.06, .26), (1.02, .30), (.92, .22), (.70, .08), (.42, -.04), (.22, -.10), (.18, -.12), (0, -.12)]
    D.append(lath('mitt', prof, lambda c, n: 'Ink' if math.hypot(c.x, c.y) < .2 and n.z > .3 else ('Felt_Butter' if n.x*c.x+n.y*c.y < 0 or (n.z > .7 and c.z > -.13) else 'Peach'), n=40, ang=45))
    D.append(torus('rim', 1.04, .105, 'Coral', (0, 0, .27), n=40, k=10))
    D.append(torus('glw', .21, .03, 'Glow_Mint', (0, 0, -.105), n=24, k=6))
    for i in range(16):
        a = rad(360*i/16+11.25); rv = Vector((math.cos(a), math.sin(a), 0)); c = rv*1.04+Vector((0, 0, .27))
        D.append(tube('lace', [c+(rv*math.cos(b)+Vector((0, 0, 1))*math.sin(b))*.125+Vector((-rv.y, rv.x, 0))*.035*math.sin(b) for b in [TAU*j/8 for j in range(8)]], .017, 'Rope', 6, closed=True))
    for a in (60, 120, 180, 240, 300, 0):
        D.append(tube('seam', [(.24*math.cos(rad(a)), .24*math.sin(rad(a)), -.08), (.62*math.cos(rad(a)), .62*math.sin(rad(a)), .035), (.97*math.cos(rad(a)), .97*math.sin(rad(a)), .20)], .014, 'Rope', 5, smooth_pts=3))
    D.append(lath('neck', fillet([(0, -.46), (.13, -.46), (.13, -.30), (0, -.30)], [0, .02, .02, 0], 2), 'Chrome', n=16))
    place(D, rot=(TILT, 0, 0)); place(D, (0, 0, DZ)); M += D
    MC = Vector((0, 0, DZ)) + Euler((rad(TILT), 0, 0)).to_matrix() @ Vector((0, 0, .10))
    fin('Catcher', {'Catcher': M}, ao=.6, view=None, empties=[lambda objs: empty('Mouth', MC)], fp=(1.5,))

# ================================================================ 5. Sifter
if want('Sifter'):
    reset(); M = []; DR = []; Z0 = .15; AZ = 1.78; RD = .74
    M.append(pad(2.1, Z0, 'Mint', 'Cream', lip=.10))
    M.append(box('house', (2.5, 1.45, .72), 'Cream', (0, .05, Z0+.36), bv=.14, seg=3))
    M.append(box('band', (2.54, 1.49, .16), 'Mint', (0, .05, Z0+.14), bv=.06, seg=2))
    M += porthole(.22, (.62, -.68, Z0+.40), (0, -1, 0), glass='Crystal_Lilac')
    M += porthole(.22, (-.62, -.68, Z0+.40), (0, -1, 0), glass='Crystal_Pink')
    up = fillet([(-.45, Z0+.6), (.45, Z0+.6)]+[(.36*math.cos(rad(a)), AZ+.36*math.sin(rad(a))) for a in range(0, 181, 15)]+[(-.45, Z0+.6)], [0, 0]+[0]*13+[0, 0], 3)[:-1]
    for sx in (-1, 1):
        M.append(side('up', up, .22, 'Lilac', sx*1.22, bv=.05, seg=3))
        M.append(lath('hub', fillet([(0, 0), (.22, 0), (.22, .08), (.12, .13), (0, .14)], [0, .02, .03, .03, 0], 2), lambda c, n: 'Butter' if math.hypot(c.x, c.y) < .12 and c.z > .1 else 'Chrome', (sx*1.33, 0, AZ), (0, sx*90, 0), n=20))
    # drum: lathe about Z then laid along X
    L = 1.0
    prof = fillet([(0, -L), (RD-.12, -L), (RD, -L+.10), (RD, -.45), (RD, -.20), (RD, .20), (RD, .45), (RD, L-.10), (RD-.12, L), (0, L)], [0, .05, .08, 0, 0, 0, 0, .08, .05, 0], 3)
    DR.append(lath('drum', prof, lambda c, n: 'Glass' if abs(c.z) < .44 else 'Bubblegum', n=36))
    DR.append(cyl('in', RD-.07, .9, 'Crystal_Lilac', bv=0, n=24))
    rnd = random.Random(2)
    for i in range(14):
        a = rnd.uniform(0, TAU); z = rnd.uniform(-.36, .36)
        sp = xform(prism('spk', star(.075, .022, 4, 90), .01, 'Glow_White', bv=0), rot=(-90, 0, 0))     # XZ outline turned to face +Z
        DR.append(aim(sp, (math.cos(a)*(RD-.06), math.sin(a)*(RD-.06), z), (math.cos(a), math.sin(a), 0), rnd.uniform(0, 90)))
    for z in (-.45, .45, -L+.14, L-.14): DR.append(torus('hp', RD+.01, .04, 'Chrome', (0, 0, z), n=36, k=6))
    for z in (-.72, .72):
        for i in range(10):
            a = rad(36*i+(18 if z > 0 else 0)); DR.append(disc(.055, 'Plum', (math.cos(a)*(RD+.003), math.sin(a)*(RD+.003), z), (math.cos(a), math.sin(a), 0), n=8))
    for z in (-L, L):
        for i in range(2): DR.append(box('sp', (.09, RD*1.25, .03), 'Butter', (0, 0, z), (0, 0, 45+90*i), bv=.012))
        DR.append(cyl('ec', .13, .06, 'Chrome', (0, 0, z), bv=.02, n=16))
    place(DR, rot=(0, 90, 0)); place(DR, (0, 0, AZ))
    # input hopper with a glitter pile, chute into the drum
    HX, HY = .0, .10
    hop = lath('hop', [(0, -.40), (.16, -.40), (.18, -.20), (.50, .22), (.56, .30), (.52, .34), (.46, .27), (.14, -.12), (0, -.14)], lambda c, n: 'Chrome' if math.hypot(c.x, c.y) > .5 else ('Butter' if n.x*c.x+n.y*c.y > 0 else 'Candy_Butter'), n=32)
    pile = lath('pile', [(.47, .24), (.35, .33), (.18, .40), (0, .42)], 'Crystal_Lilac', n=24, ang=80)
    H = [hop, pile]; place(H, (0, HY, AZ+RD+.47))
    M += H
    M.append(tube('bridge', [(-1.22, 0, AZ+.30), (-1.20, .05, AZ+RD+.10), (-.9, .08, AZ+RD+.30), (-.30, HY, AZ+RD+.40), (.30, HY, AZ+RD+.40), (.9, .08, AZ+RD+.30), (1.20, .05, AZ+RD+.10), (1.22, 0, AZ+.30)], .07, 'Lilac', 10, smooth_pts=4))
    # output chute and tray of sequins at the front
    ch = [(-.32, .06), (-.30, .0), (.30, .0), (.32, .06), (.27, .06), (.25, .045), (-.25, .045), (-.27, .06)]
    M.append(sweep('chute', [(0, -.55, Z0+.95), (0, -1.05, Z0+.62), (0, -1.45, Z0+.42)], ch, 'Sky', up=(0, 0, 1)))
    M.append(box('tray', (.95, .55, .26), 'Bubblegum', (0, -1.62, Z0+.13), bv=.08, seg=2))
    M.append(box('trayin', (.82, .42, .04), 'Plum', (0, -1.62, Z0+.255), bv=.015))
    rnd = random.Random(5)
    for i in range(26):
        x, y = rnd.uniform(-.36, .36), rnd.uniform(-1.80, -1.45); z = Z0+.27+.04*rnd.random()
        M.append(cyl('sq', .055, .014, 'Sequin', (x, y, z), (rnd.uniform(-25, 25), rnd.uniform(-25, 25), 0), bv=0, n=8))
    for i in range(6):
        t = (i+.5)/6; M.append(cyl('sq', .055, .014, 'Sequin', (rnd.uniform(-.15, .15), -.6-.85*t, Z0+.98-.52*t), (-35, rnd.uniform(-20, 20), 0), bv=0, n=8))
    fin('Sifter', {'Sifter': M, 'Drum': DR}, pivots={'Drum': (0, 0, AZ)}, moving=('Drum',), ao=.6, view=None, fp=(1.4,))

# ================================================================ 6. Fuser
if want('Fuser'):
    reset(); M = []; PL = []; GM = []; Z0 = .15; TZ = Z0+.55
    M.append(pad(2.1, Z0, 'Lilac', 'Cream', lip=.10))
    M.append(box('plat', (3.0, 1.55, .55), 'Cream', (0, .05, Z0+.27), bv=.14, seg=3))
    M.append(box('band', (3.04, 1.59, .14), 'Bubblegum', (0, .05, Z0+.12), bv=.06, seg=2))
    # press: column, arm, plunger over an anvil
    PX = -.78
    M.append(box('col', (.62, .50, 2.2), 'Bubblegum', (PX, .42, TZ+1.05), bv=.16, seg=3))
    M.append(box('arm', (.74, 1.15, .52), 'Bubblegum', (PX, .05, TZ+2.05), bv=.18, seg=3))
    M.append(lath('cap', fillet([(0, -.02), (.30, -.02), (.30, .12), (0, .14)], [0, .03, .06, 0], 3), 'Chrome', (PX, -.22, TZ+1.79), (180, 0, 0), n=24))
    M += porthole(.13, (PX, .18, TZ+1.5), (0, -1, 0), glass='Glow_Pink')
    for k in range(3): M.append(box('vent', (.40, .03, .05), 'Chrome', (PX, .165, TZ+.55+.12*k), bv=.012))
    M.append(lath('anvil', fillet([(0, TZ-.02), (.42, TZ-.02), (.42, TZ+.10), (.28, TZ+.18), (.28, TZ+.30), (.40, TZ+.38), (.40, TZ+.48), (0, TZ+.48)], [0, .03, .04, .04, .04, .03, 0, 0], 3), bands('LilacDark', TZ+.36, 'Chrome'), (PX, -.22, 0), n=32))
    M.append(torus('seam', .40, .025, 'Glow_Pink', (PX, -.22, TZ+.37), n=32, k=6))
    PT = TZ+1.79
    PL.append(cyl('rod', .085, 1.0, 'Chrome', (PX, -.22, PT-.45), bv=.01, n=16))
    PL.append(lath('head', fillet([(0, PT-1.12), (.30, PT-1.12), (.32, PT-1.02), (.32, PT-.86), (.20, PT-.80), (.12, PT-.78), (0, PT-.78)], [0, .03, .04, .05, .03, 0, 0], 3), bands('Lilac', PT-1.08, 'Butter'), (PX, -.22, 0), n=32))
    PL.append(torus('hr', .325, .03, 'Chrome', (PX, -.22, PT-1.0), n=32, k=6))
    # display dome with the disco gem
    DX = .82; DY = -.18
    M.append(lath('ped', fillet([(0, TZ-.02), (.60, TZ-.02), (.60, TZ+.30), (.52, TZ+.36), (0, TZ+.36)], [0, .03, .06, .03, 0], 3), bands('Mint', TZ+.22, 'Cream'), (DX, DY, 0), n=40))
    M.append(torus('dr', .56, .045, 'Chrome', (DX, DY, TZ+.37), n=40, k=6))
    M.append(lath('dome', [(.55, TZ+.36)]+[(.55*math.cos(rad(a)), TZ+.36+.62*math.sin(rad(a))) for a in range(10, 91, 10)], 'Glass', (DX, DY, 0), n=40, ang=60))
    M += bulb(.05, (DX, DY, TZ+.98), (0, 0, 1), 'Glow_Pink', 'Chrome', 8)
    GZ = TZ+.72
    g = gem(.31, 'Crystal_Pink', 10, loc=(0, 0, 0)); xform(g, (DX, DY, GZ)); GM.append(g)
    M.append(lath('stand', [(0, TZ+.35), (.10, TZ+.35), (.04, TZ+.40), (.03, GZ-.30), (0, GZ-.28)], 'Chrome', (DX, DY, 0), n=12))
    # glitter and sequin tanks feeding the press
    for tx, fill in ((-.02, 'Crystal_Lilac'), (.62, 'Crystal_Pink')):
        ty = .55
        M.append(lath('tb', fillet([(0, TZ-.02), (.30, TZ-.02), (.30, TZ+.10), (0, TZ+.10)], [0, .03, .03, 0], 2), 'Chrome', (tx, ty, 0), n=24))
        M.append(lath('tg', [(.25, TZ+.10)]+[(.25, TZ+.10+.9*i/4) for i in range(1, 5)]+[(.25*math.cos(rad(a)), TZ+1.0+.20*math.sin(rad(a))) for a in range(20, 91, 20)], 'Glass', (tx, ty, 0), n=24))
        M.append(lath('tf', [(0, TZ+.08), (.22, TZ+.08), (.22, TZ+.70), (.12, TZ+.76), (0, TZ+.78)], fill, (tx, ty, 0), n=20))
        M.append(lath('tc', fillet([(0, TZ+1.18), (.18, TZ+1.18), (.18, TZ+1.26), (0, TZ+1.30)], [0, .02, .03, 0], 2), 'Chrome', (tx, ty, 0), n=20))
        M.append(tube('feed', [(tx, ty, TZ+1.28), (tx, ty, TZ+1.55), (tx-.2, ty-.1, TZ+1.85), (PX+.35, .1, TZ+2.0)], .05, 'Chrome', 8, smooth_pts=4))
    M.append(tube('out', [(PX+.40, -.22, TZ+.20), (.0, -.30, TZ+.12), (DX-.55, DY-.1, TZ+.12)], .06, 'Sky', 10, smooth_pts=4))
    fin('Fuser', {'Fuser': M, 'Plunger': PL, 'Gem': GM}, pivots={'Plunger': (PX, -.22, PT), 'Gem': (DX, DY, GZ)}, moving=('Plunger', 'Gem'), ao=.6, view=None, fp=(1.5,))

# ================================================================ 7. LaunchPad
if want('LaunchPad'):
    reset(); M = []; RK = []; Z0 = .3
    def deck(c, n):
        r = math.hypot(c.x, c.y)
        if c.z < Z0-.02: return 'Lilac' if c.z > 0 else 'LilacDark'
        if r > 1.72: return 'Chrome' if r > 2.0 else ('Hazard' if int((math.atan2(c.y, c.x) % TAU)/TAU*24) % 2 else 'Ink')
        if r < .80: return 'Gunmetal'
        if r < .92: return 'Glow_Butter'
        return 'Cream'
    M.append(lath('deck', fillet([(0, -.4), (2.08, -.4), (2.15, -.30), (2.15, Z0-.08), (2.05, Z0), (2.0, Z0), (1.72, Z0), (1.4, Z0), (.92, Z0), (.80, Z0), (.5, Z0), (0, Z0)], [0, 0, .04, .05, .02, 0, 0, 0, 0, 0, 0, 0], 3), deck, n=48))
    for i in range(8):
        a = rad(45*i); M.append(box('grate', (.06, .70, .02), 'Slate', (.40*math.cos(a), .40*math.sin(a), Z0+.005), (0, 0, 45*i+90), bv=0))
    for i in range(8):
        a = 45*i+22.5; d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0)); M += bulb(.06, d*1.55+Vector((0, 0, Z0)), (0, 0, 1), ('Glow_Butter', 'Glow_Red')[i % 2], 'Chrome', 8)
    # rocket (origin at its base on the deck)
    rp = fillet([(0, .10), (.20, .10), (.30, .02), (.34, .02), (.30, .26), (.40, .34), (.44, .55), (.46, 1.0), (.45, 1.45), (.40, 1.78), (.28, 2.10), (.12, 2.38), (0, 2.50)], [0, .02, .02, 0, .04, .06, .08, .1, .1, .1, .08, .06, 0], 3)
    RK.append(lath('rocket', rp, lambda c, n: 'Chrome' if c.z < .30 else ('Butter' if .62 < c.z < .80 else ('Bubblegum' if c.z > 1.70 else 'Cream')), n=40, ang=40))
    RK.append(sphere('tip', .06, 'Chrome', (0, 0, 2.49), u=12, v=8))
    for z in (.62, .80, 1.70): RK.append(torus('rr', .47 if z < 1 else .425, .025, 'Chrome', (0, 0, z), n=40, k=6))
    RK += porthole(.16, (0, -.46, 1.10), (0, -1, 0), glass='Glow_Butter', n=16)
    fin_o = fillet([(0, .55), (0, 1.10), (.38, .55), (.42, .0), (.30, .0), (.0, .30)], [0, .05, .12, .04, .04, 0], 3)
    for i in range(3):
        f = prism('fin', [(x+.40, z) for x, z in fin_o[::-1]], .10, 'Mint', bv=.04, seg=2); xform(f, rot=(0, 0, 90+120*i+30)); RK.append(f)
    for i in range(3): RK.append(sphere('foot', .07, 'Chrome', (.80*math.cos(rad(120*i+120)), .80*math.sin(rad(120*i+120)), .05), u=12, v=8))
    RK.append(lath('flame', [(0, .10), (.16, .10), (.08, -.02), (0, -.05)], 'Glow_Butter', n=16))
    place(RK, (0, 0, Z0))
    # gantry tower and arm
    GX, GY = 1.42, .55
    for sx in (-1, 1):
        for sy in (-1, 1): M.append(cyl('post', .045, 2.55, 'Sky', (GX+sx*.22, GY+sy*.22, Z0+1.27), bv=.01, n=10))
    for k in range(5):
        z0 = Z0+.15+.48*k
        for a, (dx, dy) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
            p0 = Vector((GX, GY, 0))+Vector((dx*.22-dy*.22, dy*.22+dx*.22, z0)); p1 = Vector((GX, GY, 0))+Vector((dx*.22+dy*.22, dy*.22-dx*.22, z0+.48))
            M.append(tube('brace', [p0, p1], .022, 'Butter', 6))
    M.append(box('gtop', (.62, .62, .10), 'Sky', (GX, GY, Z0+2.58), bv=.04))
    M += bulb(.07, (GX, GY, Z0+2.63), (0, 0, 1), 'Glow_Red', 'Chrome', 8)
    AZ = Z0+1.40; th = math.atan2(GY, GX); dv = Vector((math.cos(th), math.sin(th), 0))
    M.append(tube('arm', [Vector((GX, GY, AZ))-dv*.2, dv*.58+Vector((0, 0, AZ))], .075, 'Sky', 12))
    M.append(lath('clamp', fillet([(.49, -.08), (.58, -.08), (.58, .08), (.49, .08)], [0, .03, .03, 0], 2), 'Chrome', (0, 0, AZ), n=40))

    fin('LaunchPad', {'LaunchPad': M, 'Rocket': RK}, pivots={'Rocket': (0, 0, Z0)}, moving=('Rocket',), ao=.6, view=None, fp=(1.5,))

# ================================================================ 8. Sunflower
def clip_x(poly, lo, hi):
    """Clip a convex XZ polygon to lo <= x <= hi."""
    def cut(P, x0, keep):
        out = []
        for i in range(len(P)):
            a, b = P[i], P[(i+1) % len(P)]; ia, ib = keep(a[0]), keep(b[0])
            if ia: out.append(a)
            if ia != ib: t = (x0-a[0])/(b[0]-a[0]); out.append((x0, a[1]+(b[1]-a[1])*t))
        return out
    return cut(cut(poly, lo, lambda x: x >= lo), hi, lambda x: x <= hi)

if want('Sunflower'):
    reset(); M = []; HD = []; Z0 = .15; NK = Vector((0, 0, 3.22))
    M.append(pad(1.15, Z0, 'Mint', 'Cream', lip=.08))
    M.append(lath('pot', fillet([(0, Z0-.05), (.60, Z0-.05), (.66, Z0+.08), (.82, .74), (.92, .80), (.92, .94), (.84, .97), (.78, .90), (0, .90)], [0, .03, .05, .05, .03, .03, .02, .02, 0], 3),
                  lambda c, n: 'Plum' if c.z > .89 and math.hypot(c.x, c.y) < .79 else ('Butter' if c.z > .76 else 'Lilac'), n=40))
    for i in range(8):
        a = rad(45*i+22.5); M.append(stud(.05, (.75*math.cos(a), .75*math.sin(a), .52), (math.cos(a), math.sin(a), -.18), 'Chrome', 10))
    stem = [(0, 0, .86), (.10, .02, 1.45), (-.10, .04, 2.15), (.06, -.02, 2.80), (0, 0, NK.z)]
    M.append(tube('stem', stem, .14, 'Leaf', 14, radii=[.15, .14, .13, .12, .11], smooth_pts=5))
    def leaf(L, W, droop):
        o = grid('leaf', lambda u, v: Vector((u*L, (v-.5)*2*W*math.sin(math.pi*u)**.75*(1-.15*u), -droop*u*u+.10*(1-((v-.5)*2)**2)*math.sin(math.pi*u))), 10, 6, 'Leaf', thick=.035, offset=0, ang=60)
        rib = tube('rib', [(u*L*.92, 0, -droop*u*u+.105*math.sin(math.pi*u)+.02) for u in (.02, .3, .6, .92)], .022, 'Leaf_Dark', 6, smooth_pts=3)
        return [o, rib]
    l1 = leaf(1.05, .30, .35); place(l1, rot=(0, -28, 12)); place(l1, (.10, .02, 1.50)); M += l1
    l2 = leaf(.95, .27, .30); place(l2, rot=(0, -32, 180-10)); place(l2, (-.08, .04, 2.10)); M += l2
    # head: pivot at the top of the stem, faces -Y
    C = Vector((0, -.22, .14))
    HD.append(tube('neck', [(0, 0, -.12), (0, 0, .02), (0, -.06, .12), C+Vector((0, .25, 0))], .11, 'Leaf', 12, smooth_pts=4))
    HD.append(lath('calyx', [(0, .44), (.30, .40), (.48, .26), (.56, .08), (.56, 0), (0, 0)], 'Leaf_Dark', C, (-90, 0, 0), n=36, ang=60))
    HD.append(lath('disc', fillet([(0, -.02), (.50, -.02), (.52, .06), (.44, .14), (.20, .19), (0, .20)], [0, .02, .04, .06, .04, 0], 3), 'Coral', C, (90, 0, 0), n=36, ang=60))
    for i in range(34):
        r = .43*math.sqrt((i+.5)/34); a = i*2.39996
        z = .19-.25*r*r
        HD.append(stud(.032, C+Vector((r*math.cos(a), -z, r*math.sin(a))), (r*math.cos(a)*.6, -1, r*math.sin(a)*.6), 'Gold', 8))
    egg = [(.86+.40*math.cos(rad(a)), .21*math.sin(rad(a))*(1+.22*math.cos(rad(a)))) for a in range(0, 360, 20)]
    inner = [(.88+(x-.86)*.80, z*.74) for x, z in egg]
    for i in range(12):
        P = [prism('petal', egg, .07, 'Petal_Butter', bv=.025, seg=2)]
        for x0, x1 in ((.53, .79), (.82, 1.03), (1.06, 1.25)):
            cell = clip_x(inner, x0, x1)
            if len(cell) > 2: P.append(prism('cell', cell, .02, 'Solar', (0, -.04, 0), bv=.006, seg=1))
        for o in P: xform(o, rot=(0, 0, -14)); xform(o, rot=(0, 360*i/12+15, 0)); xform(o, C+Vector((0, .02, 0)))
        HD += P
        sp = prism('sepal', [(.62+.20*math.cos(rad(a)), .09*math.sin(rad(a))) for a in range(0, 360, 30)], .04, 'Leaf', bv=.015, seg=1); xform(sp, rot=(0, 360*i/12, 0)); xform(sp, C+Vector((0, .10, 0))); HD.append(sp)
    place(HD, NK)
    fin('Sunflower', {'Sunflower': M, 'Head': HD}, pivots={'Head': tuple(NK)}, moving=('Head',), ao=.6, view=None, fp=(2.1,))

# ================================================================ 9. Bulb
if want('Bulb'):
    reset(); M = []; GL = []; Z0 = .15
    M.append(pad(1.25, Z0, 'Lilac', 'Cream', lip=.09))
    M.append(lath('ped', fillet([(0, Z0-.05), (.96, Z0-.05), (1.02, Z0+.10), (1.02, .64), (.94, .74), (.66, .80), (0, .80)], [0, .03, .08, .12, .10, 0, 0], 3), bands('SkyDark', Z0+.16, 'Sky', .70, 'Cream'), n=48))
    M.append(torus('pt', 1.02, .04, 'Chrome', (0, 0, Z0+.16), n=48, k=6))
    sp = [(.50, .78), (.50, .84)]
    for k in range(4): z = .86+.09*k; sp += [(.54, z+.02), (.54, z+.045), (.48, z+.08)]
    sp += [(.44, 1.24), (0, 1.24)]
    M.append(lath('screw', [(0, .78)]+sp, lambda c, n: 'Plum' if c.z < .86 else 'Chrome', n=36, ang=50))
    GR, GC = .74, 1.86
    gp = [(0, 1.20), (.42, 1.20), (.43, 1.30)]+[(GR*math.cos(rad(a)), GC+GR*math.sin(rad(a))) for a in range(-50, 91, 10)]; GT = gp[-1][1]
    GL.append(lath('Glow', gp, 'Glow_Butter', n=48, ang=60))
    # chrome cage
    def gr(z):
        for (r0, z0), (r1, z1) in zip(gp[1:], gp[2:]):
            if z0 <= z <= z1: return r0+(r1-r0)*(z-z0)/(z1-z0)
        return 0
    for a in (45, 135, 225, 315):
        pts = [(math.cos(rad(a))*(gr(z)+.045), math.sin(rad(a))*(gr(z)+.045), z) for z in [1.30+.09*i for i in range(14)]]+[(0, 0, GT+.06)]
        M.append(tube('cage', pts, .028, 'Chrome', 8, smooth_pts=2))
    M.append(torus('cr', gr(GC)+.045, .035, 'Chrome', (0, 0, GC), n=48, k=6))
    M.append(lath('top', fillet([(0, GT-.02), (.15, GT-.02), (.15, GT+.04), (0, GT+.07)], [0, .02, .03, 0], 2), 'Chrome', n=20))
    # charge gauge wrapped round the pedestal front, lightning badges on the sides
    G = [cuts(prism('gp', rr(.86, .24, .07, .07), .04, 'Plum', (0, -.01, 0), bv=.012, seg=1), x=[-.3, -.2, -.1, 0, .1, .2, .3]), frame_rr([tuple(v) for v in dice(rr(.88, .26, .08, .08), .06)], -.02, .04, .03, 'Chrome')]
    for i in range(5): G.append(prism('gs', rr(.13, .14, .03, .03), .03, 'Glow_Mint' if i < 4 else 'Slate', (-.30+.15*i, -.035, 0), bv=.006, seg=1))
    for o in G: around(o, 1.02, 0, .44)
    M += G
    bolt = [(.02, .20), (-.10, -.01), (-.01, -.01), (-.05, -.20), (.10, .03), (.01, .03), (.06, .20)]
    for a in (-90, 90, 180):
        b = [prism('bolt', bolt, .04, 'Butter', bv=.008, seg=1), cyl('bb', .17, .03, 'Bubblegum', (0, .01, 0), (90, 0, 0), bv=.008, n=24)]
        for o in b: around(o, 1.02, a, .44)
        M += b
    fin('Bulb', {'Bulb': M, 'Glow': GL}, ao=.5, view=None, fp=(1.3,))

# ================================================================ 10. Hutch
if want('Hutch'):
    reset(); M = []; Z0 = .15; FZ = .60; FD = .78
    M.append(pad(1.95, Z0, 'Mint', 'Cream', lip=.10))
    for sx in (-1, 1):
        for sy in (-1, 1): M.append(lath('leg', fillet([(0, Z0-.02), (.13, Z0-.02), (.13, Z0+.06), (.09, Z0+.12), (.09, FZ), (0, FZ)], [0, .02, .03, .03, 0, 0], 2), 'Lilac', (sx*.82, sy*.55, 0), n=16))
    M.append(box('floor', (2.1, 1.66, .14), 'Mint', (0, 0, FZ+.02), bv=.05))
    house = fillet([(-.95, 0), (.95, 0), (.95, .95), (0, 1.62), (-.95, .95), (-.95, 0)], [0, .06, .12, .15, .12, 0], 3)[:-1]
    M.append(cuts(prism('walls', house, 1.50, 'Cream', (0, 0, FZ+.08), bv=.05, seg=2), x=[-.6, -.3, 0, .3, .6], z=[FZ+.4, FZ+.8, FZ+1.2], y=[-.3, .3]))
    roof = fillet([(-1.18, .70), (-1.20, .86), (0, 1.80), (1.20, .86), (1.18, .70), (0, 1.62), (-1.18, .70)], [0, .05, .14, .05, .03, .05, 0], 3)[:-1]
    M.append(cuts(prism('roof', roof, 1.82, 'Bubblegum', (0, 0, FZ+.08), bv=.05, seg=2), y=[-.6, -.2, .2, .6], x=[-.6, .6]))
    M.append(cyl('ridge', .08, 1.86, 'Chrome', (0, 0, FZ+.08+1.80), (90, 0, 0), bv=.02, n=12))
    # round door with a glowing charging ring, gable porthole, nameplate
    DZ = FZ+.56; FY = -.75
    M.append(cyl('hole', .40, .04, 'Ink', (0, FY-.005, DZ), (90, 0, 0), bv=0, n=32))
    M.append(torus('dring', .44, .06, 'Lilac', (0, FY-.03, DZ), (90, 0, 0), n=32, k=8))
    M.append(torus('glow', .37, .025, 'Glow_Mint', (0, FY-.02, DZ), (90, 0, 0), n=32, k=6))
    M += porthole(.15, (0, FY-.01, FZ+1.26), (0, -1, 0), glass='Glow_Butter')
    for sx in (-1, 1): M += bulb(.045, (sx*.62, FY-.01, FZ+.92), (0, -1, 0), 'Glow_Mint', 'Chrome', 8)
    # ramp down to the ground
    M.append(strap('ramp', [(0, FY-.02, FZ+.10), (0, FY-1.05, Z0+.06)], .78, .07, 'Mint', up=(0, 0, 1)))
    for k in range(5):
        t = (k+.5)/5; y = FY-.02-1.03*t; z = FZ+.10-(FZ+.10-Z0-.06)*t
        M.append(box('grip', (.62, .07, .03), 'Butter', (0, y, z+.04), (math.degrees(math.atan2(FZ-.04-Z0, 1.03)), 0, 0), bv=.012))
    for sx in (-1, 1): M.append(tube('rail', [(sx*.40, FY-.02, FZ+.13), (sx*.40, FY-1.05, Z0+.09)], .035, 'Chrome', 8))
    # hutch side windows with bars
    for sx in (-1, 1):
        W = [prism('win', rr(.80, .50, .08, .08), .04, 'Plum', bv=.01, seg=1), frame_rr(rr(.84, .54, .10, .10), -.02, .06, .04, 'Chrome')]
        for k in range(4): W.append(cyl('bar', .015, .46, 'Chrome', (-.27+.18*k, -.03, 0), bv=0, n=6))
        W.append(cyl('bar', .015, .76, 'Chrome', (0, -.03, 0), (0, 90, 0), bv=0, n=6))
        place(W, rot=(0, 0, -sx*90)); place(W, (sx*.96, 0, FZ+.62)); M += W
    # carrot antenna on the ridge
    AZ = FZ+.08+1.85
    CK = 1.35; CB = AZ+.10
    M.append(lath('mast', fillet([(0, AZ-.12), (.10, AZ-.12), (.10, AZ-.02), (.045, AZ+.04), (.045, CB+.05), (0, CB+.05)], [0, .02, .03, .02, 0, 0], 2), 'Chrome', (0, .35, 0), n=12))
    car = lath('carrot', fillet([(0, .0), (.06, .14), (.12, .36), (.15, .52), (.14, .58), (0, .60)], [0, .03, .06, .05, .03, 0], 3), 'Peach', n=20, ang=60, scale=(CK, CK, CK))
    for z in (.16, .28, .40): M.append(torus('cg', (.045+.20*z)*CK, .014, 'Coral', (0, .35, CB+z*CK), n=16, k=4))
    xform(car, (0, .35, CB)); M.append(car)
    for a in (0, 120, 240):
        d = Vector((math.cos(rad(a))*.38, math.sin(rad(a))*.38, 1)).normalized()
        b = Vector((0, .35, CB+.58*CK)); M.append(tube('top', [b, b+d*.15, b+d*.34+Vector((0, 0, -.03))], .06, 'Leaf', 8, radii=[.04, .07, .025]))
    fin('Hutch', {'Hutch': M}, ao=.6, view=None, fp=(1.3,))

# ================================================================ 11. Garage
if want('Garage'):
    reset(); M = []; DR = []; Z0 = .2; R = 2.4; HD = .6; HC = 2.35; FY = -1.2; OW, OH = 2.7, 2.35; ZT = Z0+OH
    M.append(pad(2.58, Z0, 'Sky', 'Cream', n=56, lip=.12))
    hab = habitat(R, HD, HC, Z0, n=56, body='Cream', band='Mint', cap='Sky', capz=.92, bandz=.35, k=12)
    cutf = box('cf', (8, 4, 8), 'Lilac', (0, FY-2, 2), bv=0)
    FL = Z0+.012     # bay floor sits 12 mm above the pad deck so the two never share a plane
    bay = prism('bay', rr(OW, OH-(FL-Z0), .02, .9, 10, 0, FL+(OH-(FL-Z0))/2), 3.4, 'Plum', (0, FY+1.69, 0), bv=0)
    for c in (cutf, bay):
        md = hab.modifiers.new('bo', 'BOOLEAN'); md.object = c; md.operation = 'DIFFERENCE'; md.solver = 'EXACT'; md.material_mode = 'TRANSFER'
        apply_mods(hab); bpy.data.objects.remove(c)
    def gpick(c, n):
        if abs(c.y-FY) < .01 and n.y < -.9: return 'Lilac'
        if c.z < FL+.01 and n.z > .9 and abs(c.x) < OW/2+.01: return 'Slate'
        if abs(c.x) < OW/2+.01 and c.y > FY-.01 and c.y < FY+3.4 and c.z < ZT+.01 and math.hypot(c.x, c.y) < R-.05: return 'Plum'
        return 'Mint' if c.z < Z0+.35 else ('Sky' if c.z > Z0+HD+HC*.92 else 'Cream')
    paint(hab, gpick); smooth(hab, 35); M.append(hab)
    opening = rr(OW, OH, .02, .9, 10, 0, Z0+OH/2)
    hood = rr(OW+.36, OH+.18+.06, .02, 1.08, 10, 0, Z0-.06+(OH+.24)/2)
    hole = rr(OW, OH+.04, .02, .9, 10, 0, Z0-.04+(OH+.04)/2)
    hd = prism('hood', hood, .22, 'Butter', (0, FY-.10, 0), bv=.05, seg=2, holes=[hole]); M.append(hd)
    # chrome moulding up the sides and over the top only: an open sweep whose ends sink into the deck
    # (a closed loop folded over itself at the 2 cm bottom corners)
    k = len(opening)//4; fpath = [(OW/2, Z0-.03)]+opening[-1:]+opening[:2*k]+opening[2*k:2*k+1]+[(-OW/2, Z0-.03)]
    M.append(sweep('fr', [(x, FY-.21, z) for x, z in fpath], [(-.035, 0), (-.035, .035), (-.021, .05), (.021, .05), (.035, .035), (.035, 0)], 'Chrome', False, up=(0, -1, 0)))
    # hazard sill
    for i in range(9):
        M.append(box('hz', (OW/9-.01, .30, .03), ('Hazard', 'Ink')[i % 2], (-OW/2+OW/9*(i+.5), FY+.05, FL+.003), (0, 0, 0), bv=0))
    # roll-up door: slats filling the opening, pivot at the top
    def half(z):
        zc = Z0+OH-.9
        return OW/2 if z <= zc else OW/2-.9+math.sqrt(max(0, .81-(z-zc)**2))
    n = 11; hgt = (OH-.04)/n
    for k in range(n):
        z0 = Z0+.02+k*hgt; w = 2*half(z0+hgt)-.10
        if w < .3: continue
        DR.append(box('slat', (w, .07, hgt-.025), 'Sky' if k % 2 else 'White', (0, FY+.10, z0+hgt/2), bv=.025, seg=2))
    DR.append(box('handle', (.5, .06, .05), 'Chrome', (0, FY+.05, Z0+.30), bv=.02))
    # quonset hoops, portholes, roof lights and beacon
    def dz(x, y):
        r = math.hypot(x, y); return Z0+HD+HC*math.sqrt(max(0, 1-(r/R)**2)) if r < R else Z0+HD-(r-R)*3
    for y in (-.15, .75, 1.55):
        X = math.sqrt(R*R-y*y); pts = [(x, y, dz(x*.995, y)+.03) for x in [-X+2*X*i/24 for i in range(25)]]
        pts = [(x, y, z if abs(x) < X-.01 else Z0+HD) for x, y, z in pts]
        M.append(tube('hoop', [(pts[0][0], y, Z0+.15)]+pts+[(pts[-1][0], y, Z0+.15)], .07, 'Sky', 10, smooth_pts=0))
    for a in (0, 180, 50, 130):
        p, nrm = dome_at(R, HD, HC, Z0, 22, a); M += porthole(.24, p, nrm, glass='Glow_Butter')
    for y in (-.55, .35):
        p = Vector((0, y, dz(0, y))); M += bulb(.09, p, (0, -.25, 1), 'Glow_Butter', 'Chrome', 10)
    p = Vector((0, 1.15, dz(0, 1.15))); M += bulb(.13, p, (0, .3, 1), 'Glow_Pink', 'Chrome', 12)
    fin('Garage', {'Garage': M, 'Door': DR}, pivots={'Door': (0, FY+.10, ZT)}, moving=('Door',), ao=1.0, view=None, fp=(1.6,))

# ================================================================ 12. Teleporter
if want('Teleporter'):
    reset(); M = []; RG = []; Z0 = .35; RZ = 2.35
    def tp(c, n):
        r = math.hypot(c.x, c.y)
        if c.z < Z0-.02: return 'LilacDark' if c.z < Z0-.20 else 'Lilac'
        for a, b, m in ((0, .32, 'Glow_Sky'), (.62, .72, 'Glow_Lilac'), (1.05, 1.15, 'Glow_Sky'), (1.48, 1.56, 'Glow_Lilac')):
            if a <= r < b: return m
        return 'Chrome' if r > 1.72 else 'Cream'
    rs = [0, .32, .62, .72, 1.05, 1.15, 1.48, 1.56, 1.72]
    prof = fillet([(0, -.4), (1.90, -.4), (1.98, -.30), (1.98, Z0-.10), (1.86, Z0)]+[(r, Z0) for r in rs[::-1]], [0, 0, .04, .06, .02]+[0]*9, 3)
    M.append(lath('plat', prof, tp, n=56))
    M.append(torus('rim', 1.80, .05, 'Chrome', (0, 0, Z0), n=56, k=6))
    M.append(lath('step', fillet([(0, -.3), (.80, -.3), (.80, .14), (.74, .19), (0, .19)], [0, 0, .04, .03, 0], 3), bands('LilacDark', 0, 'Lilac'), (0, -1.70, 0), n=40, scale=(1.0, .62, 1)))
    M.append(lath('tread', [(0, .19), (.55, .19), (.55, .205), (0, .205)], 'Glow_Sky', (0, -1.96, 0), n=24, scale=(1.0, .40, 1)))
    for a in (90, 210, 330):
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0))
        pts = [d*1.70+Vector((0, 0, Z0)), d*1.80+Vector((0, 0, Z0+.7)), d*1.72+Vector((0, 0, Z0+1.4)), d*1.52+Vector((0, 0, RZ-.38))]
        M.append(tube('pyl', pts, .13, 'Lilac', 14, radii=[.17, .13, .11, .09], smooth_pts=5))
        M.append(lath('pb', fillet([(0, Z0-.02), (.26, Z0-.02), (.26, Z0+.10), (0, Z0+.14)], [0, .03, .05, 0], 2), 'Chrome', d*1.70, n=20))
        tip = pts[-1]; M += bulb(.085, tip, (0, 0, 1), 'Glow_Sky', 'Chrome', 12)
        for q in (pts[1], pts[2]): M.append(aim(torus('pr', .145, .035, 'Chrome', n=20, k=6), q, (0, 0, 1)))
    RG.append(torus('ring', 1.30, .13, 'Lilac', (0, 0, RZ), n=64, k=12, scale=(1, 1, .8)))
    RG.append(torus('rc', 1.30, .06, 'Chrome', (0, 0, RZ+.10), n=64, k=8))
    RG.append(torus('rg', 1.15, .045, 'Glow_Sky', (0, 0, RZ), n=64, k=8))
    for i in range(8):
        a = rad(45*i); RG += bulb(.055, (1.30*math.cos(a), 1.30*math.sin(a), RZ+.13), (0, 0, 1), ('Glow_Lilac', 'Glow_Sky')[i % 2], 'Chrome', 10)
    fin('Teleporter', {'Teleporter': M, 'Ring': RG}, pivots={'Ring': (0, 0, RZ)}, moving=('Ring',), ao=.6, view=None, fp=(1.3,))

# ================================================================ 13. Station
if want('Station'):
    reset(); M = []; BC = []; Z0 = .2; R = 2.6; HD = 1.6; HC = 2.3; TOP = Z0+HD+HC
    M.append(pad(4.45, Z0, rim='Sky', deck='Cream', n=56, lip=.14))
    M.append(habitat(R, HD, HC, Z0, n=56, cap='Sky', capz=.80, k=10))
    M.append(torus('trim', R+.03, .07, 'Chrome', (0, 0, Z0+HD), n=56, k=6))
    for a in [x*30 for x in range(12)]:
        if abs(((a+90+180) % 360)-180) < 32 or abs(a) < 1: continue
        p = Vector((R*math.cos(rad(a)), R*math.sin(rad(a)), Z0+.95)); M += porthole(.34, p, p.xy.to_3d().normalized(), glass='Glow_Butter')
    for a in (-45, -135, 45, 135, 90):
        p, nrm = dome_at(R, HD, HC, Z0, 32, a); M += porthole(.26, p, nrm, glass='Visor')
    # side pod with a link tunnel (+X)
    PR, PX = .85, 3.52
    pod = habitat(PR, .8, 1.0, Z0, n=32, cap='Butter', capz=.40, bandz=.3, k=8); xform(pod, (PX, 0, 0)); M.append(pod)
    M.append(torus('pt', PR+.02, .045, 'Chrome', (PX, 0, Z0+.8), n=32, k=6))
    M.append(cyl('tun', .45, .6, 'Cream', (R+.15, 0, Z0+.70), (0, 90, 0), bv=.02, n=20))
    for x in sorted({round(R+.05, 3), round(PX-PR-.02, 3)}): M.append(torus('tc', .48, .05, 'Chrome', (x, 0, Z0+.70), (0, 90, 0), n=20, k=6))     # R+.05 == PX-PR-.02 here: one ring, not two coincident ones
    M += porthole(.22, (PX, -PR, Z0+.48), (0, -1, 0), glass='Glow_Butter')
    M += bulb(.08, (PX, 0, Z0+1.78), (0, 0, 1), 'Glow_Mint', 'Chrome', 10)
    # vestibule and door
    VW, VH, VF = 2.3, 2.6, -3.75
    M.append(prism('vest', arch(VW, VH, Z0-.05, 14), 1.7, 'Sky', (0, VF+.85, 0), bv=.08, seg=3))
    M.append(frame_rr(arch(VW+.06, VH+.03, Z0-.04, 14)[1:]+[(-VW/2-.03, Z0-.04)], VF, .15, .10, 'Chrome'))
    DW, DH = 1.5, 2.25
    M.append(prism('door', arch(DW, DH, Z0, 14), .08, 'Lilac', (0, VF-.02, 0), bv=.02, seg=2))
    M.append(frame_rr(arch(DW+.04, DH+.02, Z0, 14)[1:]+[(-DW/2-.02, Z0)], VF-.06, .13, .07, 'Chrome'))
    M.append(box('split', (.05, .03, DH-.05), 'Chrome', (0, VF-.07, Z0+DH/2), bv=.012))
    for sx in (-1, 1): M += porthole(.17, (sx*.37, VF-.06, Z0+1.45), (0, -1, 0), glass='Visor')
    M += bulb(.10, (0, VF-.02, Z0+DH+.17), (0, -1, 0), 'Glow_Mint', 'Chrome', 10)
    # blank sign board for the station name
    SB = [prism('board', rr(3.0, .80, .26, .26), .18, 'Cream', bv=.04, seg=2), frame_rr(rr(3.08, .88, .30, .30), -.09, .11, .07, 'Butter')]
    SB += marquee(rr(3.30, 1.08, .40, .40), 18, .045, ('Glow_Butter', 'Glow_Pink'), 'Chrome', (0, -1, 0), closed=True)
    for sx in (-1, 1): SB += [cyl('leg', .06, .5, 'Chrome', (sx*.8, .02, -.62), bv=.01, n=10), box('foot', (.28, .4, .07), 'Sky', (sx*.8, .02, -.86), bv=.03)]
    SC = Vector((0, VF+.72, Z0+VH+.88)); place(SB, rot=(-8, 0, 0)); place(SB, SC); M += SB
    sign_face = SC+Euler((rad(-8), 0, 0)).to_matrix() @ Vector((0, -.095, 0))
    # beacon on top in a chrome cage
    M.append(lath('bbase', fillet([(0, TOP-.08), (.34, TOP-.08), (.34, TOP+.08), (.20, TOP+.14), (0, TOP+.14)], [0, .03, .05, .03, 0], 3), 'Lilac', n=24))
    BZ = TOP+.40
    BC.append(lath('Beacon', [(0, TOP+.12), (.16, TOP+.12), (.20, TOP+.30), (.18, TOP+.48), (.10, TOP+.60), (0, TOP+.63)], 'Glow_Sky', n=24, ang=60))
    for a in (0, 90, 180, 270):
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0))
        M.append(tube('cage', [d*.26+Vector((0, 0, TOP+.12)), d*.30+Vector((0, 0, TOP+.40)), d*.18+Vector((0, 0, TOP+.66)), Vector((0, 0, TOP+.72))], .022, 'Chrome', 6, smooth_pts=3))
    M.append(sphere('bt', .06, 'Chrome', (0, 0, TOP+.73), u=12, v=8))
    for i in range(16):
        a = 360*i/16+11.25
        if abs(((a+90+180) % 360)-180) < 10: continue
        M += bulb(.08, (4.08*math.cos(rad(a)), 4.08*math.sin(rad(a)), Z0), (0, 0, 1), ('Glow_Mint', 'Glow_Pink')[i % 2], 'Chrome', 8)
    fin('Station', {'Station': M, 'Beacon': BC}, pivots={'Beacon': (0, 0, BZ)}, ao=1.0, view=(15, 2.2), fp=(2.2, 12.5), on_plinth=False,
        empties=[lambda objs: empty('Sign', sign_face, rot=Euler((rad(-8), 0, 0)).to_matrix())])

# ================================================================ contact sheet
if ONLY and 'sheet' in ONLY or ONLY is None:
    import shutil; fs = []
    for n in NAMES:
        f = f'{PREV}/{n}.png'
        if os.path.exists(f): c = f'{PREV}/_s_{n}.png'; shutil.copy(f, c); fs.append(c)
    if fs: reset(); tile(fs, f'{PREV}/sheet.png', 5)
    fs = []
    for n in NAMES:
        f = f'{PREV}/{n}_fp.png'
        if os.path.exists(f): c = f'{PREV}/_s_{n}_fp.png'; shutil.copy(f, c); fs.append(c)
    if fs: tile(fs, f'{PREV}/sheet_fp.png', 4)
