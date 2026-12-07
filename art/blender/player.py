"""Glitterbug player group: first-person arms, the eight cleaning tools, the glitter jar, and first-person check renders.
Run: blender -b --factory-startup -P art/blender/player.py   (ONLY=Arms,PushBroom,... to do some; ONLY=contact tiles the sheet)
Tool convention: origin = right-hand grip, handle axis +Z, working head at -Z facing -Y, empties GripL and Head."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('GB_PREVIEW', os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'previews', 'player')))
from kit import *
import kit, shutil
os.makedirs(OUT, exist_ok=True)
random.seed(7)

# ---------------------------------------------------------------- helpers
_ktext = text
def text(*a, **k):
    """kit.text without the back faces (letters always sit on something)."""
    o = _ktext(*a, **k); bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y > .7], context='FACES'); bm.to_mesh(o.data); bm.free(); return o
def V(*a): return Vector(a if len(a) == 3 else a[0])
def cylz(name, r, z0, z1, m, n=24, bv=.003, seg=2, x=0, y=0, r2=None, step=.06):
    """Cylinder along Z with edge loops every few cm, so baked AO doesn't smear from buried ends."""
    o = cyl(name, r, z1-z0, m, (x, y, (z0+z1)/2), n=n, bv=bv, seg=seg, r2=r2); k = int((z1-z0)/step)
    if k > 1: cuts(o, z=[z0+(z1-z0)*i/k for i in range(1, k)])
    return o

def empty(name, loc):
    o = bpy.data.objects.new(name, None); o.empty_display_size = .04; o.empty_display_type = 'ARROWS'; bpy.context.scene.collection.objects.link(o); o.location = loc; return o
def grip(name, z0, z1, r, m, ribs=None, n=16):
    """Ribbed rubber grip sleeve along Z with soft rounded ends."""
    L = z1-z0; k = ribs or max(4, int(L/.011)); P = [(r*.82, z0), (r*.98, z0+.004)]
    for i in range(k+1):
        z = z0+.008+(L-.016)*i/k; P.append((r*(1.0 if i % 2 == 0 else .93), z))
    P += [(r*.98, z1-.004), (r*.82, z1)]
    return lathe(name, P, m, n=n, angle=50)
def tuft(r, L, m, n=5, flare=1.15, lean=(0, 0), tipr=.6):
    """A dense soft bundle of bristles hanging from z=0 down to z=-L: fluted sides, flared, domed tip. n=4 is the cheap version."""
    V_, F_ = [], []; k = 2*n; lx, ly = lean
    rings = ((0, .80), (.30, .95), (.80, flare), (.95, flare*.86)) if n > 4 else ((0, .84), (.78, flare), (.95, flare*.86))
    for t, s in rings:
        for i in range(k):
            a = TAU*i/k+(TAU/k/2 if t > .5 else 0); rr = r*s*(1 if i % 2 == 0 else .80)
            V_.append((rr*math.cos(a)+lx*t*L, rr*math.sin(a)+ly*t*L, -t*L))
    tip = len(V_); V_.append((lx*L, ly*L, -L-r*tipr*.25))
    for j in range(len(rings)-1):
        for i in range(k): a, b = j*k+i, j*k+(i+1) % k; F_.append((a, b, b+k, a+k))
    b0 = (len(rings)-1)*k
    for i in range(k): F_.append((b0+i, b0+(i+1) % k, tip))
    return mesh('tuft', V_, F_, m, 70)
def bristles(w, d, L, cols, rows, mats, r=None, splay=.10, jitter=.06, z=0, y0=0, row_mats=None, seed=1, n=5):
    """Grid of tufts filling x in [-w/2, w/2], y in [y0-d/2, y0+d/2], roots at z, tips at z-L. Outer columns splay a little."""
    rnd = random.Random(seed); P = []; r = r or min(w/cols, d/max(1, rows))*.62
    for j in range(rows):
        yy = y0+(0 if rows == 1 else -d/2+d*j/(rows-1)); stag = (.5 if j % 2 else 0)
        nc = cols - (1 if j % 2 else 0)
        for i in range(nc):
            x = -w/2+r+(w-2*r)*((i+stag)/(cols-1))
            e = x/(w/2); m = (row_mats[j] if row_mats else mats[(i+j) % len(mats)])
            o = tuft(r, L*(1+rnd.uniform(-jitter, jitter)*.4), m, n=n, lean=(e*splay*(abs(e)**2), (yy-y0)/max(d, 1e-3)*splay*.8+rnd.uniform(-.02, .02)))
            xform(o, (x, yy, z)); P.append(o)
    return P

def label_plate(txt, w, h, m_plate, m_text, depth=.004, th=None, r=None):
    """Rounded plate with raised letters, facing -Y, centred at origin."""
    P = [prism('plate', rrect(w, h, r or h*.4, 6), depth, m_plate, bv=depth*.45, seg=2)]
    t = text(txt, th or h*.5, depth*.8, m_text, res=1); xform(t, (0, -depth*.55, -h*.02)); P.append(t); return P
def sparkle(r, m, depth=.004, k=4):
    """TidyCorp mark: a four-point sparkle, facing -Y."""
    pts = []
    for i in range(k*2):
        a = 90+180*i/k; rr = r if i % 2 == 0 else r*.32
        pts.append(polar(rr, a))
    return prism('spk', pts, depth, m, bv=depth*.3, seg=1)
def face_up_for_player(objs):
    """Front-facing (-Y) decoration -> lying on top (+Z), readable by a player standing at +Y looking at -Y."""
    for o in objs: xform(o, rot=(0, 0, 180)); xform(o, rot=(90, 0, 0))
    return objs
def ends_round(name, r, z, m, up=True, n=24):
    s = 1 if up else -1; P = [(r, 0), (r*.99, s*r*.25), (r*.90, s*r*.55), (r*.62, s*r*.85), (0, s*r*.95)]
    return lathe(name, P if up else P[::-1][:0]+P, m, loc=(0, 0, z), n=n, angle=60)
def cap_end(name, r, z, m, h=.03, up=True, n=24, loop=False):
    """Rounded handle end cap."""
    if up: P = [(0, z-.002), (r*1.06, z-.002), (r*1.1, z+h*.4), (r*1.0, z+h*.75), (r*.7, z+h*.97), (0, z+h)]
    else: P = [(0, z-h), (r*.7, z-h*.97), (r*1.0, z-h*.75), (r*1.1, z-h*.4), (r*1.06, z+.002), (0, z+.002)]
    return lathe(name, P, m, n=n, angle=60)
