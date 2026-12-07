"""World set dressing and collectibles: lost party Balloons (+Gift), party wrecks Wreck_1..4 (+Beacon), candy rocks Rock_1..5,
giant party props Prop_*, bloom flowers Flower_1..4 and a grass Tuft. Buried things extend below z = 0 so they sit half-sunk in the ground.
Run: blender -b --factory-startup -P art/blender/world.py  (ONLY=Balloons,Wreck_1,Rock_3,..., DRAFT=1)"""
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

# ---------- world helpers ----------
def settle(objs, depth):
    """Move parts so the lowest point sits `depth` metres below the ground."""
    lo = min((o.matrix_world @ v.co).z for o in objs for v in o.data.vertices); place(objs, (0, 0, -depth-lo)); return objs
def pebble(name, size, m, loc=(0, 0, 0), seed=1, sub=2, lump=.12, flat=0, rot=(0, 0, 0)):
    """Rounded candy pebble: icosphere with soft low-frequency lumps."""
    o = ico(name, 1, m, (0, 0, 0), sub+1 if sub and max(size) > .9 and name == 'r' else sub); r = random.Random(seed); ph = [r.uniform(0, TAU) for _ in range(6)]; fr = [r.uniform(1.2, 2.6) for _ in range(6)]
    for v in o.data.vertices:
        c = v.co; k = 1+lump*(math.sin(c.x*fr[0]+ph[0])*math.sin(c.y*fr[1]+ph[1])+.6*math.sin(c.z*fr[2]+ph[2]+c.x*fr[3]))
        if flat and c.z < 0: k *= 1-flat*(-c.z)
        v.co = c*k
    o.data.update(); xform(o, (0, 0, 0), rot, size); xform(o, loc); return smooth(o, 180)
def crystal(r, h, m, loc, d=(0, 0, 1), n=6, roll=0):
    o = lathe('cr', [(0, -.3*h), (r, -.3*h), (r*1.04, h*.72), (0, h)], m, n=n, angle=20); flat(o); return aim(o, loc, Vector(d).normalized(), roll)
