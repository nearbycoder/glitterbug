"""Garage vehicles: Puff Scooter (Scooter), Hoovercraft (Hoover) and Big Bertha (Bertha). Chunky pastel toy cars for a low-gravity planet.
Wheels spin about local X with pivots at their centres; Seat empties mark the driver eye point.
Run: blender -b --factory-startup -P art/blender/vehicles.py  (ONLY=Scooter,Hoover,Bertha, DRAFT=1)"""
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

def bands(o, pick, key=lambda p: p.center.z):
    """Extra materials by face position: pick(value) -> material name or None (keep base)."""
    names = [s.material.name for s in o.material_slots]
    for p in o.data.polygons:
        m = pick(key(p))
        if m:
            if m not in names: o.data.materials.append(mat(m)); names.append(m)
            p.material_index = names.index(m)
    return o

# ---------- vehicle parts ----------
def wheel(r, w, hub='Chrome', capm='Butter', tread=12, rim=.56, n=28, sides=(-1, 1)):
    """Balloon tyre with a chrome hub, a coloured cap and chunky tread blocks; built about Z then turned to spin about X. Centre at origin."""
    h = w/2
    prof = [(0, -h*.6), (r*rim, -h*.76), (r*rim*1.05, -h*.95), (r*.81, -h), (r*.955, -h*.82), (r, -h*.42), (r, h*.42), (r*.955, h*.82), (r*.81, h), (r*rim*1.05, h*.95), (r*rim, h*.76), (0, h*.6)]
    t = lathe('tyre', prof, 'Rubber', n=n, angle=40)
    bands(t, lambda d: hub if d < r*rim*1.02 else None, key=lambda p: Vector((p.center.x, p.center.y)).length)
    P = [t]
    for s in sides:
        c = lathe('cap', [(r*.27, 0), (r*.25, r*.07), (r*.14, r*.11), (0, r*.12)], capm, n=14, angle=60)
        if s < 0: xform(c, rot=(180, 0, 0))
        xform(c, (0, 0, s*h*.62)); P.append(c)
        for i in range(5):
            a = TAU*i/5; P.append(cyl('lug', r*.045, r*.05, 'Chrome', (r*.39*math.cos(a), r*.39*math.sin(a), s*h*.66), n=5, bv=0))
    for i in range(tread):
        a = TAU*(i+.5)/tread; b = box('tr', (r*.13, w*.78, r*.07), 'Rubber', bv=0); xform(b, rot=(90, 0, 0)); xform(b, rot=(0, 0, 0))
        xform(b, (r*.995, 0, 0)); xform(b, rot=(0, 0, math.degrees(a)+90)); P.append(b)
    for o in P: xform(o, rot=(0, 90, 0))
    return P
def roller(r, L, m1='Bristle', m2='Bristle_Pink', nu=40, nv=12, flutes=16, pitch=1.6, stripes=3):
    """Brush roller along X: fluted bristle drum with candy helix stripes, chrome end caps and axle. Centre at origin."""
    def f(u, v):
        a = TAU*u; z = (v-.5)*L; rr = r*(1-.09*(.5+.5*math.cos(a*flutes)))
        return (rr*math.cos(a), rr*math.sin(a), z)
    o = grid('roll', f, nu, nv, m1, closed_u=True)
    me = o.data; me.flip_normals() if sum((p.center.to_2d()).dot(p.normal.to_2d()) for p in me.polygons) < 0 else None
    bands(o, lambda k: m2 if int(k) % 2 else None, key=lambda p: (math.atan2(p.center.y, p.center.x)/TAU % 1)*stripes*2)
    P = [o]
    for s in (-1, 1):
        c = lathe('end', [(0, -.01), (r*.96, -.01), (r*1.02, .02), (r*.9, .06), (r*.35, .07), (0, .072)], 'Chrome', n=24, angle=50)
        if s < 0: xform(c, rot=(180, 0, 0))
        xform(c, (0, 0, s*L/2)); P.append(c)
    for q in P: xform(q, rot=(0, 90, 0))
    return P