def finish(name, parts, head, gripl, sub='Player', extra=None):
    o = pack({name: parts})[0]
    bake_ao([o], dist=.12, rays=36)
    E = [empty('GripL', gripl), empty('Head', head)]
    objs = [o]+E+(extra or [])
    if DRAFT: print('DRAFT', name, tris([o]))
    else: ship(name, objs, sub)
    return o, E
def frame3(z, hint):
    """Rotation whose Z is z and whose Y is as close to hint as possible."""
    z = Vector(z).normalized(); y = Vector(hint)-z*Vector(hint).dot(z); y.normalize(); x = y.cross(z); return Matrix((x, y, z)).transposed()
def bbox(objs):
    P = [o.matrix_world @ Vector(c) for o in objs if o.type == 'MESH' for c in o.bound_box]
    lo = Vector((min(p.x for p in P), min(p.y for p in P), min(p.z for p in P))); hi = Vector((max(p.x for p in P), max(p.y for p in P), max(p.z for p in P))); return lo, hi
def keep(path, name):
    """Keep a copy of a hero shot for the contact sheet."""
    shutil.copy(path, f'{OUT}/hero_{name}.png')

# ---------------------------------------------------------------- arms
def build_fist(sx=1.0):
    """Chunky cartoon glove fist around a 3.2 cm pole on Z. Right hand: back of hand to -X, forearm to +Y, thumb on top (+Z)."""
    E = []; R = .029
    def P(a, rr, z): return (sx*rr*math.cos(rad(a)), rr*math.sin(rad(a)), z)
    # four fat fingers wrapping the pole from the knuckles (front-outer) round the front and inner side to the palm
    for z, r, a1 in ((.034, .0140, 405), (.008, .0146, 410), (-.018, .0141, 408), (-.042, .0126, 400)):
        angs = [222, 255, 290, 330, 368, a1]
        rad_ = [R+.004, R+.001, R, R, R-.001, R-.006]
        pts = [P(a, rr, z) for a, rr in zip(angs, rad_)]
        for a, b in zip(pts, pts[1:]): E.append(('cap', a, b, r, r*.98))
    # back of the hand and palm
    E.append(('ell', (sx*-.026, .022, -.004), (.024, .040, .050), (0, 0, sx*-8)))
    E.append(('ell', (sx*.004, .036, -.002), (.026, .020, .046)))
    # knuckle ridge
    E.append(('cap', P(232, R-.002, .036), P(232, R-.002, -.040), .0125, .011))
    # thumb over the top of the index finger
    E.append(('cap', (sx*.016, .046, .030), (sx*.034, .016, .050), .0155, .0145))
    E.append(('cap', (sx*.034, .016, .050), (sx*.026, -.016, .052), .0145, .0135))
    E.append(('cap', (sx*.026, -.016, .052), (sx*.008, -.032, .049), .0135, .0128))
    # wrist
    E.append(('cap', (sx*-.014, .050, -.004), (sx*-.012, .098, -.012), .038, .039))
    o = blob('fist', E, 'Glove', res=.0036, sm=12)
    if tris([o]) > 2300: d = o.modifiers.new("d", "DECIMATE"); d.ratio = 2300/tris([o]); apply_mods(o); smooth(o, 180)
    return o
ARM_W = Vector((-.012, .090, -.011))           # wrist centre (right hand)
ARM_D = Vector((0, 1, -.17)).normalized()      # forearm direction: back towards the elbow, slightly down
def build_arm(side='R'):
    sx = 1.0 if side == 'R' else -1.0
    W = ARM_W.copy(); W.x *= sx; d = ARM_D.copy()
    P = [build_fist(sx)]
    # flared gauntlet cuff with a rolled lip
    cuff = lathe('cuff', [(.036, -.012), (.0375, .010), (.041, .030), (.047, .048), (.0535, .062), (.0575, .071), (.0565, .079), (.0525, .083), (.049, .080), (.047, .070)], 'Glove', n=32, angle=50)
    aim(cuff, W, d); P.append(cuff)
    # sleeve hem stripe and the sleeve
    hem = lathe('hem', [(.0455, .060), (.0495, .066), (.0515, .078), (.0515, .098), (.0490, .108), (.0470, .112)], 'SuitDark', n=32, angle=50)
    aim(hem, W, d); P.append(hem)
    prof = [(.046, .105), (.0500, .125), (.0525, .150), (.0545, .185), (.0525, .200), (.0560, .225), (.0585, .270), (.0575, .290), (.0600, .315), (.0612, .360), (.0605, .410), (.0585, .425), (.0400, .432), (0, .433)]
    sl = lathe('sleeve', prof, 'Suit', n=32, angle=60); aim(sl, W, d); P.append(sl)
    if side == 'R':
        # TidyCorp badge on the upper outer side of the right sleeve
        n = Vector((-.62, 0, .78)).normalized(); n = (n-d*n.dot(d)).normalized(); c = W+d*.30+n*.0605
        b = lathe('badge', [(0, -.004), (.019, -.004), (.0205, .001), (.0185, .0035), (0, .0042)], 'SuitDark', n=20, angle=40)
        s = sparkle(.0145, 'Glow_Mint', .004); xform(s, rot=(-90, 0, 0)); xform(s, (0, 0, .0045))
        ring = torus('br', .0175, .0016, 'Glow_Mint', loc=(0, 0, .0035), n=24, k=6)
        for q in (b, s, ring): aim(q, c, n, roll=0)
        P += [b, s, ring]
    return P
def make_arms():
    R = pack({'ArmR': build_arm('R')})[0]; L = pack({'ArmL': build_arm('L')})[0]
    bake_ao([R], dist=.08, rays=36); bake_ao([L], dist=.08, rays=36)
    return R, L

