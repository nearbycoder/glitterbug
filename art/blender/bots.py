"""Glitterbug robots seen in hundreds: Bunbot (bunny robot vacuum) and Glitterbug (ladybug robot cleaner).
Each is under 1.5k triangles. Run: blender -b --factory-startup -P art/blender/bots.py  (ONLY=Bunbot,Glitterbug, DRAFT=1)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
PREV = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'previews', 'world')); os.makedirs(PREV, exist_ok=True)
os.environ.setdefault('GB_PREVIEW', PREV)
from kit import *
import shutil

# ---------- group helpers (world group: bots.py / vehicles.py / world.py) ----------
def empty(name, loc):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e); e.location = loc; e.empty_display_size = .15; return e
def onsurf(o, p):
    """Closest point and normal on an untransformed mesh object."""
    ok, q, n, _ = o.closest_point_on_mesh(Vector(p)); return q, n.normalized()
def white(o):
    me = o.data
    while me.color_attributes: me.color_attributes.remove(me.color_attributes[0])
    a = me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
    for d in a.data: d.color_srgb = (1, 0, .5, 1)
    return o
def ico(name, r, m, loc=(0, 0, 0), sub=1, scale=(1, 1, 1), jitter=0, seed=1):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    if jitter:
        rnd = random.Random(seed)
        for v in bm.verts: v.co *= 1+rnd.uniform(-jitter, jitter)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = link(me, name, m); xform(o, loc, (0, 0, 0), scale); return smooth(o, 180)
def cut(o, co, no):
    """Remove everything on the side the normal points to."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], plane_co=co, plane_no=no, clear_outer=True)
    bm.to_mesh(o.data); bm.free(); o.data.update(); return o
def remove(objs):
    for o in list(objs): bpy.data.objects.remove(o, do_unlink=True)
SHEET = []
def ground(r=6, m='Turf'):
    return white(cyl('ground', r, .4, m, (0, 0, -.2), n=64, bv=0))
def shots(name, objs, views, size=(760, 600), floor=True, fr=6, lens=50, sheet=True):
    """Render views of one model (others already removed). First view goes on the contact sheet."""
    g = ground(fr) if floor else None; fs = []
    for i, v in enumerate(views):
        f = f'{PREV}/{name}{"" if i == 0 else "_"+str(i)}.png'; shoot(f, v[0], v[1], v[2] if len(v) > 2 else lens, size); fs.append(f)
    if g: remove([g])
    if sheet: SHEET.append(fs[0])
    return fs