def bow(s, m, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Ribbon bow: two puffy loops, a knot and two tails. Unit size s."""
    P = []
    for k in (-1, 1):
        lp = torus('loop', .30*s, .12*s, m, (k*.34*s, 0, .2*s), (90, k*-30, 0), n=16, k=7, scale=(1.15, .8, .9)); P.append(lp)
        P.append(strap('tail', [(k*.06*s, -.05*s, 0), (k*.25*s, -.18*s, -.06*s), (k*.42*s, -.30*s, -.03*s)], .14*s, .03*s, m))
    P.append(sphere('knot', .15*s, m, (0, 0, .07*s), (1, .9, .8), u=10, v=6))
    return place(P, loc, rot)
def berm(R, n, m='Rock_Peach', seed=3, h=.42, s=.8, tilt=0):
    """Cartoon crash ring: lumpy half-buried pebbles round the impact."""
    r = random.Random(seed); P = []; n = int(n*1.5); s *= .62
    for i in range(n):
        a = TAU*i/n+r.uniform(-.12, .12); rr = R*r.uniform(.92, 1.12); sz = s*r.uniform(.7, 1.35)
        P.append(pebble('berm', (sz, sz*r.uniform(1.1, 1.6), sz*h), m, (rr*math.cos(a), rr*math.sin(a), sz*h*.15), seed+i, 1 if sz < .6 else 2, .15, rot=(0, 0, math.degrees(a))))
    return P
def confetti(R0, R1, n, seed=5, mats=('Candy_Pink', 'Candy_Mint', 'Candy_Butter', 'Candy_Lilac', 'Sky'), sz=.22):
    r = random.Random(seed); P = []
    for i in range(n):
        a = r.uniform(0, TAU); d = r.uniform(R0, R1); s = sz*r.uniform(.7, 1.3)
        if r.random() < .5: o = box('cf', (s, s*.6, .03), r.choice(mats), bv=0)
        else: o = cyl('cf', s*.45, .03, r.choice(mats), n=6, bv=0)
        xform(o, (d*math.cos(a), d*math.sin(a), .02), (r.uniform(-12, 12), r.uniform(-12, 12), r.uniform(0, 360))); P.append(o)
    return P
def beacon(loc, lean=(6, -4)):
    """Survey beacon on a pole: pivot at the base of the pole."""
    P = [cyl('pole', .045, 1.7, 'Chrome', (0, 0, .55), n=8, bv=.01, seg=1),
         lathe('bcup', [(0, -.1), (.16, -.1), (.18, .0), (.15, .03)], 'Gunmetal', n=12, angle=50, loc=(0, 0, 1.4)),
         lathe('bulb', [(.14, 0), (.16, .12), (.12, .26), (0, .32)], 'Glow_Pink', n=12, angle=70, loc=(0, 0, 1.4)),
         cyl('bcap', .06, .05, 'Chrome', (0, 0, 1.74), n=8, bv=.01, seg=1),
         prism('flag', [(0, 0), (.42, -.12), (0, -.26)], .02, 'Butter', bv=0)]
    xform(P[-1], (0, 0, 1.3)); xform(P[-1], (.045, 0, 0))
    place(P, rot=(lean[0], lean[1], 0)); place(P, loc); return P
def finish_wreck(name, body, cx=(4.5, -2.5)):
    P = {'Wreck': body, 'Beacon': beacon((cx[0], cx[1], 0))}
    objs = pack(P, pivots={'Beacon': (cx[0], cx[1], 0)}, wn=False); return objs

reset()

# ================= Balloons =================
def balloon(R, m, loc, tilt=(0, 0)):
    pr = []
    for i in range(10):
        t = -math.pi/2+math.pi*i/9; x = R*math.cos(t); z = R*math.sin(t)
        if z < 0: z *= 1.22; x *= 1-.10*(-math.sin(t))**3
        pr.append((x, z))
    pr = [(0, -1.22*R-.09*R*1.6)] + [(.1*R, -1.22*R-.1*R), (.06*R, -1.22*R+.01)] + pr[1:]
    o = lathe('bln', pr, m, n=16, angle=80); xform(o, rot=(tilt[0], tilt[1], 0)); xform(o, loc)
    return o, Vector(loc)+(Matrix.Rotation(rad(tilt[0]), 3, 'X') @ Matrix.Rotation(rad(tilt[1]), 3, 'Y') @ Vector((0, 0, -1.4*R)))
def curly(a, b, r=.04, turns=6, n=40):
    a, b = Vector(a), Vector(b); d = (b-a); t = d.normalized(); x = t.cross(Vector((1, 0, 0)) if abs(t.x) < .9 else Vector((0, 1, 0))).normalized(); y = t.cross(x)
    return [a+d*(i/n)+(x*math.cos(TAU*turns*i/n)+y*math.sin(TAU*turns*i/n))*r*math.sin(math.pi*i/n)**.5 for i in range(n+1)]
def balloons():
    K = Vector((0, 0, 2.55))     # knot where the bunch's strings gather (pivot)
    P = {'Balloons': [], 'Gift': []}
    spec = [('Balloon_Pink', (0, 0, 3.75), .5, (0, 0)), ('Balloon_Sky', (-.62, .2, 3.45), .45, (8, -16)), ('Balloon_Butter', (.6, .15, 3.42), .45, (6, 15)),
            ('Balloon_Mint', (-.25, -.5, 3.2), .42, (-14, -6)), ('Balloon_Lilac', (.32, .48, 3.25), .43, (14, 8))]
    for m, c, R, tl in spec:
        o, tie = balloon(R, m, c, tl); P['Balloons'].append(o)
        P['Balloons'].append(tube('str', curly(tie, K, .025, 4, 16), .009, 'Paper', n=3))
    P['Balloons'].append(sphere('knot', .03, 'Paper', K, u=8, v=5))
    # gift on the ground, tied to the knot with a long curly ribbon
    g = .6; P['Gift'] += [box('gbox', (g, g, g*.86), 'Lilac', (0, 0, g*.43), bv=.04), box('glid', (g*1.06, g*1.06, g*.16), 'Lilac', (0, 0, g*.84), bv=.03)]
    for rz in (0, 90):
        P['Gift'].append(box('rib', (g*1.08, g*.16, g*.94), 'Butter', (0, 0, g*.46), (0, 0, rz), bv=.015, seg=2))
    P['Gift'] += bow(.4, 'Butter', (0, 0, g*.92))
    P['Gift'].append(tube('tether', curly((0, 0, g*.98), K, .045, 8, 40), .011, 'Butter', n=3))
    objs = pack(P, pivots={'Balloons': tuple(K)}, wn=False)
    return objs

if want('Balloons'):
    objs = balloons(); bake_ao(objs, .12, ground=0); ship('Balloons', objs, 'Collect'); print('TRIS Balloons', tris(objs))
    shots('Balloons', objs, [((4.6, -7.4, 3.0), (0, 0, 2.15), 50), ((1.1, -1.7, 1.0), (0, 0, .45), 50)], fr=10)
    far('Balloons', objs, look_z=2.2); remove(objs)

# ================= Party wrecks =================
def disco(R, loc, n=16, v=10, grout='Gunmetal', inset=.12, seed=2):
    """Mirror ball: flat facets in Chrome / ChromePink with dark grout lines."""
    o = sphere('disco', R, 'Chrome', (0, 0, 0), u=n, v=v); o.data.materials.append(mat('ChromePink')); o.data.materials.append(mat(grout))
    bm = bmesh.new(); bm.from_mesh(o.data); r = random.Random(seed)
    res = bmesh.ops.inset_individual(bm, faces=bm.faces[:], thickness=R*inset*TAU/n/2, depth=0)
    inner = set(bm.faces) - set(res['faces'])
    for f in bm.faces:
        f.smooth = False
        f.material_index = (1 if r.random() < .35 else 0) if f in inner else 2
    bm.to_mesh(o.data); bm.free(); xform(o, loc); return o
def streamer(path, w, m, turns=2.5):
    return strap('stm', curve(path, 5), w, .02, m, twist=lambda t: t*TAU*turns)

def wreck1():
    """Party-bus rocket: windows along the side, fins, a disco ball on the roof, streamers trailing."""
    B = []; L = 6.2; R = 1.15
    prof = [(0, -L/2-.25), (.55, -L/2-.12), (.95, -L/2+.25), (R, -L/2+.8), (R, L/2-1.6), (.95, L/2-.75), (.6, L/2-.15), (.22, L/2+.2), (0, L/2+.3)]
    body = lathe('rk', prof, 'Bubblegum', n=28, angle=40)
    bands(body, lambda z: 'Cream' if -.15 < z < 1.25 else 'Butter' if z > L/2-.75 else None)
    B.append(body)
    B.append(lathe('noz', [(.55, -L/2-.1), (.75, -L/2-.75), (.62, -L/2-.72), (.42, -L/2-.15)], 'Chrome', n=24, angle=40))
    for z in (-L/2+.8, L/2-1.6):
        B.append(torus('hoop', R+.02, .07, 'Chrome', (0, 0, z), n=28, k=6))
    for k in range(4):
        f = prism('fin', [(0, 0), (1.1, -.2), (1.3, -1.3), (.9, -1.5), (0, -1.1)], .18, 'Butter', bv=.06, seg=2)
        xform(f, rot=(90, 0, 0)); xform(f, (R-.1, 0, -L/2+1.2)); xform(f, rot=(0, 0, 45+90*k)); B.append(f)
    # windows down both sides (bus style), door with lettering
    for s in (-1, 1):
        for i in range(5):
            z = -1.6+i*.9 if i < 4 else 2.1
            if s > 0 and i == 2: continue
            q = Vector((s*R, 0, z)); B.append(lathe('prt', [(.3, -.06), (.33, .03), (.27, .07), (.22, .04)], 'Chrome', n=16, angle=50, loc=q, rot=(0, s*90, 0)))
            B.append(lathe('pgl', [(.25, -.04), (.22, .03), (0, .05)], 'Glass', n=16, angle=60, loc=q, rot=(0, s*90, 0)))
            B.append(cyl('pin', .24, .02, 'Plum', q-Vector((s*.04, 0, 0)), (0, 90, 0), n=12, bv=0))
    door = box('door', (.12, .9, 1.4), 'Butter', (R-.02, 0, .2), bv=.08); B.append(door)
    B.append(box('dwin', (.06, .5, .45), 'Glass', (R+.05, 0, .45), bv=.04))
    # roof rack with disco ball (the rocket lies on its side: +Y is the roof)
    B.append(cyl('mast', .1, .7, 'Chrome', (0, R+.3, .3), (90, 0, 0), n=10, bv=.02))
    B.append(disco(.75, (0, R+1.35, .3), 16, 10))
    B.append(torus('dring', .12, .03, 'Chrome', (0, R+.62, .3), (0, 90, 0), n=10, k=5))
    for k, m in enumerate(('Fabric_Pink', 'Candy_Mint', 'Felt_Butter', 'Sky', 'Candy_Lilac')):
        a = TAU*k/5+.3; p0 = Vector((math.cos(a)*.9, math.sin(a)*.9, -L/2-.3))
        B.append(streamer([p0, p0+Vector((math.cos(a)*.7, math.sin(a)*.5-.2, -.9)), p0+Vector((math.cos(a)*1.4, math.sin(a)*.8-.8, -2.0)), p0+Vector((math.cos(a)*1.8, math.sin(a)*.9-1.5, -3.0))], .22, m))
    place(B, rot=(90, 0, 0))           # lathe axis Z -> nose to -Y, roof (+Y) up
    place(B, rot=(15, -9, 18))         # nose-down crash, slight roll
    settle(B, 1.3); place(B, (0, .4, 0))
    B += berm(3.4, 13, seed=4, s=.9); B += confetti(2.5, 5.5, 34)
    for i in range(4): B.append(box('chunk', (.5, .3, .25), 'Bubblegum', (math.cos(i*1.9)*4.4, math.sin(i*1.9)*4.4-1, .05), (10*i, 20, 50*i), bv=.06, seg=1))
    return finish_wreck('Wreck_1', B, (4.6, -3.2))

def wreck2():
    """Birthday-cake flying saucer: chrome saucer rim, three frosted tiers, candles, a glass bubble on top."""
    B = []
    B.append(lathe('sau', [(0, -.55), (2.6, -.45), (3.6, -.05), (3.65, .08), (3.0, .28), (0, .3)], 'Chrome', n=40, angle=35))
    for i in range(12):
        a = TAU*i/12; B.append(lathe('sl', [(.16, -.04), (.15, .08), (0, .14)], 'Glow_Butter', n=8, angle=70, loc=(3.38*math.cos(a), 3.38*math.sin(a), .02), rot=(math.degrees(math.sin(a))*-40, math.degrees(math.cos(a))*40, 0)))
    z = .25
    for k, (r, h) in enumerate(((2.8, .95), (2.0, .85), (1.25, .75))):
        tier = lathe('tier', [(0, z), (r, z), (r, z+h*.42), (r, z+h*.5), (r, z+h), (r*.96, z+h+.1), (0, z+h+.12)], 'Sponge', n=36, angle=40)
        bands(tier, lambda zz, z=z, h=h: 'Jam' if z+h*.42 <= zz <= z+h*.5+.001 else 'Frosting' if zz > z+h-.02 else None)
        B.append(tier)
        rnd = random.Random(k)
        for i in range(14+k*-3):
            a = TAU*(i+rnd.uniform(-.2, .2))/(14-k*3); d = rnd.uniform(.18, .42)*h
            p = Vector((r*1.01*math.cos(a), r*1.01*math.sin(a), z+h))
            B.append(tube('drip', [p+Vector((0, 0, .05)), p-Vector((0, 0, d))], .12, 'Frosting', n=6)); B.append(sphere('dt', .12, 'Frosting', p-Vector((0, 0, d)), u=8, v=5))
        B.append(torus('pipe', r*.97, .09, 'Frosting', (0, 0, z+h+.06), n=36, k=6))
        z += h+.08
    B.append(sphere('dome', 1, 'Glass', (0, 0, z), (.9, .9, .75), u=20, v=12)); cut(B[-1], (0, 0, z), (0, 0, -1))
    B.append(sphere('alien', .35, 'Candy_Mint', (0, 0, z+.25), u=12, v=8))
    for i, (r, zz, n) in enumerate(((2.35, 1.3, 7), (1.65, 2.25, 6), (1.0, 3.05, 0))):
        for j in range(n):
            a = TAU*(j+.3*i)/n; c = Vector((r*math.cos(a), r*math.sin(a), zz))
            cd = lathe('cnd', [(0, 0), (.08, 0), (.08, .6), (0, .6)], 'Candy_Pink' if j % 2 else 'Candy_Mint', n=8, angle=40, loc=c); B.append(cd)
            bands(cd, lambda q: 'White' if int(q*10) % 2 else None)
            B.append(lathe('fl', [(0, 0), (.08, .06), (.06, .18), (0, .3)], 'Glow_Butter', n=8, angle=80, loc=c+Vector((0, 0, .62))))
    place(B, rot=(19, -10, 0)); settle(B, 1.25)
    B += berm(4.4, 15, seed=8, s=1.0); B += confetti(3.2, 6.5, 36, seed=9)
    for i in range(5): B.append(pebble('crumb', (.35, .3, .25), 'Sponge', (math.cos(i*1.3+2)*5.2, math.sin(i*1.3+2)*5.2, .05), 20+i, 1))
    return finish_wreck('Wreck_2', B, (-4.8, -3.6))

def wreck3():
    """DJ-booth satellite: speaker box body, twin decks on top, solar wings (one snapped), a bent dish antenna."""
    B = []
    B.append(box('core', (2.6, 2.0, 1.7), 'Lilac', (0, 0, 0), bv=.28, seg=3))
    B.append(box('band', (2.66, 2.06, .3), 'Bubblegum', (0, 0, -.35), bv=.12, seg=2))
    # speakers front and back
    for s in (-1, 1):
        for x, z, r in ((-.55, .02, .56), (.68, .3, .34)):
            c = Vector((x*s, s*1.0, z))
            B.append(lathe('spk', [(0, -.1), (r+.08, -.1), (r+.1, .02), (r, .08), (r*.85, .02), (r*.35, -.08), (r*.3, -.02), (0, .02)], 'Chrome', n=24, angle=40, loc=c, rot=(-s*90, 0, 0)))
            bands(B[-1], lambda d, r=r: 'Ink' if r*.32 < d < r*.98 else None, key=lambda p, c=c: (Vector(p.center)-c).length)
            B.append(torus('glo', r+.13, .04, 'Glow_Pink', c+Vector((0, s*.1, 0)), (90, 0, 0), n=24, k=5))
        B.append(box('tw', (.42, .1, .22), 'Butter', (s*.68, s*1.02, -.25), bv=.06, seg=1))
    # decks on top
    B.append(box('deckt', (2.4, 1.5, .18), 'Lilac', (0, 0, .92), bv=.07))
    for x in (-.65, .65):
        B.append(cyl('plat', .5, .06, 'Ink', (x, 0, 1.04), n=24, bv=.015, seg=1))
        B.append(cyl('lbl', .17, .02, 'Butter' if x < 0 else 'Bubblegum', (x, 0, 1.08), n=16, bv=0))
        B.append(box('arm', (.06, .6, .05), 'Chrome', (x+.4, .1, 1.12), (0, 0, 20), bv=.02, seg=1))
    for i in range(6): B.append(cyl('btn', .06, .06, ('Glow_Mint', 'Glow_Pink', 'Glow_Butter')[i % 3], (-.12+.12*(i % 3), -.25+.3*(i//3), 1.06), n=8, bv=.01, seg=1))
    # solar wings
    for s in (-1, 1):
        B.append(cyl('strut', .07, 1.0, 'Chrome', (s*1.75, 0, 0), (0, 90, 0), n=8, bv=.01))
        w = box('wing', (2.6, 1.3, .08), 'Solar', (s*3.5, 0, 0), bv=.03, seg=1)
        B.append(w); B.append(frame('wf', [(x, z) for x, z in rrect(2.6, 1.3, .05, 1)], [(-.04, -.06), (.04, -.06), (.04, .06), (-.04, .06)], 'Chrome')); xform(B[-1], rot=(-90, 0, 0)); xform(B[-1], (s*3.5, 0, 0))
        for k in (-1, 0, 1): B.append(box('sg', (2.5, .025, .1), 'Chrome', (s*3.5, k*.33, 0), bv=0))
        if s > 0:
            for o in B[-6:]: xform(o, (-2.25, 0, 0)); xform(o, rot=(0, -38, 12)); xform(o, (2.25, 0, 0))
    # bent dish antenna
    B.append(tube('ant', [(0, .4, .95), (.1, .5, 1.9), (.6, .7, 2.5), (1.2, .7, 2.6)], .06, 'Chrome', n=8, smooth_pts=3))
    dish = lathe('dish', [(0, -.05), (.75, .15), (.8, .22), (.72, .2), (0, .03)], 'Cream', n=24, angle=40); xform(dish, rot=(0, 70, 30)); xform(dish, (1.3, .72, 2.55)); B.append(dish)
    B.append(sphere('feed', .1, 'Glow_Mint', (1.75, .9, 2.75), u=10, v=6))
    place(B, scale=(1.3, 1.3, 1.3)); place(B, rot=(12, 10, 35)); settle(B, 1.1)
    B += berm(3.6, 13, seed=12, s=.85, m='Rock'); B += confetti(2.6, 6.0, 30, seed=13)
    for i in range(3): B.append(box('vinyl', (.6, .6, .03), 'Ink', (math.cos(i*2.2)*4.3, math.sin(i*2.2)*4.3, .03), (0, 8, 30*i), bv=0)); B.append(cyl('rec', .3, .035, 'Ink', (math.cos(i*2.2+1)*4.6, math.sin(i*2.2+1)*4.6, .03), (6, 4, 0), n=16, bv=0))
    return finish_wreck('Wreck_3', B, (1.8, -5.0))

def fringe(r0, r1, h, m, loc, d, n=20, k=3):
    """Paper fringe skirt (frustum with a saw-tooth hem), stacked k times down a spike."""
    P = []
    for j in range(k):
        t0 = j/k; ra, rb = r0+(r1-r0)*t0, r0+(r1-r0)*(t0+1/k)
        def f(u, v, ra=ra, rb=rb, t0=t0):
            a = TAU*u; i = round(u*n*2); tooth = .55 if i % 2 else 1.0
            z = h*(t0+v*tooth/k); rr = (ra+(rb-ra)*v*tooth)*1.08
            return (rr*math.cos(a), rr*math.sin(a), z)
        o = grid('fr', f, n*2, 1, m, closed_u=True, thick=.03, ang=60); P.append(o)
    return aims(P, loc, d)
def wreck4():
    """Pinata probe: a star-burst of paper-fringed spikes round a crepe ball, with a chrome antenna and tassels."""
    B = []; mats = ['Candy_Pink', 'Candy_Mint', 'Candy_Butter', 'Candy_Lilac', 'Sky', 'Coral']
    B.append(ico('core', 1.5, 'Candy_Lilac', (0, 0, 0), 2))
    B += fringe(1.35, 1.35, .3, 'Fabric_Pink', (0, 0, -.15), (0, 0, 1), 24, 1)
    dirs = [Vector(v).normalized() for v in ((1, 0, .2), (-1, 0, .2), (0, 1, .1), (0, -1, .1), (0, 0, 1), (.6, .6, -.6), (-.6, -.5, -.6), (.7, -.7, .6), (-.7, .7, .6), (0, 0, -1))]
    for i, d in enumerate(dirs):
        L = 2.6; base = d*1.1; m = mats[i % len(mats)]
        cone = lathe('spk', [(0, 0), (.75, 0), (.05, L), (0, L+.02)], m, n=14, angle=40); aim(cone, base, d); B.append(cone)
        B += fringe(.78, .14, L*.92, mats[(i+2) % len(mats)], base, d, 12, 3)
        B.append(aim(lathe('tip', [(0, 0), (.14, .02), (.1, .16), (0, .2)], 'Gold', n=8, angle=60), base+d*L, d))
    for k in range(4):
        B.append(tube('tas', [(.3*k-.45, .9, -1.3), (.3*k-.4, 1.1, -2.0), (.3*k-.3, 1.25, -2.6)], .05, mats[k], n=5))
    B.append(cyl('mast', .06, 1.8, 'Chrome', (0, 0, 0), n=8, bv=.01)); aim(B[-1], Vector((.3, -.5, 1)).normalized()*2.0, Vector((.3, -.5, 1)))
    place(B, rot=(-25, 12, 40)); settle(B, 1.4)
    B += berm(4.0, 14, seed=16, s=.95); B += confetti(2.8, 6.2, 40, seed=17)
    return finish_wreck('Wreck_4', B, (-4.4, 3.2))

for nm, fn, cam in (('Wreck_1', wreck1, ((9, -12, 6.5), (0, 0, 1.2))), ('Wreck_2', wreck2, ((9.5, -12, 7), (0, 0, 1.3))), ('Wreck_3', wreck3, ((9, -11.5, 6.5), (0, 0, 1.2))), ('Wreck_4', wreck4, ((9, -12, 6.5), (0, 0, 1.4)))):
    if want(nm):
        objs = fn(); bake_ao(objs, .4, ground=0); ship(nm, objs, 'Collect'); print('TRIS', nm, tris(objs), [(o.name, tris([o])) for o in objs])
        shots(nm, objs, [cam+(35,), ((-cam[0][0]*.9, -cam[0][1]*.9, cam[0][2]), cam[1], 35)], fr=40); remove(objs)

# ================= Candy rocks and crystals =================
def rock1():   # big rounded lilac boulder with a peach companion
    return [pebble('r', (1.7, 1.4, 1.25), 'Rock', (0, 0, .55), 11, 2, .1, .25, (0, 0, 20)), pebble('r', (.7, .6, .5), 'Rock_Peach', (1.45, -.6, .05), 12, 2, .12)]
def rock2():   # stacked pebble cairn
    return [pebble('r', (1.1, .95, .62), 'Rock_Peach', (0, 0, .05), 21, 2, .1), pebble('r', (.72, .64, .45), 'Rock', (.1, .05, .88), 22, 2, .1, rot=(0, 8, 30)),
            pebble('r', (.42, .38, .3), 'Rock_Peach', (.05, .1, 1.5), 23, 1, .1, rot=(0, -10, 0)), pebble('r', (.5, .45, .35), 'Rock_Dark', (-1.05, .4, -.05), 24, 1, .12)]
def rock3():   # dark boulder sprouting pink crystals
    P = [pebble('r', (1.3, 1.1, .9), 'Rock_Dark', (0, 0, .3), 31, 2, .12)]
    for i, (x, y, r, h, tx, ty) in enumerate(((.2, -.2, .32, 1.9, -8, 12), (-.35, .1, .25, 1.4, 22, -18), (.55, .25, .22, 1.2, -25, -20), (-.1, .55, .18, .9, 30, 20), (.6, -.45, .15, .75, -30, 35))):
        d = Matrix.Rotation(rad(tx), 3, 'X') @ Matrix.Rotation(rad(ty), 3, 'Y') @ Vector((0, 0, 1))
        P.append(crystal(r, h, 'Crystal_Pink', (x, y, .7), d, 6, i*17))
    return P
def rock4():   # crystal cluster on a small base
    P = [pebble('r', (1.0, .9, .45), 'Rock', (0, 0, 0), 41, 2, .1)]
    spec = ((0, 0, .38, 2.6, 0, 0, 'Crystal_Sky'), (.35, .2, .27, 1.8, -10, 26, 'Crystal_Lilac'), (-.35, .15, .28, 1.9, -14, -24, 'Crystal_Sky'), (.1, -.38, .24, 1.5, 28, 8, 'Crystal_Lilac'), (-.15, .42, .2, 1.2, -30, -6, 'Crystal_Mint'), (.5, -.2, .16, .8, 20, 40, 'Crystal_Sky'), (-.55, -.25, .15, .7, 20, -40, 'Crystal_Mint'))
    for i, (x, y, r, h, tx, ty, m) in enumerate(spec):
        d = Matrix.Rotation(rad(tx), 3, 'X') @ Matrix.Rotation(rad(ty), 3, 'Y') @ Vector((0, 0, 1)); P.append(crystal(r, h, m, (x, y, .15), d, 6, i*23))
    return P
def rock5():   # long flat slab with pebbles and mint crystals
    P = [pebble('r', (2.0, 1.2, .55), 'Rock_Dark', (0, 0, .1), 51, 2, .1, rot=(0, 4, 10)), pebble('r', (.7, .6, .55), 'Rock', (1.55, .55, .2), 52, 2, .12), pebble('r', (.45, .4, .35), 'Rock_Peach', (-1.75, -.55, .05), 53, 1, .12)]
    for i, (x, y, r, h, tx, ty) in enumerate(((-.6, .1, .2, 1.0, -10, -15), (-.35, .3, .16, .7, 15, -5), (.7, -.2, .18, .85, 5, 20))):
        d = Matrix.Rotation(rad(tx), 3, 'X') @ Matrix.Rotation(rad(ty), 3, 'Y') @ Vector((0, 0, 1)); P.append(crystal(r, h, 'Crystal_Mint', (x, y, .4), d, 6, i*31))
    return P
for i, fn in enumerate((rock1, rock2, rock3, rock4, rock5)):
    nm = f'Rock_{i+1}'
    if want(nm):
        P = fn(); place(P, scale=(.9, .9, .9)) if nm == 'Rock_5' else None; settle(P, .5); objs = pack({nm: P}, wn=False); bake_ao(objs, .5, ground=0); ship(nm, objs, 'World'); print('TRIS', nm, tris(objs))
        shots(nm, objs, [((3.6, -5.2, 2.6), (0, 0, .7), 50)], fr=12); remove(objs)

# ================= Giant party props =================
def prop_cake():
    """Giant cake slice: sponge and jam layers, frosting top with drips, a cherry and a candle."""
    P = []; R = 6.5; A = 42; H = [('Sponge', 1.3), ('Jam', .35), ('Sponge', 1.3), ('Jam', .3), ('Sponge', 1.1)]
    def sector(r, a): return [(0, 0)]+[polar(r, -a/2+a*i/10) for i in range(11)]
    z = 0
    for m, h in H:
        o = prism('ly', [(x, y) for x, y in sector(R, A)], h, m, bv=.06, seg=2); xform(o, rot=(90, 0, 0)); xform(o, (0, 0, z+h/2)); P.append(o); z += h
    top = prism('ft', [(x, y) for x, y in sector(R+.12, A+2)], .45, 'Frosting', bv=.18, seg=3); xform(top, rot=(90, 0, 0)); xform(top, (-.06, 0, z+.18)); P.append(top)
    rnd = random.Random(4)
    for i in range(13):
        t = (i+.5)/13; a = rad(-A/2+A*t); p = Vector((R*1.01*math.cos(a), R*1.01*math.sin(a), z+.1)); d = rnd.uniform(.5, 1.4)
        top = p+Vector((0, 0, .025*(i % 3)))     # neighbouring drips overlap: stagger their flat top caps so no two share a plane
        P.append(tube('dr', [top, p-Vector((0, 0, d))], .22, 'Frosting', n=8)); P.append(sphere('dt', .22, 'Frosting', p-Vector((0, 0, d)), u=10, v=6))
    for s in (-1, 1):
        for i in range(4):
            t = (i+.6)/4.5; a = rad(s*A/2); p = Vector((R*t*math.cos(a), R*t*math.sin(a), z+.1)); n = Vector((-math.sin(a)*s, math.cos(a)*s, 0)); d = rnd.uniform(.4, 1.1)
            P.append(tube('dr', [p+n*.12, p+n*.12-Vector((0, 0, d))], .2, 'Frosting', n=8)); P.append(sphere('dt', .2, 'Frosting', p+n*.12-Vector((0, 0, d)), u=10, v=6))
    for i in range(7):
        # overlapping piped swirls: an 8-sided tube has no flat top/bottom, and each ring gets its own spin and a few mm of height
        # so neighbours never share a facet plane (k=6 gave every ring the same flat top -> z-fighting)
        a = rad(-A/2+A*(i+.5)/7); P.append(torus('sw', .32, .14, 'Frosting', (R*.88*math.cos(a), R*.88*math.sin(a), z+.5+.008*(i % 2)), (0, 0, 7*i), n=12, k=8))
    P.append(sphere('cherry', .45, 'Jam', (R*.55, 0, z+.85), u=16, v=10)); P.append(tube('stalk', [(R*.55, 0, z+1.2), (R*.55-.1, .1, z+1.7), (R*.55-.35, .2, z+2.0)], .05, 'Leaf_Dark', n=6, smooth_pts=3))
    c = Vector((R*.3, 0, z+.4)); cd = lathe('cnd', [(0, 0)]+[(.2, 2.4*i/12) for i in range(13)]+[(.17, 2.42), (0, 2.42)], 'Candy_Pink', n=12, angle=40, loc=c)
    bands(cd, lambda k: 'White' if int(k) % 2 and k < 12.2 else None, key=lambda p: (p.center.z-c.z)/2.4*12+.5*math.sin(math.atan2(p.center.y-c.y, p.center.x-c.x))); P.append(cd)
    P.append(lathe('wick', [(0, 0), (.03, 0), (.03, .2), (0, .2)], 'Ink', n=6, loc=c+Vector((0, 0, 2.4)))); P.append(lathe('fl', [(0, 0), (.2, .15), (.15, .45), (0, .75)], 'Glow_Butter', n=10, angle=80, loc=c+Vector((0, 0, 2.5))))
    place(P, (-R*.45, 0, 0)); place(P, rot=(6, -9, 30)); return P
def prop_hat():
    """Toppled giant party hat with zig-zag stripes, polka dots, a ruffle brim and a pompom."""
    P = []; H = 7.0; R = 2.4
    cone = lathe('hat', [(0, 0), (R, 0)]+[(R*(1-t/20)+.02, H*t/20) for t in range(1, 20)]+[(.12, H)], 'Candy_Lilac', n=32, angle=50)
    bands(cone, lambda k: 'Candy_Butter' if int(k) % 2 else None, key=lambda p: p.center.z/H*20/2.5)
    P.append(cone)
    rnd = random.Random(3)
    for i in range(22):
        t = rnd.uniform(.1, .85); a = rnd.uniform(0, TAU); rr = R*(1-t)+.03; P.append(cap(.28*(1-t*.5), 'Candy_Pink', Vector((rr*math.cos(a), rr*math.sin(a), H*t)), Vector((math.cos(a), math.sin(a), R/H)).normalized(), h=.06, n=10))
    P.append(torus('brim', R+.12, .26, 'Fabric_Pink', (0, 0, .12), n=36, k=8))
    P.append(ico('pom', .85, 'Fabric_Pink', (0, 0, H+.55), 2, jitter=.09, seed=5))
    P.append(tube('elastic', [(R*.95, 0, .1), (R*1.4, -1.0, -.6), (R*1.1, -2.5, -.8), (0, -2.9, -.6), (-R*1.0, -1.6, .0)], .07, 'Rope', n=6, smooth_pts=4))
    place(P, rot=(0, 104, 25)); return P
def prop_gift():
    """Huge half-buried present with a ribbon cross and a big bow."""
    P = []; g = 5.2
    P += [box('gb', (g, g, g*.86), 'Bubblegum', (0, 0, g*.43), bv=.25, seg=3), box('gl', (g*1.06, g*1.06, g*.2), 'Bubblegum', (0, 0, g*.83), bv=.18, seg=3)]
    for rz in (0, 90): P.append(box('rib', (g*1.08, g*.17, g*.95), 'Butter', (0, 0, g*.465), (0, 0, rz), bv=.08, seg=2))
    rnd = random.Random(8)
    for side in range(4):
        for k in range(5):
            u, w = rnd.uniform(-.38, .38)*g, rnd.uniform(.15, .7)*g; a = side*90; k %= 3
            if abs(u) < .14*g: u += .2*g
            o = cap(.5, ('Candy_Butter', 'Candy_Mint', 'Sky')[k], Vector((0, 0, 0)), Vector((0, -1, 0)), h=.06, n=12); xform(o, (u, -g/2-.005, w)); xform(o, rot=(0, 0, a)); P.append(o)
    P += bow(3.0, 'Butter', (0, 0, g*.93))
    place(P, rot=(16, -10, 25)); return P
def prop_arch():
    """Bunting garland between two candy-striped poles, plus a streamer swag."""
    P = []; W = 9.0; Hp = 6.5
    for s in (-1, 1):
        po = cyl('pole', .2, Hp+2, 'White', (s*W/2, 0, Hp/2-1), n=12, bv=.04); bands(po, lambda q: 'Candy_Pink' if int((q+1)*1.6) % 2 else None); P.append(po)
        P.append(ico('ptop', .42, 'Gold', (s*W/2, 0, Hp-.95+.45), 2))
        P.append(cyl('pbase', .55, .5, 'Butter', (s*W/2, 0, .1), n=16, bv=.08))
        P.append(streamer([(s*W/2+.3, 0, Hp-1.4), (s*W/2+.1, .35, Hp-2.6), (s*W/2-.3, 0, Hp-3.8), (s*W/2, -.35, Hp-5.0), (s*W/2+.3, 0, 0)], .25, 'Candy_Mint' if s < 0 else 'Candy_Lilac', 3))
    mats = ['Fabric_Pink', 'Felt_Butter', 'Candy_Mint', 'Candy_Lilac', 'Sky', 'Coral']
    for row, (sag, z0) in enumerate(((1.6, Hp-1.15), (2.3, Hp-1.55))):
        pts = [Vector((-W/2+W*i/24, 0, z0-sag*(1-(2*i/24-1)**2))) for i in range(25)]
        P.append(tube('rope', pts, .04, 'Rope', n=5))
        for i in range(1, 12):
            p = pts[i*2]; t = (pts[i*2+1]-pts[i*2-1]).normalized(); o = prism('flag', [(-.42, 0), (.42, 0), (0, -.9)], .04, mats[(i+row*3) % 6], bv=0)
            ang = math.degrees(math.atan2(t.z, t.x)); xform(o, rot=(0, -ang, 0)); xform(o, p+Vector((0, row*.02, 0))); P.append(o)
    return P
def prop_disco():
    """Giant mirror-ball boulder sunk in the ground with its hanging loop."""
    P = [disco(3.2, (0, 0, 0), 28, 18, inset=.10, seed=11)]
    P.append(lathe('capm', [(0, 3.1), (.9, 3.08), (.95, 3.35), (.6, 3.5), (0, 3.52)], 'Chrome', n=20, angle=40))
    P.append(torus('loop', .55, .14, 'Chrome', (0, 0, 4.0), (90, 0, 0), n=24, k=8))
    place(P, rot=(18, 12, 0)); place(P, (0, 0, 1.6)); return P
def prop_horn():
    """Giant party blower: striped paper horn with a fringed bell, a mouthpiece and a curled blowout."""
    P = []; L = 7.5
    horn = lathe('horn', [(0, 0), (.3, 0), (.32, .4)]+[(.32+1.5*(t/24)**2.2, .4+(L-.4)*t/24) for t in range(1, 25)]+[(1.75, L+.05), (1.6, L+.08), (1.3, L-.2)], 'Sky', n=28, angle=50)
    bands(horn, lambda k: 'Candy_Butter' if int(k) % 2 else None, key=lambda p: (p.center.z*1.3) % 2)
    P.append(horn)
    P += fringe(1.78, 1.95, .7, 'Fabric_Pink', (0, 0, L-.15), (0, 0, 1), 20, 1)
    P.append(lathe('mouth', [(0, -.6), (.36, -.6), (.42, -.4), (.36, .1), (0, .1)], 'Gold', n=16, angle=40))
    pts = [Vector((r*math.cos(a), 0, r*math.sin(a))) for a, r in [(i*.36, .18+.075*i*.36) for i in range(42)]][::-1]
    place(P, rot=(0, 90, 0)); place(P, (-L*.45, 0, 0))     # lie along +X, bell at +X
    pts = [Vector((-L*.45-.6-1.6*i/6, 0, 0)) for i in range(7)]
    c0 = pts[-1]+Vector((0, 0, .9))
    for i in range(1, 34):
        a = -math.pi/2-i*.32; r = .9*(1-i/40); pts.append(c0+Vector((math.cos(a)*r, 0, math.sin(a)*r)))
    blow = strap('blow', pts, .7, .05, 'Candy_Pink', side=(0, 1, 0)); P.append(blow)
    place(P, scale=(1.05, 1.05, 1.05)); place(P, (0, 0, 1.1)); place(P, rot=(8, -6, 20)); return P
for nm, fn, d, cz in (('Prop_Cake', prop_cake, 1.5, 1.8), ('Prop_Hat', prop_hat, 1.3, 1.4), ('Prop_Gift', prop_gift, 1.6, 2.0), ('Prop_Arch', prop_arch, 1.5, 3.0), ('Prop_Disco', prop_disco, 1.5, 1.8), ('Prop_Horn', prop_horn, 1.0, 1.4)):
    if want(nm):
        P = list(flatten([fn()])); settle(P, d); objs = pack({nm: P}, wn=False); bake_ao(objs, .7, ground=0); ship(nm, objs, 'World'); print('TRIS', nm, tris(objs))
        shots(nm, objs, [((8.5, -12.5, 6.0), (0, 0, cz), 35)], fr=40); remove(objs)

# ================= Bloom flowers and tuft =================
def leafpair(h=.12, m='Leaf', s=1.6):
    P = []
    for k, a in ((1, 20), (-1, 200)):
        o = mesh('leaf', [(0, 0, 0), (.06*s, -.045*s, .025*s), (.16*s, 0, .05*s), (.06*s, .045*s, .025*s), (.07*s, 0, .04*s)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 3, 2, 1)], m, 60)
        xform(o, (0, 0, h*(.6 if k > 0 else 1)), (0, 0, a)); P.append(o)
    return P
def stem(h, m='Leaf', r=.018, bend=.03):
    return tube('stem', [(0, 0, -.05), (bend*.5, 0, h*.5), (bend, 0, h)], r, m, n=4)
def flower1():   # daisy
    h = .3; P = [stem(h)]+leafpair(.1)
    for i in range(9):
        o = mesh('pt', [(0, 0, 0), (.07, -.034, .006), (.17, 0, .012), (.07, .034, .006), (.08, 0, -.012)], [(0, 1, 2, 3), (0, 3, 4), (3, 2, 4), (2, 1, 4), (1, 0, 4)], 'Petal_Pink', 60)
        xform(o, (.03, 0, 0), (0, -12, 360*i/9)); xform(o, (.03, 0, h)); P.append(o)
    P.append(lathe('ctr', [(0, -.015), (.06, -.01), (.055, .025), (0, .04)], 'Butter', n=8, angle=70, loc=(.03, 0, h)))
    return P
def flower2():   # tulip
    h = .26; P = [stem(h, bend=.02)]+leafpair(.08, s=2.0)
    cup = lathe('tul', [(0, -.01), (.07, 0), (.105, .07), (.1, .14), (.085, .18)], 'Petal_Lilac', n=6, angle=40); xform(cup, (.02, 0, h))
    for v in cup.data.vertices:
        if v.co.z > h+.17: a = math.atan2(v.co.y, v.co.x-.02); v.co.z += .045*(.5+.5*math.cos(3*a))
    P.append(cup); P.append(lathe('tin', [(.08, .17), (.055, .07), (0, .05)], 'Petal_Pink', n=6, angle=40, loc=(.02, 0, h)))
    return P
def flower3():   # puffball
    h = .36; P = [stem(h, bend=.04)]+leafpair(.11)
    P.append(ico('puff', .12, 'Petal_Sky', (.04, 0, h+.09), 2, jitter=.09, seed=3)); P.append(lathe('cal', [(0, 0), (.04, .01), (0, .03)], 'Leaf_Dark', n=5, loc=(.04, 0, h-.01)))
    return P
def flower4():   # star flower
    h = .24; P = [stem(h, bend=.02)]+leafpair(.07)
    st = prism('star', star(.15, .065, 5), .03, 'Petal_Butter', bv=.01, seg=1); xform(st, rot=(90, 0, 0)); xform(st, rot=(-8, 0, 0)); xform(st, (.02, 0, h+.01)); P.append(st)
    P.append(lathe('ctr', [(0, -.01), (.045, 0), (0, .03)], 'Coral', n=6, angle=70, loc=(.02, 0, h+.028), rot=(-8, 0, 0)))
    return P
def tuft():
    P = []; r = random.Random(9)
    for i in range(7):
        a = TAU*i/7+r.uniform(-.3, .3); h = r.uniform(.18, .32); lean = r.uniform(.05, .12); w = .03
        x, y = math.cos(a)*.035, math.sin(a)*.035; tx, ty = -math.sin(a)*w, math.cos(a)*w
        tip = (x+math.cos(a)*lean, y+math.sin(a)*lean, h); m = 'Turf' if i % 2 else 'Leaf'
        o = mesh('bl', [(x-tx, y-ty, -.02), (x+tx, y+ty, -.02), tip, (x+math.cos(a)*.012, y+math.sin(a)*.012, h*.35)], [(0, 1, 2), (1, 0, 3), (0, 2, 3), (1, 3, 2)], m, 80)
        P.append(o)
    return P
FL = []
for nm, fn in (('Flower_1', flower1), ('Flower_2', flower2), ('Flower_3', flower3), ('Flower_4', flower4), ('Tuft', tuft)):
    if want(nm):
        objs = pack({nm: fn()}, wn=False); bake_ao(objs, .05, ground=0, strength=.6); ship(nm, objs, 'World'); print('TRIS', nm, tris(objs)); FL.append(objs[0])
if FL:
    for i, o in enumerate(FL): o.location = ((i-(len(FL)-1)/2)*.42, 0, 0)
    bpy.context.view_layer.update(); shots('Flowers', FL, [((.9, -2.3, 1.3), (0, 0, .15), 50), ((.55, -1.1, .9), (.63, 0, .12), 85)], fr=4)
    for o in FL: o.location = (0, 0, 0)
    remove(FL)
if not ONLY: contact(f'{PREV}/world.png', 4)