# ---------------------------------------------------------------- first-person check
EYE = Vector((0, 0, 1.6))
def fp_render(name, tool, empties, R, L, mode='pole', two=True, H=(-.24, -1.15, 0), G0=(-.24, -.42, .86), pitch=-24, zdir=None, yhint=None):
    """Camera at the eye looking -Y (75 deg vertical FOV); right of the player is -X. Poses the tool and the arms at its grips."""
    head = next(e for e in empties if e.name.startswith('Head')).location.copy(); gl = next(e for e in empties if e.name.startswith('GripL')).location.copy()
    if mode == 'pole':
        z = (Vector(G0)-Vector(H)).normalized(); x = Vector((1, 0, 0)); x = (x-z*x.dot(z)).normalized(); y = z.cross(x); M3 = Matrix((x, y, z)).transposed()
        O = Vector(H)-M3 @ head
    else:
        M3 = frame3(zdir, yhint); O = Vector(G0)
    M = Matrix.Translation(O) @ M3.to_4x4()
    saved = {o: o.matrix_world.copy() for o in [tool, R, L]}
    tool.matrix_world = M
    elbowR = EYE+Vector((-.30, .12, -.70)); elbowL = EYE+Vector((.26, .14, -.72))
    zt = M3 @ Vector((0, 0, 1))
    R.matrix_world = Matrix.Translation(O) @ frame3(zt, elbowR-O).to_4x4(); R.hide_render = False
    if two:
        GL = M @ gl; L.matrix_world = Matrix.Translation(GL) @ frame3(zt, elbowL-GL).to_4x4(); L.hide_render = False
    else: L.hide_render = True
    fl = box('floor', (300, 300, .02), 'Turf', (0, 0, -.01), bv=0)
    look = EYE+Vector((0, -1, math.tan(rad(pitch))))
    shoot(f'{OUT}/fp_{name}.png', tuple(EYE), tuple(look), size=(1280, 720), fov=75)
    bpy.data.objects.remove(fl)
    for o, m in saved.items(): o.matrix_world = m
    R.hide_render = L.hide_render = True

def views(name, objs, lo, hi, extra=()):
    """Studio sheet: 3/4 front, 3/4 back from above (what the player sees), plus extra (cam, look, lens)."""
    c = (lo+hi)/2; s = max((hi-lo).length, .2)
    V_ = [((c.x+s*.75, c.y-s*1.35, c.z+s*.40), tuple(c), 50), ((c.x-s*.85, c.y+s*1.15, c.z+s*.75), tuple(c), 50)]+list(extra)
    sheet(f'{name}_views', V_, size=(800, 700))
    shoot(f'{OUT}/hero_{name}.png', V_[0][0], V_[0][1], 38, (640, 560))

# ---------------------------------------------------------------- tools
ALPHA = 40   # pole tools: bristles point straight down when the pole leans back 40 deg

def tool_toothbrush():
    """Oversized novelty toothbrush, 0.55 m. Disposable grade."""
    P = []
    def hw(t): return .022+.008*math.sin(t*math.pi*.9)+(.010 if t > .55 else 0)*min(1, (t-.55)*8)
    path = [V(0, .004*math.sin(i/20*math.pi), -.33+.46*i/20) for i in range(21)]
    prof = [(math.cos(TAU*i/16)*1.0, math.sin(TAU*i/16)*.58) for i in range(16)]
    P.append(sweep('handle', path, prof, 'Sky', up=(0, -1, 0), side=(1, 0, 0), scale=lambda t: hw(t)+(.005 if t < .08 else 0)))
    c = cap_end('butt', .03, .128, 'Sky', h=.014); xform(c, scale=(1, .58, 1)); P.append(c)
    # rubber thumb grip inserts front and back
    for s in (1, -1):
        P.append(box('pad', (.036, .010, .11), 'Bubblegum', (0, s*.0145, .02), bv=.0045))
        for k in range(5): P.append(box('rib', (.028, .006, .006), 'Bubblegum', (0, s*.0195, -.02+k*.02), bv=.0028, seg=2))
    # white racing stripe down the back, with the joke printed on it
    P.append(box('stripe', (.016, .004, .17), 'White', (0, .0158, -.185), bv=.0018, seg=2))
    t = text('DISPOSABLE GRADE', .0085, .0022, 'Coral', res=1); xform(t, rot=(0, -90, 0)); xform(t, rot=(0, 0, 180)); xform(t, (0, .0182, -.185)); P.append(t)
    # head plate (oval) with bristle tufts facing -Y
    hp = lathe('headp', [(0, -.010), (.050, -.010), (.058, -.004), (.060, .003), (.058, .011), (.050, .017), (0, .017)], 'Sky', n=32, angle=50)
    xform(hp, rot=(90, 0, 0), scale=(1, 1, 1.25)); xform(hp, (0, 0, -.385)); P.append(hp)
    rnd = random.Random(3)
    for j in range(8):
        z = -.329-j*.0160
        for i in range(6 if j % 2 else 7):
            x = -.048+.016*i+(.008 if j % 2 else 0)
            if (x/.058)**2+((z+.385)/.075)**2 > 1.0: continue
            m = 'Bristle_Pink' if 2 <= j <= 5 and abs(x) < .03 else 'Bristle'
            o = tuft(.0098, .046+(.006 if m == 'Bristle_Pink' else 0)+rnd.uniform(0, .003), m, flare=1.12, lean=(x*.4, 0))
            xform(o, rot=(-90, 0, 0)); xform(o, (x, -.008, z)); P.append(o)
    return P, (0, -.008-.052, -.385), (0, 0, 0)

def tool_scrubber():
    """Scrubbing brush, 0.22 m, knob handle."""
    P = []; w, d = .22, .11
    body = prism('body', rrect(w, d, .05, 8), .045, 'Peach', bv=.014, seg=3); xform(body, rot=(90, 0, 0)); xform(body, (0, 0, -.098)); cuts(body, x=[-.06, 0, .06]); P.append(body)
    ol = rrect(w+.008, d+.008, .054, 8); P.append(sweep('bump', [(x, y, -.112) for x, y in ol], [(math.cos(TAU*i/10)*.0075, math.sin(TAU*i/10)*.0075) for i in range(10)], 'Lilac', closed=True, up=(0, 0, 1)))
    dome = lathe('dome', [(0, -.076), (.022, -.076), (.045, -.076), (.044, -.070), (.036, -.062), (.018, -.0595), (0, -.059)], 'Peach', n=32); xform(dome, scale=(2.1, 1.05, 1)); P.append(dome)
    P.append(lathe('post', [(.026, -.082), (.024, -.066), (.016, -.050), (.0145, -.036), (.017, -.026), (0, -.024)], 'Lilac', n=24))
    P.append(lathe('knob', [(0, -.031), (.014, -.0305), (.024, -.027), (.030, -.019), (.0335, -.006), (.0335, .006), (.031, .017), (.026, .025), (.018, .031), (.009, .034), (0, .035)], 'Mint', n=32, angle=70))
    P.append(torus('kring', .031, .0035, 'Chrome', loc=(0, 0, -.017), n=24, k=6))
    for s in (-1, 1):
        sp = sparkle(.016, 'Butter', .003); xform(sp, rot=(-90, 0, 0)); xform(sp, (s*.072, 0, -.0745)); P.append(sp)
    P += bristles(w-.016, d-.024, .042, 12, 4, ['Bristle', 'Bristle_Pink'], r=.0108, splay=.18, z=-.118, seed=2, n=4)
    return P, (0, 0, -.118-.044), (0, 0, 0)

