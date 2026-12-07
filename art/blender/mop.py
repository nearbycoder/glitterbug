"""M.O.P. (Management Operations Protocol), TidyCorp's hovering supervisor robot, plus the dialogue portraits.
Run: blender -b --factory-startup -P art/blender/mop.py
Parts: Body (root mesh), Face (screen), Eyes, Mouth_Smile/O/Flat/Grin, Brows, Hair (pivot at its base), ArmL/ArmR (pivots at the
shoulders), Hover. Origin = body centre. Blend shapes: Brows 'Stern' and 'Worried', Eyes 'Wide' (0..1)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('GB_PREVIEW', os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'previews', 'player')))
from kit import *
import kit
os.makedirs(OUT, exist_ok=True)
_ktext = text
def text(*a, **k):
    """kit.text without the back faces (letters always sit on something)."""
    o = _ktext(*a, **k); bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y > .7], context='FACES'); bm.to_mesh(o.data); bm.free(); return o
PORTRAITS = os.path.join(ROOT, 'game', 'Assets', 'Resources', 'Portraits')

# body silhouette (radius, z): a round 1960s canister vacuum
PROF = [(0, -.335), (.10, -.335), (.19, -.322), (.265, -.290), (.318, -.240), (.350, -.180), (.366, -.110), (.370, -.040), (.367, .030),
        (.355, .100), (.333, .165), (.298, .225), (.250, .275), (.190, .312), (.115, .334), (0, .342)]
def rprof(z):
    for (r0, z0), (r1, z1) in zip(PROF, PROF[1:]):
        if z0 <= z <= z1: t = (z-z0)/max(1e-6, z1-z0); return r0+(r1-r0)*t
    return PROF[0][0] if z < PROF[0][1] else PROF[-1][0]

# face layout on the screen
SC_Z, SC_W, SC_H = .095, .40, .27          # screen centre height, width (arc length), height
BUL = .018                                  # CRT bulge
L_SCREEN = .006; D_SCREEN = .012
L_FEAT = L_SCREEN+D_SCREEN+.0015; D_FEAT = .005
def bulge(x, z):
    u, v = x/(SC_W/2), (z-SC_Z)/(SC_H/2); return BUL*max(0, 1-u*u)*max(0, 1-v*v)
def subdiv(o, step):
    lo = [min(v.co[i] for v in o.data.vertices) for i in range(3)]; hi = [max(v.co[i] for v in o.data.vertices) for i in range(3)]
    nx = int((hi[0]-lo[0])/step); nz = int((hi[2]-lo[2])/step)
    cuts(o, x=[lo[0]+(hi[0]-lo[0])*i/(nx+1) for i in range(1, nx+1)], z=[lo[2]+(hi[2]-lo[2])*i/(nz+1) for i in range(1, nz+1)]); return o
def onbody(o, lift, depth, step=.018, bul=True, cut=True):
    """Front-facing flat part (XZ, centred on y=0) -> raised 'lift' off the body surface and wrapped round it."""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update()            # the back never shows: drop it
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y > .7], context='FACES'); bm.to_mesh(o.data); bm.free()
    if cut: subdiv(o, step)
    xform(o, (0, -depth/2-lift, 0))
    if bul: deform(o, lambda v: Vector((v.x, v.y-bulge(v.x, v.z), v.z)))
    around(o, rprof); return smooth(o, 35)
def feat(outline, m, holes=(), depth=D_FEAT, extra_lift=0):
    o = prism('f', outline, depth, m, bv=.0018, seg=1, holes=holes); return onbody(o, L_FEAT+extra_lift, depth, step=.022)

# ---------------------------------------------------------------- face features
def eyes(scale=1.0):
    P = []
    for s in (-1, 1):
        cx, cz = s*.072, SC_Z+.035
        o = subdiv(prism('eye', rrect(.056, .096, .028, 8), D_FEAT, 'Glow_Mint', bv=.0018, seg=1), .032); xform(o, (cx, 0, cz), scale=(scale, 1, scale)); P.append(onbody(o, L_FEAT, D_FEAT, cut=False))
    return P
def brows(tilt=0, raise_=0):
    P = []
    for s in (-1, 1):
        cx, cz = s*.074, SC_Z+.108+raise_
        o = subdiv(prism('brow', rrect(.064, .015, .0075, 6), D_FEAT, 'Glow_Mint', bv=.0018, seg=1), .022)
        xform(o, rot=(0, s*tilt, 0)); xform(o, (cx, 0, cz)); P.append(onbody(o, L_FEAT, D_FEAT, cut=False))
    return P
MZ = SC_Z-.055
def arc_band(r, w, a0, a1, cx, cz, k=10):
    out = [polar(r+w/2, a0+(a1-a0)*i/k, cx, cz) for i in range(k+1)]; inn = [polar(r-w/2, a1-(a1-a0)*i/k, cx, cz) for i in range(k+1)]
    # round ends
    e1 = [polar(w/2, a1+180*i/6, *polar(r, a1, cx, cz)) for i in range(1, 6)]; e0 = [polar(w/2, a0+180+180*i/6, *polar(r, a0, cx, cz)) for i in range(1, 6)]
    return out+e1+inn+e0
def mouth(kind):
    if kind == 'Flat': return feat(rrect(.084, .016, .008, 6, 0, MZ), 'Glow_Mint')
    if kind == 'Smile': return feat(arc_band(.050, .016, 205, 335, 0, MZ+.040), 'Glow_Mint')
    if kind == 'O':
        out = [(.026*math.cos(TAU*i/22), MZ+.032*math.sin(TAU*i/22)) for i in range(22)]
        inn = [(.0135*math.cos(TAU*i/22), MZ+.019*math.sin(TAU*i/22)) for i in range(22)]
        return feat(out, 'Glow_Mint', holes=(inn,))
    if kind == 'Grin':
        pts = [(-.060, MZ+.018), (.060, MZ+.018)]+[polar(.060, -10-160*i/16, 0, MZ+.018) for i in range(17)]
        pts = [(-.062, MZ+.020), (.062, MZ+.020)]+[(.060*math.cos(rad(-180*i/18))*1.02, MZ+.020+.050*math.sin(rad(-180*i/18))) for i in range(1, 18)]
        o = feat(pts, 'Glow_Mint')
        return o

# ---------------------------------------------------------------- body
def body():
    P = []
    b = lathe('shell', PROF, 'Cream', n=36, angle=50); P.append(b)
    # mint belly band with chrome piping
    band = [(rprof(z)+.008, z) for z in (-.200, -.196, -.150, -.100, -.064, -.060)]
    band = [(rprof(-.200)-.002, -.204)]+band+[(rprof(-.060)-.002, -.056)]
    P.append(lathe('band', band, 'Mint', n=36, angle=50))
    for z in (-.204, -.056): P.append(torus('pipe', rprof(z)+.006, .0065, 'Chrome', loc=(0, 0, z), n=32, k=4))
    # screen bezel
    bz = prism('bezel', rrect(SC_W+.050, SC_H+.050, .070, 8, 0, SC_Z), .020, 'Lilac', bv=.008, seg=2, holes=(rrect(SC_W+.004, SC_H+.004, .052, 8, 0, SC_Z)[::-1],))
    P.append(onbody(bz, -.004, .020, step=.09, bul=False))
    # top collar the hair clamps into, carry handle at the back, antenna
    P.append(lathe('collar', [(.150, .318), (.158, .326), (.150, .348), (.120, .356), (0, .358)], 'Mint', n=28, angle=50))
    hp = [V for V in [Vector((-.10, .12, .310)), Vector((-.10, .17, .38)), Vector((0, .19, .41)), Vector((.10, .17, .38)), Vector((.10, .12, .310))]]
    P.append(tube('handle', curve(hp, 3), .013, 'Chrome', n=8))
    P.append(tube('hgrip', curve([Vector((-.055, .182, .396)), Vector((0, .19, .41)), Vector((.055, .182, .396))], 4), .021, 'Lilac', n=10))
    # antenna: spring then rod then glowing bulb, back right
    base = Vector((.16, .12, .27)); sp = []
    for i in range(29): t = i/28; a = t*TAU*4; sp.append(base+Vector((.016*math.cos(a), .016*math.sin(a), t*.10)))
    P.append(tube('spring', sp, .0045, 'Chrome', n=5))
    top = base+Vector((.04, .03, .34))
    P.append(tube('rod', [base+Vector((0, 0, .09)), base.lerp(top, .6)+Vector((0, 0, .02)), top], .0055, 'Chrome', n=8))
    P.append(sphere('abulb', .028, 'Glow_Butter', top+Vector((0, 0, .02)), u=12, v=8))
    P.append(torus('aring', .016, .005, 'Chrome', loc=top+Vector((0, 0, -.004)), n=16, k=6))
    # shoulder sockets
    for s in (-1, 1):
        sk = lathe('sock', [(0, -.01), (.058, -.01), (.062, .004), (.054, .020), (.036, .028), (0, .030)], 'Chrome', n=16, angle=50)
        aim(sk, (s*(rprof(-.02)-.012), -.02, -.02), (s, -.05, 0)); P.append(sk)
    # side vents
    for s in (-1, 1):
        for k in range(2):
            v = prism('vent', rrect(.075, .013, .0065, 3), .010, 'Plum', bv=0); xform(v, (0, 0, .11-k*.030)); around(v, rprof, s*72); smooth(v, 35); P.append(v)
    # hover emitter skirt underneath
    P.append(lathe('skirt', [(.210, -.318), (.215, -.335), (.200, -.360), (.160, -.372), (.120, -.368), (0, -.366)], 'Chrome', n=28, angle=50))
    # manager's necktie under the screen, and a SUPERVISOR badge on the chest
    knot = prism('knot', [(-.028, -.074), (.028, -.074), (.019, -.108), (-.019, -.108)], .018, 'Bubblegum', bv=.007, seg=2)
    tie = prism('tie', [(-.017, -.104), (.017, -.104), (.040, -.235), (0, -.270), (-.040, -.235)], .012, 'Bubblegum', bv=.005, seg=2)
    P.append(onbody(knot, .002, .018, step=.03, bul=False)); P.append(onbody(tie, .010, .012, step=.04, bul=False))
    for k in range(2):
        z0 = -.150-k*.045; hw = .017+(.023*(-.104-z0)/.131)
        st = prism('ts', [(-hw+.002, z0), (hw-.002, z0+.010), (hw-.002, z0+.018), (-hw+.002, z0+.008)], .003, 'Butter', bv=.001, seg=1)
        P.append(onbody(st, .0165, .003, step=.05, bul=False))
    badge = prism('badge', rrect(.092, .038, .012, 4), .006, 'Cream', bv=.0025, seg=1); txt = text('M.O.P.', .019, .003, 'Plum', res=1)
    xform(badge, (0, 0, -.128)); xform(txt, (0, -.004, -.128))
    for q in (badge, txt): xform(q, (0, -.004, 0)); around(q, rprof, 40); smooth(q, 35)
    rim = prism('brim', rrect(.100, .046, .015, 4), .004, 'LilacDark', bv=0); xform(rim, (0, .002, -.128)); around(rim, rprof, 40)
    P += [rim, badge, txt]
    return P

def strand(path, r, m, twist=1.2, taper=.55, k=3, n=6):
    """One soft twisted yarn strand: parallel-transported rings, three-ply lobes that spiral along it, rounded tip."""
    P = curve(path, k); L = len(P); V_, F_ = [], []; prev = None
    for i, p in enumerate(P):
        t = i/(L-1); a = P[max(0, i-1)]; b = P[min(L-1, i+1)]; tg = (b-a).normalized()
        if prev is None: ref = Vector((0, 0, 1)) if abs(tg.z) < .9 else Vector((1, 0, 0)); x = tg.cross(ref).normalized()
        else: x = (prev-tg*prev.dot(tg)).normalized()
        prev = x; y = tg.cross(x); rr = r*(1-(1-taper)*max(0, (t-.6)/.4)**1.4)*(.82+.18*min(1, t*5))
        for j in range(n):
            th = TAU*j/n; q = rr*(1+.20*math.cos(3*th+t*TAU*twist)); V_.append(p+(x*math.cos(th)+y*math.sin(th))*q)
    for i in range(L-1):
        for j in range(n): F_.append((i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n, (i+1)*n+j))
    tip = len(V_); tg = (P[-1]-P[-2]).normalized(); V_.append(P[-1]+tg*r*taper*.8); root = len(V_); V_.append(P[0]-(P[1]-P[0]).normalized()*r*.5)
    for j in range(n): F_.append(((L-1)*n+j, (L-1)*n+(j+1) % n, tip)); F_.append((j, root, (j+1) % n))
    return smooth(mesh('strand', V_, F_, m, 180), 180)
def hair():
    """A proud 1960s flip: yarn strands from the crown flipping up at the ends, a fussy comb-over swoop and a cowlick."""
    rnd = random.Random(11); P = []; base = Vector((0, .015, .350))
    P.append(lathe('clamp', [(.125, -.006), (.132, .006), (.128, .030), (.108, .040), (0, .042)], 'Bubblegum', n=28, angle=50, loc=base))
    P.append(lathe('fluff', [(.285, -.140), (.306, -.122), (.290, -.075), (.258, -.030), (.19, .020), (.10, .062), (0, .082)], 'Fabric_Pink', n=24, angle=80, loc=base))
    N = 15
    for i in range(N):
        phi = rad(54)+rad(252)*i/(N-1)+rnd.uniform(-.05, .05); d = Vector((math.sin(phi), -math.cos(phi), 0))
        m = 'Fabric_Pink' if i % 3 else 'Bristle_Pink'
        zt = .165+rnd.uniform(-.015, .02)
        p0 = base+d*.05+Vector((0, 0, .055)); p1 = base+d*.16+Vector((0, 0, .095+rnd.uniform(-.01, .015)))
        p2 = Vector((0, 0, .29))+d*(rprof(.29)+.055); p3 = Vector((0, 0, zt+.02))+d*(rprof(zt)+.050)
        p4 = Vector((0, 0, zt+.055))+d*(rprof(zt)+.115+rnd.uniform(0, .02))
        P.append(strand([p0, p1, p2, p3, p4], .033+rnd.uniform(-.003, .003), m, twist=.9+rnd.uniform(0, .5), taper=.5, k=2))
    # comb-over swoop across the forehead (front strands), ending in a neat flick above the screen
    for j, (dz, dx) in enumerate(((0, 0), (-.022, .02), (.020, -.015))):
        pts = [base+Vector((.12+dx, .02, .065+dz)), base+Vector((.04+dx, -.16, .070+dz)), Vector((-.10+dx, -.262, .338+dz)), Vector((-.235, -.212, .312+dz)), Vector((-.310+dx*.5, -.170, .352+dz*.6))]
        P.append(strand(pts, .029, 'Bristle_Pink' if j == 1 else 'Fabric_Pink', twist=1.0, taper=.45))
    c = base+Vector((0, .01, .10))
    curl = [c+Vector((0, 0, -.04)), c+Vector((0, -.01, .04)), c+Vector((0, -.06, .095)), c+Vector((0, -.11, .075)), c+Vector((0, -.105, .035)), c+Vector((0, -.07, .035))]
    P.append(strand(curl, .024, 'Bristle_Pink', twist=1.6, taper=.45, k=3))
    return P

def arm(s):
    """s = -1 for ArmR (robot's right is -X), +1 for ArmL. Returns parts and the shoulder pivot."""
    sh = Vector((s*(rprof(-.02)+.012), -.022, -.02))
    pts = [sh, sh+Vector((s*.08, -.02, -.04)), sh+Vector((s*.13, -.07, -.15)), sh+Vector((s*.10, -.13, -.25))]
    P = [hose('noodle', pts, .027, 'Lilac', ribs=9, depth=.17, n=8, k=3)]
    hand = sh+Vector((s*.095, -.145, -.29))
    P.append(lathe('cuff', [(.026, .0), (.034, .008), (.036, .022), (.030, .030), (0, .031)], 'Chrome', n=12, angle=50)); aim(P[-1], hand+Vector((0, .01, .045)), (0, .2, 1))
    P.append(sphere('palm', .054, 'Cream', hand+Vector((0, 0, -.008)), (1, 1, .9), u=12, v=8))
    for k, (a, ln) in enumerate(((-35, .050), (35, .050), (180, .042))):
        dd = Vector((math.sin(rad(a))*.55, -math.cos(rad(a))*.55, -.84)).normalized()
        q0 = hand+dd*.040+Vector((0, 0, -.008)); q1 = hand+dd*(.040+ln)+Vector((0, 0, .000))
        P.append(tube('finger', curve([q0, q0.lerp(q1, .55)+Vector((0, 0, -.005)), q1], 2), .017, 'Bubblegum', n=6, radii=[.018]*3+[.015]*2))
        P.append(sphere('tip', .0165, 'Bubblegum', q1, u=7, v=5))
    return P, sh

def hover():
    z = -.392
    P = [torus('ring', .165, .020, 'Glow_Sky', loc=(0, 0, z), n=32, k=6), torus('ring2', .225, .008, 'Glow_Sky', loc=(0, 0, z-.034), n=32, k=4)]
    P.append(disc(.145, 'Glow_Sky', (0, 0, z-.002), d=(0, 0, -1), n=24))
    return P, (0, 0, z)

# ---------------------------------------------------------------- build
def build():
    reset()
    parts = {'Body': body(), 'Face': [onbody(prism('screen', rrect(SC_W, SC_H, .055, 10, 0, SC_Z), D_SCREEN, 'Screen', bv=.004, seg=2), L_SCREEN, D_SCREEN, step=.045)],
             'Eyes': eyes(), 'Brows': brows(), 'Hair': hair()}
    for k in ('Smile', 'O', 'Flat', 'Grin'): parts['Mouth_'+k] = [mouth(k)]
    aR, shR = arm(-1); aL, shL = arm(1); parts['ArmR'] = aR; parts['ArmL'] = aL
    hv, hz = hover(); parts['Hover'] = hv
    fy = -(rprof(SC_Z)+L_FEAT+BUL)
    piv = {'Eyes': (0, fy, SC_Z+.035), 'Brows': (0, fy, SC_Z+.108), 'Hair': (0, .015, .350), 'ArmR': tuple(shR), 'ArmL': tuple(shL), 'Hover': hz}
    for k in ('Smile', 'O', 'Flat', 'Grin'): piv['Mouth_'+k] = (0, fy, MZ)
    objs = pack(parts, pivots=piv)
    O = {o.name: o for o in objs}
    bake_ao(objs, dist=.10, rays=36)
    for o in objs:
        if o.name in ('Body',): lift(o, 'Cream', .55)
    # blend shapes
    def keys(o, name, alt, pivot):
        if not o.data.shape_keys: o.shape_key_add(name='Basis')
        k = o.shape_key_add(name=name, from_mix=False); a = join(alt, 'tmp'); pv = Vector(pivot)
        assert len(a.data.vertices) == len(o.data.vertices), (name, len(a.data.vertices), len(o.data.vertices))
        for i, v in enumerate(a.data.vertices): k.data[i].co = v.co-pv
        bpy.data.objects.remove(a)
    keys(O['Brows'], 'Stern', brows(-20, -.007), piv['Brows']); keys(O['Brows'], 'Worried', brows(16, .010), piv['Brows'])
    keys(O['Eyes'], 'Wide', eyes(1.28), piv['Eyes'])
    return objs, O

def expression(O, kind):
    for k in ('Smile', 'O', 'Flat', 'Grin'): O['Mouth_'+k].hide_render = True
    m = {'neutral': 'Flat', 'happy': 'Smile', 'excited': 'Grin', 'shocked': 'O', 'stern': 'Flat'}[kind]
    O['Mouth_'+m].hide_render = False
    kb = O['Brows'].data.shape_keys.key_blocks; ke = O['Eyes'].data.shape_keys.key_blocks
    kb['Stern'].value = 1 if kind == 'stern' else 0; kb['Worried'].value = .6 if kind == 'shocked' else 0
    ke['Wide'].value = 1 if kind == 'shocked' else 0
    O['Brows'].location.z = O['Brows'].location.z
    lift_ = {'happy': .010, 'excited': .014, 'shocked': .018}.get(kind, 0)
    O['Brows'].location = Vector(O['Brows']['rest'])+Vector((0, 0, lift_))
    # a little body language: excited and shocked raise the right arm, stern puts both hands on hips
    O['ArmR'].rotation_euler = {'excited': (rad(-35), rad(30), 0), 'shocked': (rad(-25), rad(22), 0), 'stern': (0, rad(-12), rad(-10))}.get(kind, (0, 0, 0))
    O['ArmL'].rotation_euler = {'excited': (rad(-35), rad(-30), 0), 'stern': (0, rad(12), rad(10))}.get(kind, (0, 0, 0))
    O['Hair'].rotation_euler = {'excited': (rad(-4), 0, 0), 'shocked': (rad(6), 0, 0)}.get(kind, (0, 0, 0))

def portrait(path, O, kind):
    expression(O, kind)
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE'; studio(); T = []
    for m in bpy.data.materials: m.use_backface_culling = True
    look = Vector((0, 0, .145)); cam = look+Vector((.62, -1.45, .20)).normalized()*1.80; d = (cam-look).length
    for p, en, s, c in (((-.9, -.5, 1.2), 20, 1.3, (1, .93, .82)), ((1.0, -.3, .3), 8, .9, (.75, .85, 1)), ((.2, 1.0, .9), 26, .4, (1, .8, .85))):
        l = bpy.data.lights.new('l', 'AREA'); l.energy = en*d*d; l.size = s*d; l.color = c; o = bpy.data.objects.new('l', l); sc.collection.objects.link(o)
        f = look-cam; a = math.atan2(f.x, f.y); o.location = look+Matrix.Rotation(-a, 3, 'Z') @ Vector(p)*d; o.rotation_euler = (look-o.location).to_track_quat('-Z', 'Y').to_euler(); T.append(o)
    c = bpy.data.cameras.new('c'); c.lens = 50; c.sensor_fit = 'VERTICAL'; c.angle = rad(32); co = bpy.data.objects.new('c', c); sc.collection.objects.link(co); co.location = cam
    co.rotation_euler = (look-cam).to_track_quat('-Z', 'Y').to_euler(); sc.camera = co; T.append(co)
    sc.render.resolution_x = sc.render.resolution_y = 512; sc.render.resolution_percentage = 100; sc.render.film_transparent = True
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'; sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    for o in T: bpy.data.objects.remove(o)

def main():
    objs, O = build()
    O['Brows']['rest'] = list(O['Brows'].location)
    print('MOP tris', tris(objs), {o.name: tris([o]) for o in objs})
    lo = Vector((min((o.matrix_world @ Vector(c)).z for o in objs for c in o.bound_box), 0, 0)); hi = max((o.matrix_world @ Vector(c)).z for o in objs for c in o.bound_box)
    print('MOP height', round(hi-lo.x, 3), 'from', round(lo.x, 3), 'to', round(hi, 3))
    for k in ('Smile', 'O', 'Grin'): O['Mouth_'+k].hide_viewport = False
    ship('Mop', objs, 'Characters')
    expression(O, 'neutral')
    sheet('Mop_views', [((.9, -2.1, .45), (0, 0, .07), 50), ((-1.6, -1.6, .55), (0, 0, .07), 50), ((2.2, .2, .3), (0, 0, .07), 50), ((-.9, 2.0, .9), (0, 0, .07), 50), ((.25, -1.0, .35), (0, 0, .12), 50), ((.4, -1.2, -1.1), (0, 0, -.15), 50)], size=(640, 640))
    shoot(f'{OUT}/hero_Mop.png', (.9, -2.1, .45), (0, 0, .07), 50, (640, 560))
    os.makedirs(PORTRAITS, exist_ok=True)
    for kind in ('neutral', 'happy', 'excited', 'shocked', 'stern'):
        portrait(os.path.join(PORTRAITS, f'mop_{kind}.png'), O, kind)

main()