def far(name, objs, dist=30, h=1.7, look_z=.3, ang=25, size=(1280, 720), crop=.16, fr=150):
    """Readability check: player eye height, `dist` metres away, 60 degree vertical FOV; saves the full frame and a centre crop."""
    g = ground(fr); a = rad(ang); cam = (dist*math.sin(a), -dist*math.cos(a), h)
    sc = bpy.context.scene; f = f'{PREV}/{name}_30m.png'; shoot(f, cam, (0, 0, look_z), size=size, fov=60)
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x = .5-crop/2, .5+crop/2; sc.render.border_min_y, sc.render.border_max_y = .5-crop/2*1.3, .5+crop/2*1.3
    cf = f'{PREV}/{name}_30m_crop.png'; shoot(cf, cam, (0, 0, look_z), size=size, fov=60); sc.render.use_border = False; remove([g])
    im = bpy.data.images.load(cf); w, h = im.size; a = np.empty(w*h*4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    a = np.repeat(np.repeat(a.reshape(h, w, 4), 4, 0), 4, 1); im = bpy.data.images.new('up', w*4, h*4); im.pixels.foreach_set(a.ravel()); im.filepath_raw = cf; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
def contact(out, cols=3):
    if not SHEET: return
    tmp = []
    for i, f in enumerate(SHEET): t = f'{PREV}/_sheet{i}.png'; shutil.copy(f, t); tmp.append(t)
    tile(tmp, out, cols)
def eye(r, loc, d, m='Eye_Pupil', hl=True, scale=(1, 1.12, 1), rim=None, n=14):
    """Big glossy cartoon eye facing d: dark dome with two white catch-lights (upper left)."""
    P = [lathe('ey', [(r, -r*.25), (r*.95, r*.16), (r*.6, r*.36), (0, r*.42)], m, n=n, angle=80)]
    if rim: P.append(lathe('er', [(r*1.2, -r*.5), (r*1.25, r*.04), (r*.96, r*.12)], rim, n=n, angle=60))
    if hl:
        P.append(lathe('h1', [(r*.30, 0), (r*.22, r*.08), (0, r*.11)], 'Eye_White', n=6, angle=80, loc=(-r*.33, r*.36, r*.33)))
        P.append(lathe('h2', [(r*.14, 0), (0, r*.06)], 'Eye_White', n=5, angle=80, loc=(r*.30, -r*.30, r*.34)))
    for o in P: xform(o, scale=scale)
    return aims(P, loc, d)
def cap(r, m, loc, d, h=.012, n=12, sink=.01, scale=(1, 1, 1)):
    """Low dome decal (spot, blush) that sits on a curved surface."""
    o = lathe('cp', [(r, -sink), (r*.86, h*.7), (0, h)], m, n=n, angle=80); xform(o, scale=scale); return aim(o, loc, d)

reset()

# ================= Bunbot =================
def bands(o, pick):
    """Second/third materials by face height: pick(z) -> material name or None (keep base)."""
    names = [s.material.name for s in o.material_slots]
    for p in o.data.polygons:
        m = pick(p.center.z)
        if m:
            if m not in names: o.data.materials.append(mat(m)); names.append(m)
            p.material_index = names.index(m)
    return o

def bunbot():
    N = 24; P = {'Body': [], 'EarL': [], 'EarR': []}
    # one lathe: cream bumper puck, chrome trim band, bubblegum dome
    prof = [(0, .012), (.232, .012), (.286, .032), (.301, .074), (.301, .104), (.284, .141), (.277, .19), (.252, .247), (.203, .295), (.122, .334), (0, .35)]
    body = lathe('body', prof, 'Cream', n=N, angle=50)
    bands(body, lambda z: 'Chrome' if .074 < z < .104 else 'Bubblegum' if z > .141 else None)
    P['Body'].append(body)
    # cream face plate hugging the dome: thick in the middle, flush at the rim
    fc, fn = onsurf(body, (0, -.30, .222))
    face = lathe('face', [(.142, -.02), (.142, 0), (.118, .005), (.06, .009), (0, .01)], 'Cream', n=20, angle=60); xform(face, scale=(1.12, .92, 1))
    hgt = [v.co.z for v in face.data.vertices]; aim(face, fc, fn)
    for v, h in zip(face.data.vertices, hgt):
        q, n = onsurf(body, v.co); v.co = q+n*(.0025+h*1.1 if h >= 0 else -.012)
    face.data.update(); smooth(face, 60)
    P['Body'].append(face)
    for s in (-1, 1):
        q, n = onsurf(face, (s*.068, -.40, .236)); P['Body'] += eye(.045, q-n*.006, n, scale=(1, 1.2, 1), n=12)
        q, n = onsurf(face, (s*.112, -.40, .176)); P['Body'].append(cap(.025, 'Blush', q, n, h=.005, n=8, scale=(1.3, .8, 1)))
    q, n = onsurf(face, (0, -.40, .195)); nose = lathe('nose', [(.017, -.01), (.015, .008), (0, .015)], 'Glow_Pink', n=8, angle=80); xform(nose, scale=(1.25, .8, 1)); P['Body'].append(aim(nose, q, n))
    sp = []
    for x in (-.024, -.012, 0, .012, .024):
        q, n = onsurf(face, (x, -.4, .172-(.026**2-x*x)**.5*.45)); sp.append(q+n*.001)
    P['Body'].append(tube('smile', sp, .0042, 'Ink', n=4))
    # status lamp, side brushes, fluffy tail
    P['Body'].append(lathe('lamp', [(.028, -.01), (.026, .009), (0, .018)], 'Glow_Mint', n=8, angle=80, loc=(0, .19, .312), rot=(-32, 0, 0)))
    P['Body'].append(ico('tail', .066, 'White', (0, .305, .2), 2, jitter=.06, seed=4))
    # ears: pivot at the base so they flop
    piv = {}
    for s, nm in ((1, 'EarL'), (-1, 'EarR')):
        base = Vector((s*.105, .04, .322)); piv[nm] = tuple(base)
        outer = lathe('eo', [(0, 0), (.036, .01), (.056, .06), (.067, .14), (.063, .22), (.046, .282), (.02, .312), (0, .316)], 'Bubblegum', n=10, angle=70); xform(outer, scale=(1, .5, 1))
        inner = lathe('ei', [(0, .05), (.030, .075), (.040, .15), (.032, .235), (0, .272)], 'Cream', n=8, angle=70); xform(inner, (0, -.021, 0), scale=(1, .45, 1))
        coll = lathe('ec', [(.036, -.02), (.042, .006), (.034, .024), (0, .026)], 'Chrome', n=10, angle=50)
        ear = [outer, inner, coll]
        for o in ear: xform(o, rot=(-10, s*15, 0)); xform(o, base)
        P[nm] += ear
    return pack(P, pivots=piv, wn=False)

def shell_grid(name, s, C, R, th0, phmax, nu, nv):
    """Quarter ellipsoid (polar axis Y): front edge at th0, from the top seam (x=0) down the side to phmax."""
    def pt(t, f): return Vector((C[0]+s*R[0]*math.sin(t)*math.sin(f), C[1]-R[1]*math.cos(t), C[2]+R[2]*math.sin(t)*math.cos(f)))
    V_ = []; F_ = []
    for j in range(nv+1):
        t = th0+(math.pi-th0)*(j/nv)**.9
        for i in range(nu+1): V_.append(tuple(pt(t, phmax*i/nu)))
    w = nu+1
    for j in range(nv):
        for i in range(nu): F_.append((j*w+i, j*w+i+1, (j+1)*w+i+1, (j+1)*w+i))
    bm = bmesh.new(); vs = [bm.verts.new(v) for v in V_]
    for f in F_:
        try: bm.faces.new([vs[k] for k in f])
        except ValueError: pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    for f in bm.faces:
        if f.calc_area() < 1e-9: pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum((f.calc_center_median()-Vector(C)).dot(f.normal) for f in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = link(me, name, 'Lilac')
    so = o.modifiers.new('so', 'SOLIDIFY'); so.thickness = .02; so.offset = -1; apply_mods(o); return smooth(o, 55), pt

def glitterbug():
    P = {'Body': [], 'ShellL': [], 'ShellR': []}
    C, R = (0, .07, .19), (.36, .42, .31)
    belly = lathe('belly', [(0, .075), (.22, .08), (.285, .13), (.29, .175), (.24, .215), (0, .225)], 'Plum', n=8, angle=60); xform(belly, (0, C[1], 0), scale=(1, 1.3, 1))
    head = ico('head', .172, 'Plum', (0, -.30, .25), 2, scale=(1, .92, .94))
    P['Body'] += [belly, head]
    for s in (-1, 1):
        q, n = onsurf(head, (s*.095, -.6, .29)); P['Body'] += eye(.056, q-n*.004, (n+Vector((0, -.25, 0))).normalized(), rim='White', n=10, scale=(1, 1.12, 1))
    # vacuum snout
    P['Body'].append(tube('neck', [(0, -.405, .19), (0, -.462, .145), (0, -.488, .10)], .04, 'Chrome', n=8))
    noz = lathe('noz', [(0, -.034), (.056, -.048), (.08, -.054), (.084, -.04), (.05, -.005), (.038, .02)], 'Mint', n=8, angle=55); xform(noz, scale=(1.3, 1, 1)); xform(noz, rot=(18, 0, 0)); xform(noz, (0, -.50, .12))
    P['Body'].append(noz)
    # antennae with glowing tips
    for s in (-1, 1):
        P['Body'].append(tube('ant', [(s*.05, -.33, .40), (s*.085, -.38, .50), (s*.13, -.43, .545), (s*.165, -.47, .55)], .010, 'Chrome', n=4))
        P['Body'].append(lathe('tip', [(0, -.034), (.024, -.024), (.034, 0), (.024, .024), (0, .034)], 'Glow_Pink', n=8, angle=80, loc=(s*.175, -.48, .555)))
    # six stubby chrome legs
    for s in (-1, 1):
        for y, fy in ((-.17, -.27), (.04, .05), (.25, .34)):
            P['Body'].append(tube('leg', [(s*.2, y, .14), (s*.30, (y+fy)/2, .16), (s*.335, fy, .03)], .026, 'Chrome', n=4, radii=[.032, .028, .024]))
            P['Body'].append(lathe('ft', [(0, 0), (.034, .012), (0, .042)], 'Plum', n=6, angle=70, loc=(s*.337, fy, 0), scale=(1, 1.3, 1)))
    # shell halves: hinge at the front of the top seam
    piv = {}
    for s, nm in ((1, 'ShellL'), (-1, 'ShellR')):
        sh, pt = shell_grid(nm, s, C, R, rad(46), rad(100), 6, 9)
        xform(sh, (s*.006, 0, 0))
        spots = []
        for (t, f, r) in ((72, 52, .07), (120, 60, .066), (128, 16, .056)):
            p = pt(rad(t), rad(f)); q, n = onsurf(sh, p+(p-Vector(C)).normalized()*.05); spots.append(cap(r, 'Butter', q, n, h=.007, n=9, sink=.004))
        f0 = pt(rad(46), 0); piv[nm] = (s*.006, f0.y+.015, f0.z-.03)
        P[nm] += [sh]+spots
    objs = pack(P, pivots=piv, wn=False)
    for o in objs: o.data.transform(Matrix.Scale(.85, 4)); o.location = o.location*.85     # 0.9 m nose to tail
    return objs

if want('Bunbot'):
    objs = bunbot(); bake_ao(objs, .12, ground=0); ship('Bunbot', objs, 'Bots'); print('TRIS Bunbot', tris(objs))
    shots('Bunbot', objs, [((.75, -1.15, .62), (0, 0, .2), 50), ((-.15, -1.1, .3), (0, 0, .2), 60), ((.9, .75, .7), (0, 0, .2), 50)], fr=4)
    far('Bunbot', objs, look_z=.25); remove(objs)
if want('Glitterbug'):
    objs = glitterbug(); bake_ao(objs, .14, ground=0); ship('Glitterbug', objs, 'Bots'); print('TRIS Glitterbug', tris(objs))
    shots('Glitterbug', objs, [((1.0, -1.45, .85), (0, 0, .25), 50), ((-.2, -1.35, .4), (0, 0, .25), 60), ((1.2, .9, .9), (0, 0, .25), 50)], fr=4)
    for o in objs:
        if o.name.startswith('Shell'): s = 1 if o.name.endswith('L') else -1; o.rotation_euler = (rad(28), rad(s*-38), 0)
    shoot(f'{PREV}/Glitterbug_open.png', (1.2, -1.2, 1.1), (0, 0, .3), 50, (760, 600))
    for o in objs: o.rotation_euler = (0, 0, 0)
    far('Glitterbug', objs, look_z=.3); remove(objs)
if not ONLY: contact(f'{PREV}/bots.png', 2)