def tool_handbroom():
    """Whisk broom: short handle, fanned bristle bundles bound with stitched bands, 0.35 m wide."""
    P = []; zt, zn, zb = .12, -.17, -.47
    P.append(cap_end('butt', .019, zt, 'Lilac', h=.024))
    P.append(cylz('handle', .017, zn+.03, zt, 'Lilac', n=24))
    P.append(grip('grip', -.07, .08, .0192, 'Bubblegum'))
    P.append(torus('loop', .016, .0035, 'Chrome', loc=(0, 0, zt+.032), rot=(0, 90, 0), n=18, k=6))
    P.append(lathe('ferrule', [(.017, zn+.045), (.021, zn+.04), (.023, zn+.02), (.026, zn), (.030, zn-.010), (.026, zn-.016), (0, zn-.016)], 'Butter', n=24))
    P.append(torus('fring', .0235, .003, 'Chrome', loc=(0, 0, zn+.03), n=24, k=6))
    rnd = random.Random(5); N = 13
    for layer, ly in ((0, -.011), (1, .011)):
        for i in range(N - layer):
            u = (i+.5*layer)/(N-1)-.5; xt = u*.06; xb = u*(.35-.030); yb = ly*1.35
            m = 'Bristle' if (i+layer) % 3 else 'Felt_Butter'
            pts = curve([V(xt, ly*.6, zn-.005), V(xt*.5+xb*.5, ly, (zn+zb)/2), V(xb, yb, zb+.016)], 3)
            r0, r1 = .0105, .0150
            P.append(tube('bundle', pts, r0, m, n=8, radii=[r0+(r1-r0)*k/(len(pts)-1) for k in range(len(pts))]))
            tp = tuft(r1*.97, .022+rnd.uniform(0, .004), m, n=4, flare=1.08, tipr=1.2); xform(tp, (xb, yb, zb+.018)); P.append(tp)
    for zz, m in ((zn-.050, 'Bubblegum'), (zn-.105, 'Lilac')):
        t = (zz-zn)/(zb-zn); half = .03+.13*t+.004; th = .0215+.006*t
        pts = [(-half+2*half*k/6, 0, zz) for k in range(7)]
        P.append(strap('band', [(x, -th, z) for x, _, z in pts], .020, .005, m, up=(0, 1, 0)))
        P.append(strap('band', [(x, th, z) for x, _, z in pts], .020, .005, m, up=(0, -1, 0)))
        for s in (-1, 1): P.append(box('bend', (.008, 2*th+.005, .020), m, (s*half, 0, zz), bv=.0035, seg=2))
        P += stitches([(x, -th-.0028, z) for x, _, z in pts], 7, 'White', l=.008, r=.0014, up=(0, -1, 0))
    return P, (0, 0, zb-.012), (0, 0, 0)

def push_head_frame(objs, zb):
    objs = list(flatten(objs))
    for o in objs: xform(o, (0, 0, zb), (ALPHA, 0, 0))
    return objs
def pole_tool(name, w, cfg):
    """Shared push-broom skeleton. cfg: head builder returning (parts, contact z in head frame)."""
    P = []; zb_guess = -.935
    hp, cz = cfg['head']()                       # head frame: block top at 0, bristle tips at cz (negative)
    # place so the contact strip centre sits 1.05 m below the right grip
    zb = -1.05 - cz*math.cos(rad(ALPHA)); hy = -cz*math.sin(rad(ALPHA))
    P += push_head_frame(hp, zb)
    top = .36
    P += cfg['pole'](zb, top)
    head = (0, hy, -1.05)
    return P, head, (0, 0, .30)
def std_pole(m_pole, m_grip, m_cap, m_ferrule='Chrome', r=.016, deluxe=False):
    def f(zb, top):
        P = [cylz('pole', r, zb+.02, top-.01, m_pole, n=18, bv=.002, step=.08)]
        P.append(grip('gripR', -.075, .075, r*1.16, m_grip)); P.append(grip('gripL', .225, .335, r*1.16, m_grip))
        P.append(cap_end('cap', r*1.1, top-.012, m_cap, h=.03))
        P.append(torus('hang', .0125, .0032, 'Chrome', loc=(0, 0, top+.03), rot=(0, 90, 0), n=20, k=8))
        P.append(lathe('ferr', [(r*1.05, zb+.20), (r*1.25, zb+.19), (r*1.3, zb+.13), (r*1.3, zb+.06), (r*1.55, zb+.03), (r*1.7, zb), (0, zb)], m_ferrule, n=24))
        return P
    return f

def braces(zb, w, z_on_pole=.24, m='Chrome', r=.0055, y=.0):
    """Two diagonal braces from the pole to the head top (built in tool space after the head is placed)."""
    P = []; Rm = Euler((rad(ALPHA), 0, 0)).to_matrix()
    for s in (-1, 1):
        a = Vector((0, 0, zb+z_on_pole)); b = Vector((0, 0, zb))+Rm @ Vector((s*w, y, -.004))
        P.append(tube('brace', [a, a.lerp(b, .5), b], r, m, n=10))
        P.append(lathe('bolt', [(0, -.004), (r*2.2, -.004), (r*2.3, .002), (r*1.6, .006), (0, .007)], m, n=10, loc=(0, 0, 0)))
        aim(P[-1], b, Rm @ Vector((0, 0, 1)))
    P.append(lathe('clamp', [(.019, zb+z_on_pole-.016), (.0215, zb+z_on_pole-.012), (.0215, zb+z_on_pole+.012), (.019, zb+z_on_pole+.016), (.016, zb+z_on_pole+.016)], m, n=24))
    return P