def halfpipe(name, R, L, m, t0=15, t1=175, nu=16, thick=.04, bv=True):
    """Hood arching over an X-axis roller: t measured from the front (-Y) over the top to the back."""
    def f(u, v):
        t = rad(t0+(t1-t0)*u); return ((v-.5)*L, -R*math.cos(t), R*math.sin(t))
    o = grid(name, f, nu, 2, m, thick=thick, bv=thick*.4 if bv else 0)
    return o
def seat_empty(loc): return empty('Seat', loc)
def vshots(name, objs, sz, look, extra=()):
    d = sz; return shots(name, objs, [((look[0]+d*.95, look[1]-d*1.55, look[2]+d*.75), look, 50), ((look[0]-d*1.25, look[1]+d*1.3, look[2]+d*.8), look, 50), ((look[0]-d*1.75, look[1]-d*.25, look[2]+d*.25), look, 50)]+list(extra), fr=d*5)

reset()

# ================= Puff Scooter =================
def scooter():
    P = {'Body': [], 'Roller': [], 'Wheel_F': [], 'Wheel_BL': [], 'Wheel_BR': []}; piv = {}
    B = P['Body']
    RC = Vector((0, -.70, .17))
    P['Roller'] = roller(.165, 1.36, nu=24, nv=4, flutes=12, stripes=3); place(P['Roller'], RC); piv['Roller'] = tuple(RC)
    hood = halfpipe('hood', .235, 1.40, 'Mint', 62, 178); xform(hood, RC); B.append(hood)
    B.append(halfpipe('hoodlip', .25, 1.42, 'Butter', 56, 72, 3, .03)); xform(B[-1], RC)
    for s in (-1, 1):
        B.append(cyl('plate', .22, .05, 'Mint', RC+Vector((s*.725, 0, .05)), (0, 90, 0), n=24, bv=.015))
        B.append(cyl('pcap', .08, .03, 'Chrome', RC+Vector((s*.755, 0, 0)), (0, 90, 0), n=16, bv=.01))
        B.append(tube('arm', [RC+Vector((s*.32, .08, .2)), (s*.24, -.40, .40), (s*.2, -.28, .44)], .03, 'Chrome', n=8, smooth_pts=3))
    # chassis pod and deck
    B.append(box('pod', (.66, 1.05, .34), 'Mint', (0, .18, .38), bv=.16))
    B.append(box('skirt', (.70, 1.10, .07), 'Butter', (0, .18, .26), bv=.035))
    B.append(box('deck', (.5, .42, .05), 'Cream', (0, -.16, .56), bv=.02))
    for x in (-.16, -.08, 0, .08, .16): B.append(box('rib', (.035, .36, .02), 'Rubber', (x, -.16, .59), bv=.008, seg=1))
    # steering column, handlebar, grips, headlamp
    B.append(tube('col', [(0, -.36, .5), (0, -.33, .75), (0, -.28, 1.0)], .035, 'Chrome', n=10, smooth_pts=2))
    B.append(box('neck', (.18, .16, .22), 'Mint', (0, -.36, .62), bv=.07))
    B.append(tube('bar', [(-.30, -.20, 1.04), (-.22, -.27, 1.0), (0, -.29, 1.0), (.22, -.27, 1.0), (.30, -.20, 1.04)], .022, 'Chrome', n=8, smooth_pts=3))
    for s in (-1, 1):
        B.append(cyl('grip', .034, .13, 'Butter', (s*.33, -.17, 1.055), (0, 90, s*-30), n=12, bv=.015))
    B.append(cyl('lamph', .085, .07, 'Butter', (0, -.35, .92), (90, 0, 0), n=20, bv=.02))
    B.append(lathe('lamp', [(.066, -.01), (.06, .02), (.03, .035), (0, .04)], 'Glow_White', n=16, angle=70, loc=(0, -.385, .92), rot=(90, 0, 0)))
    B.append(dial(.045, (0, -.27, 1.06), d=(0, -.6, 1), n=16, ticks=5))
    # bubble seat on a stalk with a puffy backrest
    B.append(cyl('post', .07, .16, 'Chrome', (0, .2, .6), n=12, bv=.01))
    B.append(sphere('seat', 1, 'Butter', (0, .2, .72), (.25, .23, .1), u=24, v=12))
    B.append(sphere('back', 1, 'Butter', (0, .42, .9), (.22, .08, .16), (-15, 0, 0), u=20, v=10))
    B.append(torus('seatring', .2, .025, 'Chrome', (0, .2, .67), n=24, k=8))
    # hopper bin with a glitter heap
    B.append(box('bin', (.62, .38, .38), 'Butter', (0, .73, .56), bv=.09))
    B.append(frame('binrim', [(x, z) for x, z in rrect(.60, .36, .08, 4)], [(-.03, -.025), (.03, -.025), (.03, .025), (-.03, .025)], 'Mint')); xform(B[-1], rot=(-90, 0, 0)); xform(B[-1], (0, .73, .755))
    B.append(tube('whip', [(-.25, .935, .62), (-.26, .95, 1.2), (-.28, .97, 1.62)], .008, 'Chrome', n=5)); B.append(box('clip', (.06, .04, .1), 'Chrome', (-.25, .93, .62), bv=.012)); B.append(ico('pom', .07, 'Fabric_Pink', (-.28, .97, 1.66), 2, jitter=.08))
    heap = sphere('heap', 1, 'Glitter', (0, .73, .74), (.27, .16, .08), u=16, v=8); B.append(heap)
    B.append(box('bintab', (.2, .03, .08), 'Chrome', (0, .925, .62), bv=.012))
    # little rear lamps
    for s in (-1, 1): B.append(lathe('tl', [(.035, -.01), (.03, .015), (0, .022)], 'Glow_Pink', n=12, angle=70, loc=(s*.23, .925, .48), rot=(-90, 0, 0)))
    # wheels
    for nm, c, r, w in (('Wheel_F', (0, -.33, .17), .17, .14), ('Wheel_BL', (.41, .52, .22), .22, .16), ('Wheel_BR', (-.41, .52, .22), .22, .16)):
        P[nm] = place(wheel(r, w, tread=10, n=24), c); piv[nm] = c
    objs = pack(P, pivots=piv)
    return objs+[seat_empty((0, .2, 1.42))]