def tool_pushbroom():
    w = .70
    def head():
        P = []; hb = .062; L = .085
        P.append(lbox('block', (w, .080, hb), 'Butter', (0, 0, -hb/2), bv=.02, seg=3))
        P.append(lbox('trim', (w+.004, .084, .012), 'Sky', (0, 0, -hb+.010), bv=.005, seg=2, step=.12))
        lab = label_plate('TIDYCORP', .20, .042, 'Cream', 'SkyDark', depth=.005); face_up_for_player(lab); [xform(o, (0, 0, .0005)) for o in lab]; P += lab
        for s in (-1, 1):
            sp = sparkle(.016, 'Sky', .004); face_up_for_player([sp]); xform(sp, (s*.15, 0, .0015)); P.append(sp)
        P += bristles(w-.006, .052, L, 22, 3, ['Bristle'], r=.0165, splay=.10, z=-hb+.006, seed=4, n=4)
        return P, -hb-L+.004
    P, H, G = pole_tool('PushBroom', w, {'head': head, 'pole': std_pole('Sky', 'Bubblegum', 'Bubblegum')})
    zb = -1.05+(.062+.085-.004)*math.cos(rad(ALPHA)); P += braces(zb, .20, .22)
    return P, H, G

def tool_widebroom():
    w = 1.10
    def head():
        P = []; hb = .070; L = .090
        P.append(lbox('block', (w, .110, hb), 'Lilac', (0, 0, -hb/2), bv=.024, seg=3))
        P.append(lbox('ridge', (w-.12, .050, .024), 'Cream', (0, .008, .006), bv=.011, seg=3, step=.12))
        P.append(lbox('bump', (w+.012, .020, .030), 'Mint', (0, -.058, -hb*.55), bv=.0095, seg=3, step=.12))
        for s in (-1, 1):
            P.append(box('corner', (.030, .118, hb+.012), 'Mint', (s*(w/2+.002), 0, -hb/2), bv=.013, seg=3))
            P.append(rivet(.008, (s*.40, .056, -.034), d=(0, 1, 0), m='Butter'))
        lab = label_plate('TIDYCORP  WIDE', .30, .040, 'Mint', 'Plum', depth=.005); face_up_for_player(lab); [xform(o, (0, .008, .0185)) for o in lab]; P += lab
        for s in (-1, 1):
            sp = sparkle(.017, 'Butter', .004); face_up_for_player([sp]); xform(sp, (s*.22, .008, .0195)); P.append(sp)
        # two rows: soft pink front row, cream back row
        P += bristles(w-.006, .0, L*.92, 30, 1, None, r=.0195, splay=.07, z=-hb+.006, y0=-.030, row_mats=['Bristle_Pink'], seed=6, n=4)
        P += bristles(w-.006, .0, L, 30, 1, None, r=.0195, splay=.07, z=-hb+.006, y0=.028, row_mats=['Bristle'], seed=7, n=4)
        P += bristles(w-.050, .0, L*.96, 29, 1, None, r=.0150, splay=.07, z=-hb+.006, y0=.000, row_mats=['Bristle'], seed=11, n=4)
        return P, -hb-L+.004
    P, H, G = pole_tool('WideBroom', w, {'head': head, 'pole': std_pole('Mint', 'Bubblegum', 'Lilac')})
    zb = -1.05+(.070+.090-.004)*math.cos(rad(ALPHA)); P += braces(zb, .30, .24)
    return P, H, G

def tool_megabroom():
    w = 1.60
    def head():
        P = []; hb = .080; L = .100
        P.append(lbox('block', (w, .120, hb), 'Butter', (0, 0, -hb/2), bv=.030, seg=3, step=.16))
        P.append(lbox('fair', (w-.20, .080, .050), 'Bubblegum', (0, .006, .006), bv=.024, seg=3, step=.2))
        P.append(lbox('trim', (w+.006, .126, .014), 'Bubblegum', (0, 0, -hb+.012), bv=.006, seg=2, step=.12))
        P.append(box('chrome', (w-.18, .006, .010), 'Chrome', (0, -.061, -.040), bv=.0028, seg=1))
        for s in (-1, 1):
            fin = prism('fin', [(0, 0), (.16, 0), (.20, .10), (.17, .17), (.09, .11), (0, .10)], .026, 'Bubblegum', bv=.011, seg=2)
            xform(fin, rot=(0, 0, 90)); xform(fin, (s*(w/2-.035), -.06, -.05)); P.append(fin)
            P.append(sphere('cap', .046, 'Butter', (s*(w/2+.008), 0, -hb/2), (.8, 1.45, 1.0), u=12, v=8))
            sk, lp = bulb(.014, (s*(w/2-.035), .03, .125), d=(0, 0, 1), m='Glow_Pink', sock='Chrome', n=12); P += [sk, lp]
        for i in range(12):
            x = -.66+1.32*i/11
            if abs(x) < .25: continue
            sk, lp = bulb(.013, (x, .006, .030), d=(0, 0, 1), m='Glow_Pink' if i % 2 else 'Glow_Butter', sock='Chrome', n=8); P += [sk, lp]
        lab = label_plate('SWOOSHMASTER 9000', .42, .050, 'Cream', 'Plum', depth=.006, th=.022); face_up_for_player(lab); [xform(o, (0, .010, .031)) for o in lab]; P += lab
        P += bristles(w-.006, .0, L*.94, 31, 1, None, r=.0250, splay=.07, z=-hb+.006, y0=-.040, row_mats=['Bristle_Pink'], seed=8, n=4)
        P += bristles(w-.006, .0, L, 31, 1, None, r=.0250, splay=.07, z=-hb+.006, y0=.000, row_mats=['Bristle'], seed=9, n=4)
        P += bristles(w-.006, .0, L*.94, 31, 1, None, r=.0250, splay=.07, z=-hb+.006, y0=.040, row_mats=['Bristle_Pink'], seed=10, n=4)
        return P, -hb-L+.004
    def pole(zb, top):
        r = .016; P = [cylz('pole', r, zb+.02, top-.01, 'ChromePink', n=16, bv=.002, step=.14)]
        P.append(grip('gripR', -.08, .08, r*1.2, 'Bubblegum')); P.append(grip('gripL', .22, .335, r*1.2, 'Bubblegum'))
        for z in (-.085, .085, .215): P.append(torus('ring', r*1.22, .0035, 'Butter', loc=(0, 0, z), n=16, k=4))
        zc = (zb+(-.1))/2
        P.append(lathe('collar', [(r, zc-.07), (.022, zc-.05), (.030, zc-.01), (.028, zc+.03), (.020, zc+.06), (r, zc+.075)], 'Butter', n=24))
        for k in range(3):
            fin = prism('cfin', [(0, -.06), (.042, -.075), (.036, -.025), (0, .035)], .007, 'Bubblegum', bv=.003, seg=2); xform(fin, (.024, 0, zc)); xform(fin, rot=(0, 0, 120*k+90)); P.append(fin)
        P.append(lathe('top', [(r*1.05, top-.03), (.022, top-.015), (.024, top+.005), (.016, top+.02), (0, top+.022)], 'Butter', n=24))
        sk, lp = bulb(.012, (0, 0, top+.02), d=(0, 0, 1), m='Glow_Pink', sock='Chrome', n=12); P += [sk, lp]
        P.append(lathe('ferr', [(r*1.05, zb+.22), (r*1.3, zb+.20), (r*1.35, zb+.07), (r*1.7, zb+.035), (r*1.9, zb), (0, zb)], 'Butter', n=24))
        return P
    P, H, G = pole_tool('MegaBroom', w, {'head': head, 'pole': pole})
    zb = -1.05+(.080+.100-.004)*math.cos(rad(ALPHA)); P += braces(zb, .42, .26, m='Chrome', r=.0065)
    return P, H, G

def tool_glittervac():
    """Space vacuum wand: pistol grip under a glitter canister, enamel wand, ribbed hose stub, 0.9 m nozzle."""
    P = []; w = .90
    gp = [(.019, -.075), (.0225, -.064)]
    for k in range(4): z = -.05+k*.03; gp += [(.0235, z), (.0205, z+.015)]
    gp += [(.022, .065), (.020, .075)]
    gr = lathe('pgrip', gp, 'Lilac', n=24, angle=60); xform(gr, scale=(1, 1.25, 1)); P.append(gr)
    P.append(tube('guard', curve([V(0, -.024, -.075), V(0, -.065, -.062), V(0, -.080, -.0), V(0, -.080, .06), V(0, -.07, .09)], 4), .0065, 'Butter', n=10))
    P.append(box('trigger', (.014, .024, .042), 'Bubblegum', (0, -.042, .03), rot=(-15, 0, 0), bv=.006))
    # pommel with a glow bulb on top of the grip
    P.append(lathe('pommel', [(.020, .072), (.026, .078), (.028, .090), (.022, .102), (0, .106)], 'Butter', n=24, angle=60))
    sk, lp = bulb(.010, (0, 0, .104), d=(0, 0, 1), m='Glow_Sky', sock='Chrome', n=12); P += [sk, lp]
    # glitter canister slung under the grip in front of the wand: a little rocket pointing at the nozzle
    zc, yc, rc = -.205, -.074, .058
    P.append(lathe('can', [(0, zc-.095), (.040, zc-.095), (.052, zc-.085), (rc, zc-.065), (rc, zc+.065), (.053, zc+.088), (.036, zc+.100), (0, zc+.103)], 'Cream', n=32, angle=50, loc=(0, yc, 0)))
    P.append(lathe('win', [(rc+.0005, zc-.050), (rc+.003, zc-.046), (rc+.003, zc+.046), (rc+.0005, zc+.050)], 'Glass', n=32, loc=(0, yc, 0)))
    P.append(lathe('gl', [(0, zc-.05), (rc-.004, zc-.05), (rc-.003, zc+.012), (rc-.02, zc+.022), (0, zc+.026)], 'Glitter', n=24, loc=(0, yc, 0)))
    for z in (zc-.058, zc+.058): P.append(torus('band', rc+.001, .006, 'Chrome', loc=(0, yc, z), n=24, k=4))
    P.append(torus('glow', rc-.004, .0055, 'Glow_Pink', loc=(0, yc, zc+.082), n=24, k=4))
    P.append(lathe('nose', [(0, -.080), (.010, -.078), (.026, -.066), (.042, -.040), (.052, -.015), (.054, 0)], 'Mint', n=32, loc=(0, yc, zc-.085)))
    sk, lp = bulb(.011, (0, yc, zc-.162), d=(0, 0, -1), m='Glow_Sky', sock='Chrome', n=12); P += [sk, lp]
    for k in range(3):
        fin = prism('fin', [(0, 0), (.05, .03), (.062, -.01), (.040, -.085), (0, -.07)], .010, 'Mint', bv=.004, seg=2); xform(fin, (rc-.010, 0, zc+.095)); xform(fin, rot=(0, 0, -90+120*k)); xform(fin, (0, yc, 0)); P.append(fin)
    sp = sparkle(.016, 'Bubblegum', .004); around(sp, rc+.002, 0, zc+.020); xform(sp, (0, yc, 0)); P.append(sp)
    P.append(box('bridge', (.030, .060, .034), 'Lilac', (0, -.040, zc+.112), bv=.012))
    P.append(box('bridge2', (.026, .050, .030), 'Lilac', (0, -.035, zc-.040), bv=.011))
    # wand
    zw = -.64
    P.append(cylz('wand', .0185, zw, -.07, 'Sky', n=24, bv=.002))
    P.append(grip('gripL', -.49, -.35, .0225, 'Bubblegum'))
    for z in (-.09, -.33, -.51, zw+.04): P.append(torus('wr', .020, .0042, 'Chrome', loc=(0, 0, z), n=16, k=4))
    P.append(torus('wg', .020, .0038, 'Glow_Sky', loc=(0, 0, -.56), n=18, k=6))
    P.append(lathe('cuffw', [(.019, zw+.03), (.026, zw+.02), (.028, zw-.01), (.019, zw-.02)], 'Lilac', n=24))
    # nozzle frame: tilted like the brooms so the mouth lies flat when the wand leans back 40 deg
    Rm = Euler((rad(ALPHA), 0, 0)).to_matrix(); hb = .078
    zb = -1.05+hb*math.cos(rad(ALPHA)); bz = Vector((0, 0, zb))
    neck = bz+Rm @ Vector((0, 0, .050))
    P.append(hose('hose', [V(0, 0, zw-.015), V(0, 0, zw-.07), neck+Rm @ Vector((0, 0, .05)), neck], .025, 'Lilac', ribs=7, depth=.18, n=12))
    N = []
    N.append(lbox('shell', (w, .140, hb-.012), 'Mint', (0, 0, -hb/2-.006), bv=.030, seg=3, step=.1))
    N.append(lbox('top', (w-.16, .080, .030), 'Cream', (0, .012, -.002), bv=.014, seg=3, step=.12))
    N.append(lbox('bumper', (w+.008, .024, .026), 'Lilac', (0, -.066, -hb+.016), bv=.011, seg=3, step=.12))
    N.append(lbox('mouth', (w-.08, .060, .008), 'Ink', (0, 0, -hb+.001), bv=.003, seg=1, step=.12))
    N.append(lbox('strip', (w*.66, .008, .011), 'Glow_Sky', (0, -.0705, -hb+.044), bv=.0035, seg=2, step=.12))
    N += bristles(w-.10, .0, .010, 22, 1, None, r=.0105, splay=0, z=-hb+.004, y0=.040, row_mats=['Bristle_Pink'], seed=3, n=4)
    N.append(lathe('dome', [(0, -.01), (.055, -.01), (.052, .015), (.040, .035), (.022, .048), (0, .050)], 'Bubblegum', n=32, angle=60))
    N.append(torus('dring', .053, .005, 'Chrome', loc=(0, 0, -.004), n=24, k=4))
    for s in (-1, 1):
        N.append(cyl('wheel', .026, .020, 'Lilac', (s*(w/2-.004), .040, -hb+.020), rot=(0, 90, 0), n=16, bv=.007))
        N.append(cyl('hub', .011, .024, 'Chrome', (s*(w/2-.004), .040, -hb+.020), rot=(0, 90, 0), n=10, bv=.003))
        for k in range(3):
            sk, lp = bulb(.0085, (s*(.13+k*.075), .012, .013), d=(0, 0, 1), m='Glow_Sky' if k % 2 else 'Glow_Pink', sock='Chrome', n=8); N += [sk, lp]
    N = list(flatten(N))
    for o in N: xform(o, (0, 0, zb), (ALPHA, 0, 0))
    P += N
    return P, tuple(bz+Rm @ Vector((0, 0, -hb))), (0, 0, -.42)