if want('Scooter'):
    objs = scooter(); meshes = [o for o in objs if o.type == 'MESH']; bake_ao(meshes, .25, ground=0); ship('Scooter', objs, 'Vehicles'); print('TRIS Scooter', tris(meshes))
    vshots('Scooter', meshes, 2.3, (0, 0, .5)); remove(objs)

# ================= Hoovercraft =================
def hoover():
    P = {'Body': [], 'Fan': [], 'Glow': []}; piv = {}; B = P['Body']
    # hull: sky tub with a cream deck and a butter belt line
    hull = box('hull', (2.1, 2.3, .62), 'Sky', (0, .1, .43), bv=.26, seg=4); cuts(hull, x=[-.7, 0, .7], y=[-.6, .1, .8]); B.append(hull)
    B.append(box('belt', (2.16, 2.36, .1), 'Butter', (0, .1, .46), bv=.05, seg=3))
    B.append(box('deck', (1.7, 1.9, .12), 'Cream', (0, .15, .74), bv=.06))
    # hover skirt: soft dark bumper with a glowing ring underneath
    path = [(x, y, .2) for x, y in rrect(2.18, 2.38, .6, 6, 0, .1)]
    B.append(sweep('skirt', path, [(-.17*math.cos(a), .15*math.sin(a)) for a in [TAU*i/14 for i in range(14)]], 'SkyDark', closed=True, ang=60))
    P['Glow'].append(sweep('glow', [(x, y, .085) for x, y, _ in path], [(-.165*math.cos(a)-.025, .075*math.sin(a)) for a in [TAU*i/12 for i in range(12)]], 'Glow_Sky', closed=True, ang=60))
    # intake: wide scoop 2.4 m across with a chrome lip, dark throat and vanes
    B.append(box('scoop', (2.4, .62, .5), 'Sky', (0, -1.15, .38), bv=.2, seg=4))
    lip = prism('lip', rrect(2.4, .44, .16, 6), .1, 'Chrome', holes=[rrect(2.18, .26, .08, 6)][::-1], bv=.03, seg=2); xform(lip, (0, -1.46, .36)); B.append(lip)
    B.append(box('throat', (2.2, .1, .28), 'Ink', (0, -1.42, .36), bv=.04))
    for x in (-.8, -.4, 0, .4, .8): B.append(box('vane', (.035, .12, .27), 'Chrome', (x, -1.45, .36), bv=.012, seg=1))
    for s_ in (-1, 1):
        B.append(cyl('hl', .085, .06, 'Butter', (s_*.95, -1.4, .66), (90, 0, 0), n=20, bv=.02))
        B.append(lathe('hlg', [(.066, -.01), (.06, .02), (.03, .035), (0, .04)], 'Glow_White', n=16, angle=70, loc=(s_*.95, -1.435, .66), rot=(90, 0, 0)))
    # cockpit: seat under a bubble canopy with a chrome rim
    B.append(sphere('seat', 1, 'Butter', (0, -.05, .86), (.36, .3, .1), u=20, v=10))
    B.append(sphere('back', 1, 'Butter', (0, .22, 1.08), (.34, .1, .24), (-12, 0, 0), u=20, v=10))
    B.append(box('dash', (.8, .25, .2), 'Cream', (0, -.62, .9), (12, 0, 0), bv=.08))
    B.append(dial(.06, (-.18, -.70, 1.0), d=(0, -.5, 1), n=16, ticks=5)); B.append(dial(.06, (.18, -.70, 1.0), d=(0, -.5, 1), n=16, ticks=5, red=False))
    B.append(tube('yoke', [(-.2, -.5, 1.08), (-.18, -.48, 1.16), (0, -.47, 1.17), (.18, -.48, 1.16), (.2, -.5, 1.08)], .022, 'Chrome', n=8, smooth_pts=3))
    B.append(cyl('ycol', .03, .2, 'Chrome', (0, -.55, 1.02), (-30, 0, 0), n=10, bv=0))
    can = sphere('canopy', 1, 'Glass', (0, -.1, .8), (.68, .82, .78), u=28, v=16); cut(can, (0, 0, .8), (0, 0, -1)); B.append(can)
    B.append(torus('canrim', 1, .045, 'Chrome', (0, -.1, .8), n=40, k=8, scale=(.68, .82, 1)))
    B.append(tube('canrib', [(0, -.1-.82*math.cos(rad(a)), .8+.78*math.sin(rad(a))+.012) for a in range(0, 181, 15)], .025, 'Chrome', n=6))
    B.append(lathe('aerial', [(.04, -.02), (.035, .03), (0, .04)], 'Glow_Butter', n=10, angle=70, loc=(0, -.1, 1.6)))
    # rear fan in a ring duct on two pylons, plus butter tail fins
    FC = Vector((0, 1.3, 1.08)); piv['Fan'] = tuple(FC)
    duct = lathe('duct', [(.70, -.17), (.74, -.12), (.75, .12), (.71, .17), (.63, .17), (.60, .1), (.60, -.1), (.63, -.17)][::-1]+[(.70, -.17)], 'Sky', n=40, angle=40)
    duct = lathe('duct', [(.66, -.17), (.70, -.17), (.745, -.12), (.755, .12), (.71, .17), (.64, .17), (.605, .1), (.605, -.1), (.635, -.16)], 'Sky', n=40, angle=40)
    bands(duct, lambda d: 'Chrome' if d < .65 else None, key=lambda p: Vector((p.center.x, p.center.y)).length)
    xform(duct, FC, (90, 0, 0)); B.append(duct)
    for s_ in (-1, 1):
        B.append(box('pyl', (.12, .3, .5), 'Sky', (s_*.38, 1.22, .64), (0, s_*-25, 0), bv=.05))
        B.append(prism('fin', [(0, 0), (.32, 0), (.18, .36), (.04, .36)], .06, 'Butter', bv=.02)); xform(B[-1], rot=(0, 0, 90)); xform(B[-1], (s_*.72, 1.16, 1.1), (0, s_*-70, 0))
    B.append(box('pylc', (.24, .3, .4), 'Sky', (0, 1.25, .5), bv=.08))
    B.append(cyl('axle', .06, .3, 'Chrome', FC+Vector((0, -.18, 0)), (90, 0, 0), n=12, bv=.01))
    F = [lathe('hub', [(0, -.08), (.13, -.08), (.15, -.02), (.12, .06), (.06, .1), (0, .11)], 'Butter', n=20, angle=50)]
    for k in range(6):
        bl = box('blade', (.46, .16, .025), 'Cream', (.36, 0, 0), (0, 28, 0), bv=.012, seg=2)
        for v in bl.data.vertices: v.co.y *= 1+.6*(v.co.x-.13)/.46
        xform(bl, rot=(0, 0, 60*k)); F.append(bl)
    for o in F: xform(o, rot=(-90, 0, 0)); xform(o, FC+Vector((0, .02, 0)))
    P['Fan'] = F
    objs = pack(P, pivots=piv)
    for o in objs:
        if o.name == 'Glow': o.name = 'Glow_Sky'; o.data.name = 'Glow_Sky'
    return objs+[seat_empty((0, -.05, 1.62))]