def tool_hexwrench():
    """Build tool: hex-headed wrench / raygun hybrid, ~0.46 m, glowing hex tip."""
    P = []
    P.append(lathe('pommel', [(0, .060), (.022, .060), (.027, .070), (.0275, .080), (.025, .090), (.018, .099), (0, .103)], 'Butter', n=24, angle=60))
    sk, lp = bulb(.011, (0, 0, .101), d=(0, 0, 1), m='Glow_Sky', sock='Chrome', n=12); P += [sk, lp]
    P.append(grip('grip', -.065, .062, .019, 'Lilac'))
    P.append(lathe('guard', [(.016, -.092), (.030, -.090), (.038, -.082), (.040, -.074), (.034, -.066), (.018, -.063)], 'Butter', n=24, angle=60))
    for k in range(3):
        fin = prism('fin', [(0, 0), (.032, .008), (.036, -.016), (.014, -.065), (0, -.058)], .006, 'Bubblegum', bv=.0026, seg=2); xform(fin, (.020, 0, -.080)); xform(fin, rot=(0, 0, 120*k+30)); P.append(fin)
    P.append(cylz('shaft', .0145, -.31, -.085, 'Mint', n=20, step=.02))
    for i, z in enumerate((-.125, -.165, -.205, -.245)):
        P.append(torus('coil', .0172, .0048, 'Glow_Sky' if i % 2 == 0 else 'Chrome', loc=(0, 0, z), n=20, k=8))
    P.append(lathe('neck', [(.0145, -.27), (.020, -.285), (.030, -.300), (0, -.302)], 'Butter', n=24))
    hx = lathe('hexhead', [(0, -.296), (.030, -.296), (.040, -.302), (.0465, -.314), (.0485, -.328), (.0485, -.344), (.0485, -.360), (.0465, -.374), (.040, -.385), (.030, -.390), (0, -.390)], 'Lilac', n=6, angle=40)
    xform(hx, rot=(0, 0, 30)); P.append(hx)
    P.append(xform(lathe('hexring', [(.047, -.335), (.0505, -.338), (.0505, -.348), (.047, -.351)], 'Butter', n=6, angle=40), rot=(0, 0, 30)))
    P.append(xform(lathe('collar', [(.030, -.386), (.036, -.388), (.036, -.398), (.030, -.401)], 'Chrome', n=6, angle=40), rot=(0, 0, 30)))
    tip = lathe('tip', [(0, -.392), (.028, -.392), (.031, -.402), (.026, -.424), (.012, -.440), (0, -.445)], 'Glow_Sky', n=6, angle=40)
    xform(tip, rot=(0, 0, 30)); P.append(tip)
    for k in range(6):
        a = 60*k; sp = sparkle(.007, 'Glow_Sky', .002); xform(sp, (0, -.0425, -.322)); xform(sp, rot=(0, 0, a)); P.append(sp)
    return P, (0, 0, -.445), (0, 0, 0)

TOOLS = [('Toothbrush', tool_toothbrush, 'hand1'), ('Scrubber', tool_scrubber, 'scrub'), ('HandBroom', tool_handbroom, 'hand2'),
         ('PushBroom', tool_pushbroom, 'pole'), ('WideBroom', tool_widebroom, 'pole'), ('MegaBroom', tool_megabroom, 'pole'),
         ('GlitterVac', tool_glittervac, 'vac'), ('HexWrench', tool_hexwrench, 'wrench')]

def fp_for(name, mode, o, E, R, L):
    if mode == 'pole': fp_render(name, o, E, R, L, 'pole', True, H=(-.24, -1.12, 0), G0=(-.24, -.36, .86), pitch=-40)
    elif mode == 'vac': fp_render(name, o, E, R, L, 'pole', True, H=(-.22, -1.10, 0), G0=(-.22, -.36, .88), pitch=-40)
    elif mode == 'hand1': fp_render(name, o, E, R, L, 'hand', False, G0=(-.20, -.36, 1.24), zdir=(-.42, .62, .66), yhint=(0, -.5, 1), pitch=-30)
    elif mode == 'hand2': fp_render(name, o, E, R, L, 'hand', False, G0=(-.21, -.34, 1.24), zdir=(-.45, .30, .84), yhint=(.2, 1, 0), pitch=-34)
    elif mode == 'scrub': fp_render(name, o, E, R, L, 'hand', False, G0=(-.20, -.38, 1.20), zdir=(0, .30, .95), yhint=(0, 1, 0), pitch=-34)
    elif mode == 'wrench': fp_render(name, o, E, R, L, 'hand', False, G0=(-.19, -.40, 1.34), zdir=(-.18, .88, .44), yhint=(0, -.3, 1), pitch=-10)

# ---------------------------------------------------------------- jar
def make_jar():
    P = []; H = .36
    # thick glass body: outside up, rim, inside down
    out = [(0, 0), (.098, 0), (.112, .010), (.118, .030), (.120, .060), (.120, .225), (.116, .255), (.104, .275), (.090, .285), (.088, .300)]
    inn = [(.080, .300), (.080, .284), (.094, .272), (.106, .252), (.110, .225), (.110, .060), (.108, .030), (.098, .018), (0, .016)]
    P.append(lathe('glass', out+inn, 'Glass', n=40, angle=50))
    # screw lid with a knurled side, chrome band and a carry handle
    P.append(lathe('band', [(.091, .288), (.097, .290), (.098, .302), (.097, .312), (.091, .314)], 'Chrome', n=40))
    P.append(knurl('lid', .101, .048, 'Lilac', n=30, depth=.05, loc=(0, 0, .338), bv=.14))
    P.append(lathe('lidtop', [(.092, .360), (.094, .364), (.080, .372), (0, .374)], 'Lilac', n=40))
    for s in (-1, 1):
        P.append(lathe('lug', [(0, -.012), (.014, -.012), (.016, .0), (.012, .014), (0, .016)], 'Chrome', n=16, loc=(s*.070, 0, .370)))
    hp = [V(-.070, 0, .382), V(-.066, 0, .425), V(-.040, 0, .455), V(0, 0, .462), V(.040, 0, .455), V(.066, 0, .425), V(.070, 0, .382)]
    P.append(tube('bail', curve(hp, 5), .0065, 'Chrome', n=10))
    P.append(tube('hgrip', curve([V(-.032, 0, .458), V(0, 0, .464), V(.032, 0, .458)], 5), .014, 'Lilac', n=16, radii=[.012]+[.015]*9+[.012]))
    # TidyCorp label wrapped round the front
    lab = [prism('label', rrect(.15, .085, .022, 6), .003, 'Cream', bv=.0012, seg=1)]
    t = text('TIDYCORP', .018, .002, 'LilacDark', res=1); xform(t, (0, -.0018, .010)); lab.append(t)
    t2 = text('GLITTER', .012, .002, 'Bubblegum', res=1); xform(t2, (0, -.0018, -.018)); lab.append(t2)
    for s in (-1, 1): sp = sparkle(.009, 'Butter', .0025); xform(sp, (s*.058, -.0018, .010)); lab.append(sp)
    for o in lab: xform(o, (0, 0, .150)); around(o, .1215)
    P += lab
    jar = pack({'Jar': P})[0]
    fill = lathe('Fill', [(0, 0), (.104, 0), (.1065, .012), (.1065, .245), (.100, .262), (.070, .268), (0, .272)], 'Glitter', n=32, angle=60)
    xform(fill, (0, 0, .018)); fill = pack({'Fill': [fill]}, pivots={'Fill': (0, 0, .018)})[0]
    bake_ao([jar], dist=.06, rays=36); bake_ao([fill], dist=.05, rays=24)
    for m in ('Cream', 'LilacDark', 'Bubblegum', 'Butter'): lift(jar, m, .93)
    return jar, fill
def lbox(name, size, m, loc=(0, 0, 0), bv=.01, seg=3, step=.05):
    """Long box along X with extra loops for clean AO."""
    o = box(name, size, m, loc, bv=bv, seg=seg); k = int(size[0]/step)
    if k > 1: cuts(o, x=[loc[0]-size[0]/2+size[0]*i/k for i in range(1, k)])
    return o

# ---------------------------------------------------------------- main
def clear_except(keep_objs):
    for o in list(bpy.data.objects):
        if o not in keep_objs: bpy.data.objects.remove(o)

def main():
    if ONLY == ['contact']: return contact()
    reset(); R, L = make_arms()
    R.location = (-.16, 0, 0); L.location = (.16, 0, 0)
    if want('Arms'):
        ship('Arms', [R, L], 'Player')
        bc = Vector((-.16, 0, 0))+ARM_W+ARM_D*.30; bn = Vector((-.62, 0, .78)); bn = (bn-ARM_D*bn.dot(ARM_D)).normalized()
        sheet('Arms_views', [((-.55, -.35, .30), (0, .12, -.02), 50), ((.15, .75, .45), (0, .15, -.02), 50), ((-.05, -.40, .05), (-.16, .05, 0), 70), (tuple(bc+bn*.45+Vector((0, -.15, 0))), tuple(bc+Vector((0, -.1, 0))), 50)], size=(800, 700))
        shoot(f'{OUT}/hero_Arms.png', (-.55, -.35, .30), (0, .12, -.02), 50, (640, 560))
    R.location = L.location = (0, 0, 0); R.hide_render = L.hide_render = True
    for name, fn, mode in TOOLS:
        if not want(name): continue
        P, head, gl = fn()
        o, E = finish(name, P, head, gl)
        print(f'TOOL {name} tris={tris([o])} head={tuple(round(v, 3) for v in head)} gripL={gl} dims={tuple(round(v, 3) for v in o.dimensions)}')
        lo, hi = bbox([o]); hd = Vector(head)
        extra = [((hd.x+.5*max(.3, o.dimensions.x), hd.y-.9*max(.3, o.dimensions.x), hd.z+.25), tuple(hd+Vector((0, 0, .06))), 50)] if mode in ('pole', 'vac') else []
        views(name, [o], lo, hi, extra)
        fp_for(name, mode, o, E, R, L)
        clear_except([R, L])
    if want('Jar'):
        jar, fill = make_jar()
        ship('Jar', [jar, fill], 'Player')
        print(f'JAR tris={tris([jar])}+{tris([fill])}')
        fill.scale = (1, 1, .80)
        sheet('Jar_views', [((.55, -.85, .55), (0, 0, .20), 50), ((-.25, -.95, .22), (0, 0, .20), 50)], size=(800, 700))
        shoot(f'{OUT}/hero_Jar.png', (.55, -.85, .55), (0, 0, .20), 50, (640, 560))

def contact():
    fs = []
    for n in ['Arms', 'Toothbrush', 'Scrubber', 'HandBroom', 'PushBroom', 'WideBroom', 'MegaBroom', 'GlitterVac', 'HexWrench', 'Jar', 'Mop']:
        f = f'{OUT}/hero_{n}.png'
        if os.path.exists(f): c = f'{OUT}/_c_{n}.png'; shutil.copy(f, c); fs.append(c)
    tile(fs, f'{OUT}/contact.png', 4)

main()