if want('Hoover'):
    objs = hoover(); meshes = [o for o in objs if o.type == 'MESH']; bake_ao(meshes, .35, ground=0); ship('Hoover', objs, 'Vehicles'); print('TRIS Hoover', tris(meshes))
    vshots('Hoover', meshes, 3.6, (0, 0, .7)); remove(objs)

# ================= Big Bertha =================
def bertha():
    P = {'Body': [], 'Roller': []}; piv = {}; B = P['Body']
    WR, WW = .56, .5
    WY = (-1.05, .62, 1.82); WX = 1.3
    # chassis and fenders
    B.append(box('chassis', (2.2, 4.2, .5), 'Gunmetal', (0, .35, .72), bv=.12))
    B.append(box('sill', (2.36, 4.0, .34), 'Lilac', (0, .4, .98), bv=.14, seg=3))
    for i, y in enumerate(WY):
        for s in (-1, 1):
            f = halfpipe('fender', WR+.12, WW+.14, 'Butter', 0, 180, 12, .07, bv=False); xform(f, (s*WX, y, WR)); B.append(f)
    # cab
    cab = box('cab', (2.2, 1.3, 1.25), 'Lilac', (0, -1.2, 1.72), bv=.32, seg=4); B.append(cab)
    B.append(box('roof', (2.0, 1.1, .16), 'Butter', (0, -1.15, 2.37), bv=.07))
    ws = prism('wind', rrect(1.7, .62, .14, 5), .06, 'Glass', bv=.02); xform(ws, (0, -1.86, 1.92), (-8, 0, 0)); B.append(ws)
    B.append(frame('wfr', rrect(1.74, .66, .16, 5), [(-.04, -.03), (.035, -.03), (.035, .03), (-.04, .03)], 'Chrome')); xform(B[-1], (0, -1.86, 1.92), (-8, 0, 0))
    for s in (-1, 1):
        sw = prism('swin', rrect(.7, .5, .12, 4), .06, 'Glass', bv=0); xform(sw, rot=(0, 0, 90)); xform(sw, (s*1.1, -1.15, 1.9)); B.append(sw)
        # headlights in chrome cups
        B.append(lathe('hcup', [(0, -.06), (.17, -.06), (.19, 0), (.17, .03), (.14, .02)], 'Chrome', n=20, angle=50, loc=(s*.72, -1.86, 1.28), rot=(90, 0, 0)))
        B.append(lathe('hlamp', [(.145, -.01), (.13, .03), (.07, .055), (0, .06)], 'Glow_White', n=20, angle=70, loc=(s*.72, -1.86, 1.28), rot=(90, 0, 0)))
        # mirrors
        B.append(tube('marm', [(s*1.1, -1.55, 1.95), (s*1.3, -1.6, 2.0)], .025, 'Chrome', n=6))
        B.append(box('mir', (.08, .1, .2), 'Butter', (s*1.33, -1.6, 2.0), bv=.035, seg=2))
    for z in (1.12, 1.24, 1.36, 1.48):
        B.append(box('grill', (.9, .05, .05), 'Chrome', (0, -1.86, z), bv=.02, seg=1))
    B.append(box('bumper', (2.3, .2, .22), 'Chrome', (0, -1.92, .98), bv=.09))
    # beacon on the roof
    B.append(cyl('bbase', .14, .06, 'Chrome', (0, -1.15, 2.47), n=16, bv=.02))
    B.append(lathe('beacon', [(.12, 0), (.12, .06), (.09, .1), (0, .11)], 'Glow_Butter', n=16, angle=70, loc=(0, -1.15, 2.49)))
    # big glitter tank: capsule along Y with butter hoops and two side windows
    TC = Vector((0, .95, 1.5)); TR = .9; TL = 2.2
    tank = lathe('tank', [(0, -TL/2-.32), (.45, -TL/2-.26), (.75, -TL/2-.14), (TR, -TL/2+.05), (TR, -TL/4), (TR, 0), (TR, TL/4), (TR, TL/2-.05), (.75, TL/2+.14), (.45, TL/2+.26), (0, TL/2+.32)], 'Lilac', n=36, angle=40)
    xform(tank, rot=(-90, 0, 0)); xform(tank, TC); B.append(tank)
    for y in (-.75, .75):
        B.append(torus('hoop', TR+.02, .06, 'Butter', TC+Vector((0, y, 0)), (90, 0, 0), n=30, k=5))
    win = []
    for s in (-1, 1):
        # window: chrome frame, glitter fill below a wavy line, dark empty space above, glass pane over all
        W, H = 1.0, .9; cx = TC.y; cz = TC.z
        def gf(u, v, W=W, H=H, s=s):
            x = -W/2+.05+(W-.1)*u; top = .16+.045*math.sin(u*11.2); z = -H/2+.04+(top+H/2-.04)*v
            return (x, -s*.035*(math.sin(u*19)*math.sin(v*13)*.5+.5)*math.sin(v*math.pi*.999+.001)-.005, z)
        fill = grid('fill', gf, 12, 6, 'Glitter', ang=80)
        if sum(p.normal.y for p in fill.data.polygons)*s > 0: fill.data.flip_normals()
        rnd = random.Random(7+s)
        for q in range(11):
            sq = cyl('seq', .036, .012, rnd.choice(('Sequin', 'Gold', 'Crystal_Sky')), (0, 0, 0), (90, rnd.uniform(0, 60), 0), n=5, bv=0)
            xform(sq, (rnd.uniform(-W/2+.12, W/2-.12), 0, rnd.uniform(-H/2+.12, .1))); xform(sq, rot=(0, 0, 90)); xform(sq, (s*(TR+.06), cx, cz)); B.append(sq)
        empt = prism('empt', rrect(W-.1, H-.1, .2, 5), .03, 'Cream', bv=0)
        for o, dx in ((fill, .015), (empt, .0)):
            xform(o, rot=(0, 0, 90)); xform(o, (s*(TR+.03+dx), cx, cz))
        pane = prism('pane', rrect(W-.06, H-.06, .22, 5), .02, 'Glass', bv=0); xform(pane, rot=(0, 0, 90)); xform(pane, (s*(TR+.085), cx, cz))
        fr = frame('wfr2', rrect(W, H, .26, 5), [(-.06, -.05), (.05, -.05), (.05, .06), (-.06, .06)], 'Chrome'); xform(fr, rot=(0, 0, 90)); xform(fr, (s*(TR+.07), cx, cz))
        # a flat pad on the tank so the window sits flush
        pad = box('pad', (.2, W+.12, H+.12), 'Lilac', (s*(TR-.08), cx, cz), bv=.06, seg=2)
        B += [fill, empt, pane, fr, pad]
        # rivets round the frame
        for k in range(8):
            a = TAU*(k+.5)/8; B.append(rivet(.024, (s*(TR+.125), cx+.56*math.cos(a), cz+.5*math.sin(a)), d=(s, 0, 0), m='Chrome', n=5))
    # top hatch, vent stack and the big suction hose from roller hood to tank
    B.append(cyl('hatch', .28, .1, 'Butter', TC+Vector((0, .5, TR+.02)), n=24, bv=.03))
    B.append(cyl('hatchk', .07, .1, 'Chrome', TC+Vector((0, .5, TR+.1)), n=12, bv=.02))
    B.append(hose('hose', [(-1.25, -2.12, .86), (-1.3, -1.95, 1.5), (-1.28, -1.35, 2.25), (-1.0, -.62, 2.3), (-.55, -.2, 2.2)], .16, 'Butter', ribs=13, depth=.12, n=10))
    B.append(cyl('hcollar', .21, .14, 'Chrome', (-.5, -.16, 2.18), (62, 0, -45), n=16, bv=.03))
    B.append(cyl('hcollar2', .21, .14, 'Chrome', (-1.25, -2.12, .84), (0, 0, 0), n=16, bv=.03))
    # rear: tail lights and a ladder
    for s in (-1, 1):
        B.append(lathe('tl', [(.09, -.02), (.085, .03), (.04, .05), (0, .055)], 'Glow_Red', n=16, angle=70, loc=(s*.85, 2.47, .95), rot=(-90, 0, 0)))
    for z in (.95, 1.25, 1.55): B.append(box('rung', (.5, .04, .04), 'Chrome', (0, 2.36, z), bv=.015, seg=1))
    # roller header: 4 m butter hood on chrome arms
    RC = Vector((0, -2.2, .42)); piv['Roller'] = tuple(RC)
    P['Roller'] = roller(.4, 3.84, nu=32, nv=6, flutes=16, stripes=4); place(P['Roller'], RC)
    B.append(halfpipe('rhood', .52, 4.0, 'Butter', 55, 182, 18, .07)); xform(B[-1], RC)
    B.append(halfpipe('rlip', .55, 4.04, 'Lilac', 50, 68, 3, .05)); xform(B[-1], RC)
    for s in (-1, 1):
        B.append(cyl('rplate', .5, .08, 'Lilac', RC+Vector((s*2.02, 0, .1)), (0, 90, 0), n=28, bv=.025, seg=1))
        B.append(cyl('rcap', .16, .06, 'Chrome', RC+Vector((s*2.08, 0, 0)), (0, 90, 0), n=14, bv=.02, seg=1))
        B.append(tube('rarm', [RC+Vector((s*.75, .35, .35)), (s*.75, -1.6, .95), (s*.72, -1.2, 1.0)], .07, 'Chrome', n=10, smooth_pts=3))
    # wheels: odd = left (+X), 1/2 front
    k = 1
    for y in WY:
        for s in (1, -1):
            nm = f'Wheel_{k}'; c = (s*WX, y, WR); P[nm] = place(wheel(WR, WW, tread=11, n=20, sides=(s,)), c); piv[nm] = c; k += 1
    objs = pack(P, pivots=piv)
    return objs+[seat_empty((0, -1.2, 2.05))]

if want('Bertha'):
    objs = bertha(); meshes = [o for o in objs if o.type == 'MESH']; bake_ao(meshes, .5, ground=0); ship('Bertha', objs, 'Vehicles'); print('TRIS Bertha', tris(meshes))
    vshots('Bertha', meshes, 5.6, (0, 0, 1.1)); remove(objs)
if not ONLY: contact(f'{PREV}/vehicles.png', 3)
