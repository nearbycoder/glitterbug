"""Glitterbug extras: the Bug Hive (a building, home dock for Glitterbugs) and the three guest ships of the finale party.
Hive: origin at ground centre (z = 0), front -Y, skirt to z = -0.4, fits a 4.6 m circle. Ships: origin at the hull's centre of mass, front -Y.
Run: blender -b --factory-startup -P art/blender/extra.py   (ONLY=Hive,PartyShip_2 to build a subset, ONLY=sheet for the contact sheet, DRAFT=1 skips export)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
PREV_X = os.path.abspath(os.path.join(HERE, '..', 'previews', 'extra')); os.makedirs(PREV_X, exist_ok=True)
os.environ.setdefault('GB_PREVIEW', PREV_X)
from kit import *
# Building helpers (pad, porthole, lath, paint, fillet, frame_rr, sky, human, fin...) are taken verbatim from buildings.py,
# so the Hive is finished, exported and rendered exactly like its neighbours. Only the helper half of that file is run.
_src = open(os.path.join(HERE, 'buildings.py')).read()
exec(compile(_src[:_src.index('# ================================================================ 15. Plinth')], os.path.join(HERE, 'buildings.py'), 'exec'))
PREV = PREV_X; SUB = 'Buildings'; SHIPS = 'Ending'
NAMES = ['Hive', 'PartyShip_1', 'PartyShip_2', 'PartyShip_3']

# ---------------------------------------------------------------- small helpers
def spot(r, m, loc, d, h=.03, sink=.03, n=12):
    """Low dome decal (polka dot, blush) that sits on a curved surface."""
    return aim(lathe('sp', [(r, -sink), (r*.95, h*.55), (0, h)], m, n=n, angle=80), loc, d)

def eye(r, loc, d, m='Eye_Pupil', n=14, rim='Eye_White'):
    """Big glossy cartoon eye facing d (world up stays up): dark dome, white rim, two catch-lights upper left."""
    P = [lathe('ey', [(r, -r*.25), (r*.95, r*.16), (r*.6, r*.36), (0, r*.42)], m, n=n, angle=80)]
    if rim: P.append(lathe('er', [(r*1.2, -r*.5), (r*1.25, r*.04), (r*.96, r*.12)], rim, n=n, angle=60))
    P.append(lathe('h1', [(r*.30, 0), (r*.22, r*.08), (0, r*.11)], 'Eye_White', n=8, angle=80, loc=(-r*.33, r*.36, r*.33)))
    P.append(lathe('h2', [(r*.14, 0), (0, r*.06)], 'Eye_White', n=6, angle=80, loc=(r*.30, -r*.30, r*.34)))
    return aims(P, loc, d)

def hit(o, origin, direction):
    """Ray-cast an untransformed mesh object: (point, normal) or (None, None)."""
    bpy.context.view_layer.update(); ok, p, n, _ = o.ray_cast(Vector(origin), Vector(direction).normalized())
    return (p, n.normalized()) if ok else (None, None)

def ribbon(name, pts, norms, w, m, t=.025, twist=None):
    """Flat streamer through pts with its face along norms (optionally twisted about the path)."""
    P = [Vector(p) for p in pts]; N = len(P); V_, F_ = [], []
    for i, (p, nn) in enumerate(zip(P, norms)):
        tg = (P[min(i+1, N-1)]-P[max(i-1, 0)]).normalized(); s = tg.cross(Vector(nn)).normalized(); u = s.cross(tg)
        if twist: q = Quaternion(tg, twist(i/(N-1))); s, u = q @ s, q @ u
        V_ += [p+s*a+u*b for a, b in ((-w/2, t/2), (w/2, t/2), (w/2, -t/2), (-w/2, -t/2))]
    for i in range(N-1):
        for j in (0, 2): a, b = i*4+j, i*4+j+1; F_.append((a, b, b+4, a+4))     # broad faces only: the 2.5 cm edges never show
    return mesh(name, V_, F_, m, 40, False)

def decal_text(s, h, m, **kw):
    """Single-sided flat lettering (no extrusion), built facing -Y; rotate it into place afterwards."""
    o = text(s, h, 0, m, **kw); me = o.data; nz = sum((p.normal for p in me.polygons), Vector())
    if nz.y > 0: me.flip_normals()
    return o

def centroid(o):
    """Volume centroid of a (closed) mesh in its own space, by signed tetrahedra."""
    me = o.data; me.calc_loop_triangles(); V = 0.0; C = Vector()
    for t in me.loop_triangles:
        a, b, c = (me.vertices[i].co for i in t.vertices); v = a.dot(b.cross(c))/6; V += v; C += v*(a+b+c)/4
    return C/V

def LW(objs):
    """Lathe space (axis +Z = nose, +Y = top) -> world (nose at -Y, top at +Z)."""
    return place(objs, rot=(90, 0, 0))
def W(r, a, z):
    """World point on a lathe-space cylinder: radius r, angle a (deg, 90 = top), along z (towards the nose)."""
    return Vector((r*math.cos(rad(a)), -z, r*math.sin(rad(a))))
def RN(a): return Vector((math.cos(rad(a)), 0, math.sin(rad(a))))

GLOWS = ('Glow_Pink', 'Glow_Butter', 'Glow_Sky', 'Glow_Mint')

# ---------------------------------------------------------------- ship finishing and renders
def night():
    sc = bpy.context.scene; w = bpy.data.worlds.get('night')
    if not w:
        w = bpy.data.worlds.new('night'); w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = srgb('#3A2C66'); bg.inputs[1].default_value = .9
    sc.world = w

def skyshot(path, centre, dist=45, elev=-14, yaw=-30, dark=False, size=(1280, 720), fov=60, look=None):
    """What the player sees looking up at a ship `dist` metres away, in daylight (sun + pastel sky) or at night."""
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE'; T = []; prep_mats(); c = Vector(centre)
    if dark: night()
    else: sky()
    l = bpy.data.lights.new('sun', 'SUN'); l.energy = 1.0 if dark else 4.6; l.angle = rad(4); l.color = (.7, .65, 1) if dark else (1, .96, .9)
    so = bpy.data.objects.new('sun', l); sc.collection.objects.link(so); so.rotation_euler = Vector((.62, -.55, .78)).to_track_quat('Z', 'Y').to_euler(); T.append(so)
    cam = c+Vector((dist*math.cos(rad(elev))*math.sin(rad(yaw)), -dist*math.cos(rad(elev))*math.cos(rad(yaw)), dist*math.sin(rad(elev))))
    cm = bpy.data.cameras.new('c'); cm.sensor_fit = 'VERTICAL'; cm.angle_y = rad(fov); cm.clip_end = 2000; co = bpy.data.objects.new('c', cm); sc.collection.objects.link(co)
    co.location = cam; co.rotation_euler = (Vector(look or c)-cam).to_track_quat('-Z', 'Y').to_euler(); sc.camera = co; T.append(co)
    sc.render.resolution_x, sc.render.resolution_y = size; sc.render.resolution_percentage = 100; sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.filepath = path; sc.render.image_settings.file_format = 'PNG'; bpy.ops.render.render(write_still=True)
    for o in T: bpy.data.objects.remove(o)

def shipfin(name, groups, hull, pivots=None, ao=1.2, unshade=()):
    """Move the hull's centre of mass to the origin, pack, bake AO, export to Ending/, report and render."""
    c = hull.matrix_world @ centroid(hull)
    for p in groups.values(): place(list(flatten(p)), loc=tuple(-c))
    piv = {k: tuple(Vector(v)-c) for k, v in (pivots or {}).items()}
    objs = pack(groups, piv); bpy.context.view_layer.update()
    bake_ao(objs, ao, 24)
    for o in objs:
        for m in unshade:
            if m in [q.material.name for q in o.material_slots]: lift(o, m, .92)     # decal-covered cloth: no baked shadow under the letters
    ship(name, objs, SHIPS)
    t = tris(objs); xs = [(o.matrix_world @ v.co) for o in objs for v in o.data.vertices]
    lo = Vector([min(v[i] for v in xs) for i in range(3)]); hi = Vector([max(v[i] for v in xs) for i in range(3)])
    REPORT.append((name, t, [o.name for o in objs], [], lo, hi, 0))
    print(f'REPORT {name} tris={t} bbox={tuple(round(x, 2) for x in lo)}..{tuple(round(x, 2) for x in hi)} size={tuple(round(x, 2) for x in hi-lo)} parts={[o.name for o in objs]} pivots={piv}')
    mid = (lo+hi)/2; d = max((hi-lo).length*1.55, 12)
    shoot(f'{PREV}/{name}.png', tuple(mid+Vector((d*.52, -d*.78, d*.36))), tuple(mid), 50, (800, 640))
    shoot(f'{PREV}/{name}_back.png', tuple(mid+Vector((-d*.66, d*.66, d*.30))), tuple(mid), 50, (640, 512))
    shoot(f'{PREV}/{name}_side.png', tuple(mid+Vector((d*.95, -d*.05, -d*.18))), tuple(mid), 50, (640, 512))
    skyshot(f'{PREV}/{name}_sky40.png', mid, 40)
    skyshot(f'{PREV}/{name}_night40.png', mid, 40, dark=True)
    return objs

# ================================================================ 1. Hive (Buildings)
if want('Hive'):
    reset(); M = []; Z0 = .15
    H = [.60, .53, .48, .42, .36]; Z = [Z0]
    for h in H: Z.append(Z[-1]+h)
    ZT = Z[-1]; NR = len(H); RC = ['Lilac', 'Cream', 'Lilac', 'Cream', 'Lilac']; B = .11
    def env(z): u = max(0, min(1, (z-Z0)/(ZT-Z0))); return 1.46*(1-.50*u**1.6)
    M.append(pad(2.08, Z0, rim='Mint', deck='Cream', lip=.10))
    # skep body: five stacked rounded rings, pinched at the seams
    prof = [(0, Z0-.06), (env(Z0)-.16, Z0-.06)]
    for i in range(NR):
        zm, hh = (Z[i]+Z[i+1])/2, (Z[i+1]-Z[i])/2
        for k in range(7):
            t = rad(-78+156*k/6); z = zm+hh*math.sin(t); prof.append((env(z)-B*(1-math.cos(t)), z))
    prof += [(env(ZT)-.16, ZT+.01), (0, ZT+.01)]
    def ringpick(c, n):
        if c.z >= ZT-.005: return 'Cream'
        for i in range(NR):
            if c.z < Z[i+1]: return RC[i]
        return RC[-1]
    body = lath('body', prof, ringpick, n=36, ang=50); M.append(body)
    for i in range(1, NR-1): M.append(torus('seam', env(Z[i])-B*.86, .045, 'Chrome', (0, 0, Z[i]), n=32, k=5))
    def zm(i): return (Z[i]+Z[i+1])/2
    def on(a, z): return hit(body, (4*math.cos(rad(a)), 4*math.sin(rad(a)), z), (-math.cos(rad(a)), -math.sin(rad(a)), 0))
    # three glowing landing hatches on the middle lilac ring, each with a landing lip and guide lights
    HATCH = (-150, -30, 90); HE = []
    for j, a in enumerate(HATCH):
        p, nrm = on(a, zm(2)+.02); d = Vector((nrm.x, nrm.y, 0)).normalized()
        M += porthole(.25, p+d*.01, d, glass='Glow_Butter', n=16)
        M.append(aim(torus('hr', .30, .035, 'Butter', n=16, k=5), p+d*.005, d))
        lip = lath('lip', [(0, -.05), (.30, -.05), (.34, .0), (.31, .05), (.24, .055), (0, .055)], lambda c, n: 'Butter' if c.z > .052 else 'Mint', n=14, ang=50)
        xform(lip, scale=(1, .75, 1)); xform(lip, p-Vector((0, 0, .31))+d*.12, (0, 0, math.degrees(math.atan2(d.y, d.x))-90)); M.append(lip)
        for s in (-1, 1):
            q, n2 = on(a+s*17.5, zm(2)+.12); M += bulb(.045, q, n2, 'Glow_Mint', 'Chrome', 8)
        R0 = Matrix((Vector((0, 0, 1)).cross(d), -d, Vector((0, 0, 1)))).transposed()     # local -Y (Unity forward) points out of the hatch
        HE.append((f'Hatch_{j+1}', p+d*.35, R0))
    # butter polka dots on the lilac rings (ladybug spots), clear of the hatches and the door
    def dots(ring, angles, r):
        for a in angles:
            p, nrm = on(a, zm(ring)); M.append(spot(r, 'Butter', p, nrm))
    dots(0, [a for a in range(-90+36, 270-35, 36)], .15)
    dots(2, [30, 150], .17)
    dots(2, [-120+0, -60, 0, 60, 120, 180], .085)
    # front porch: a butter arch with a dark bug door, marquee bulbs, a HIVE sign
    PW, PH, PF = 1.16, 1.12, -1.74; DW, DH = .78, .80
    M.append(prism('porch', arch(PW, PH, Z0-.03, 14), .70, 'Bubblegum', (0, PF+.35, 0), bv=.07, seg=3))
    M.append(prism('door', arch(DW, DH, Z0, 14), .04, 'Ink', (0, PF-.005, 0), bv=.01, seg=1))
    M.append(frame_rr(arch(DW+.04, DH+.02, Z0, 14)[1:]+[(-DW/2-.02, Z0)], PF-.02, .10, .06, 'Chrome'))
    ab = [((DW/2+.12)*math.cos(rad(a)), Z0+DH-DW/2+(DW/2+.12)*math.sin(rad(a))) for a in range(0, 181, 45)]
    for i, (x, z) in enumerate(ab): M += bulb(.045, (x, PF-.01, z), (0, -1, 0), ('Glow_Butter', 'Glow_Mint')[i % 2], 'Chrome', 6)
    for x in (-.2, .2): M.append(spot(.05, 'Butter', (x, PF-.02, Z0+.42), (0, -1, 0), h=.015, sink=.01, n=8))
    for x, z, r in ((-.47, .35, .07), (.47, .50, .06), (-.46, .80, .05), (.40, .95, .065), (0, 1.09, .06)): M.append(spot(r, 'Butter', (x, PF-.0, Z0+z), (0, -1, 0), h=.015, sink=.02, n=10))
    S = [prism('sign', rr(1.04, .34, .12, .12, 5), .10, 'Plum', bv=.03, seg=2), frame_rr(rr(1.10, .40, .15, .15, 5), -.05, .06, .05, 'Chrome'),
         text('HIVE', .20, .05, 'Glow_Butter', (0, -.07, -.005), bv=0, sp=1.12, res=1)]
    for sx in (-1, 1): S.append(cyl('sl', .03, .22, 'Chrome', (sx*.32, .02, -.24), bv=0, n=8))
    place(S, rot=(-8, 0, 0)); place(S, (0, PF+.22, Z0+PH+.13)); M += S
    # landing platform round the top, with beacon bulbs and struts, then a ladybug crown with a face and glowing feelers
    PR, PT = 1.10, ZT+.10
    M.append(lath('deck', fillet([(0, ZT-.05), (PR-.04, ZT-.05), (PR, ZT), (PR, PT-.02), (PR-.04, PT), (0, PT)], [0, .02, .03, .03, .02, 0], 2),
                  lambda c, n: 'Mint' if math.hypot(c.x, c.y) > PR-.08 or c.z < PT-.01 else ('Butter' if .80 < math.hypot(c.x, c.y) < .88 else 'Cream'), n=36))
    for i in range(8):
        a = 45*i+22.5; M += bulb(.06, (PR*.95*math.cos(rad(a)), PR*.95*math.sin(rad(a)), PT), (0, 0, 1), ('Glow_Pink', 'Glow_Mint')[i % 2], 'Chrome', 8)
    for i in range(6):
        a = 60*i; d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0)); M.append(tube('st', [d*(env(ZT-.25)-.08)+Vector((0, 0, ZT-.25)), d*(PR-.12)+Vector((0, 0, ZT-.04))], .035, 'Chrome', 6))
    CR, CH = .64, .58
    shell = lath('shell', [(CR*math.cos(rad(t)), PT+CH*math.sin(rad(t))) for t in range(0, 91, 10)]+[(0, PT+CH)], 'Lilac', n=32, ang=60)
    M.append(shell)
    M.append(tube('split', [(0, CR*1.02*math.cos(rad(t)), PT+CH*1.02*math.sin(rad(t))) for t in range(25, 156, 10)], .028, 'Plum', 6))
    for a, t, r in ((35, 48, .12), (145, 48, .12), (-30, 32, .10), (210, 32, .10), (90, 25, .11), (60, 72, .09), (120, 72, .09)):
        p = Vector((CR*math.cos(rad(t))*math.cos(rad(a)), CR*math.cos(rad(t))*math.sin(rad(a)), PT+CH*math.sin(rad(t))))
        nn = Vector((CH*math.cos(rad(t))*math.cos(rad(a)), CH*math.cos(rad(t))*math.sin(rad(a)), CR*math.sin(rad(t)))).normalized(); M.append(spot(r, 'Butter', p, nn, h=.02, sink=.02, n=12))
    HZ = PT+.26; HY = -.56
    head = sphere('head', .32, 'Plum', (0, HY, HZ), scale=(1.15, .9, .95), u=20, v=12); M.append(head)
    for sx in (-1, 1):
        q, nn = hit(head, (sx*.15, -3, HZ+.06), (0, 1, 0)); M += eye(.11, q, (nn+Vector((0, -.6, 0))).normalized())
        q, nn = hit(head, (sx*.25, -3, HZ-.09), (0, 1, 0)); M.append(spot(.05, 'Blush', q, nn, h=.01, sink=.01, n=10))
        base = Vector((sx*.14, HY-.05, HZ+.26)); pts = [base, base+Vector((sx*.06, -.02, .22)), base+Vector((sx*.18, -.10, .42)), base+Vector((sx*.32, -.16, .52))]
        M.append(tube('feeler', curve(pts, 4), .022, 'Ink', 6)); M += bulb(.07, pts[-1], (sx*.5, -.4, 1), 'Glow_Butter', 'Chrome', 10)
    M.append(tube('smile', curve([(-.09, HY-.27, HZ-.10), (0, HY-.29, HZ-.14), (.09, HY-.27, HZ-.10)], 4), .012, 'Ink', 5))
    # little beacon bulbs on the pad rim
    for i in range(8):
        a = 45*i+22.5
        if abs(((a+90+180) % 360)-180) < 25: continue
        M += bulb(.05, (1.97*math.cos(rad(a)), 1.97*math.sin(rad(a)), Z0), (0, 0, 1), 'Glow_Butter', 'Chrome', 6)
    E = [lambda objs, n=n, p=p, R0=R0: empty(n, p, rot=R0) for n, p, R0 in HE]+[lambda objs: empty('Door', (0, PF-.15, Z0), rot=Matrix())]
    fin('Hive', {'Hive': M}, ao=.6, view=None, empties=E, fp=(1.5,))

# ================================================================ 2. PartyShip_1: disco saucer club
if want('PartyShip_1'):
    reset(); M = []; BALL = []; DZ = 1.05; n = 32
    prof = fillet([(0, -1.05), (1.0, -1.05), (2.3, -.80), (3.4, -.38), (3.98, -.12), (4.06, .04), (3.92, .26), (3.30, .56), (2.45, .95), (2.15, DZ), (0, DZ)], [0, .25, .35, .3, .1, .06, .1, .2, .1, .05, 0], 2)
    def hp(c, nn):
        r = math.hypot(c.x, c.y)
        if r > 3.84 and abs(c.z) < .17: return 'Chrome'
        if c.z < 0: return 'Lilac'
        if 2.55 < r < 3.15 and nn.z < .95: return 'Glow_Butter' if int((math.atan2(c.y, c.x) % TAU)/TAU*n) % 2 == 0 else 'Bubblegum'
        return 'Bubblegum' if r > 2.12 else 'Cream'
    hull = lath('hull', prof, hp, n=n, ang=40); M.append(hull)
    M.append(torus('band', 2.16, .05, 'Chrome', (0, 0, DZ-.005), n=32, k=4))
    # rim marquee, chunky so it reads from far away
    for i in range(16):
        a = 22.5*i+11.25; d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0)); M += bulb(.24, d*4.04, d, GLOWS[i % 4], 'Chrome', 6)
    # dance floor ring: checkered glowing tiles round the mirror ball
    k = 24; FZ = DZ-.05
    floor = lath('floor', [(1.80, FZ), (1.80, FZ+.24), (1.75, FZ+.30), (1.47, FZ+.30), (1.18, FZ+.30), (1.0, FZ+.30), (1.0, FZ)], 'Chrome', n=k, ang=30)
    def fl(c, nn):
        if nn.z < .9: return 'Chrome'
        j = int((math.atan2(c.y, c.x) % TAU)/TAU*k); ring = 0 if math.hypot(c.x, c.y) > 1.47 else 1
        return ('Glow_Pink', 'Glow_Sky', 'Glow_Mint', 'Glow_Lilac')[(j//2+ring) % 4] if (j+ring) % 2 == 0 else 'White'
    paint(floor, fl); M.append(floor)
    # mirror ball (spins about Z): flat-shaded facets, a few glinting tiles
    BR = 1.15; BZ = FZ+.30+BR*.72
    ball = sphere('ball', BR, 'Chrome', (0, 0, 0), u=24, v=14); flat(ball)
    random.seed(7)
    paint(ball, lambda c, nn: 'Glow_White' if random.random() < .07 else ('ChromePink' if random.random() < .2 else 'Chrome'))
    xform(ball, (0, 0, BZ)); BALL.append(ball)
    BALL.append(cyl('hang', .07, .30, 'Chrome', (0, 0, BZ+BR+.1), bv=.01, n=8)); BALL += bulb(.12, (0, 0, BZ+BR+.25), (0, 0, 1), 'Glow_Pink', 'Chrome', 8)
    # headlights at the front, a big swept tail fin at the back
    for sx in (-1, 1): M += bulb(.17, (sx*.95, -3.92, .10), (sx*.25, -1, .05), 'Glow_White', 'Chrome', 8)
    fo = fillet([(0, -.2), (1.0, -.2), (1.75, 1.25), (1.80, 1.45), (1.55, 1.48), (.35, .70), (0, .55)], [0, .1, .25, .1, .12, .25, 0], 2)
    fin_ = prism('fin', fo, .22, 'Mint', bv=.07, seg=2); xform(fin_, rot=(0, 0, 90)); xform(fin_, (0, 2.15, .82)); M.append(fin_)
    M += bulb(.13, (0, 3.83, 2.30), (0, .3, 1), 'Glow_Pink', 'Chrome', 8)
    # speaker stacks either side of the floor
    for sx in (-1, 1):
        sp = [box('spk', (.70, .55, .95), 'Plum', (0, 0, 0), bv=.09, seg=2)]
        for z, r in ((.18, .22), (-.24, .15)):
            sp.append(lath('cone', [(r*1.1, .0), (r*1.1, -.025), (r, -.035), (r*.35, .04), (0, .02)], lambda c, nn, r=r: 'Glow_Lilac' if math.hypot(c.x, c.y) > r*.98 else 'Chrome', (0, -.28, z), (90, 0, 0), n=12))
        place(sp, rot=(0, 0, sx*-30)); place(sp, (sx*2.05, -.75, DZ+.42)); M += sp
    # underside: a glowing thruster ring and disco spotlights
    M.append(torus('thr', .78, .10, 'Glow_Lilac', (0, 0, -1.04), n=24, k=4))
    M.append(sphere('core', .55, 'Chrome', (0, 0, -1.02), scale=(1, 1, .45), u=16, v=8))
    for i in range(4):
        a = 90*i+45; p = Vector((2.5*math.cos(rad(a)), 2.5*math.sin(rad(a)), -.77)); M += bulb(.20, p, (math.cos(rad(a))*.4, math.sin(rad(a))*.4, -1), GLOWS[i % 4], 'Chrome', 8)
    shipfin('PartyShip_1', {'PartyShip_1': M, 'MirrorBall': BALL}, hull, pivots={'MirrorBall': (0, 0, BZ)}, ao=.8)

# ================================================================ 3. PartyShip_2: rocket party bus
if want('PartyShip_2'):
    reset(); M = []; L = 7.6
    bp = fillet([(0, 0), (.72, 0), (.98, .14), (1.14, .5), (1.2, 1.05), (1.2, 5.3), (1.13, 5.95), (.96, 6.55), (.70, 7.05), (.38, 7.42), (0, 7.6)], [0, .05, .12, .25, .3, .3, .3, .3, .2, .15, 0], 2)
    def R_(z):
        for (r0, z0), (r1, z1) in zip(bp, bp[1:]):
            if z0 <= z <= z1 and z1 > z0: return r0+(r1-r0)*(z-z0)/(z1-z0)
        return bp[-1][0] if z > L/2 else bp[0][0]
    def bpick(c, n):
        a = math.degrees(math.atan2(c.y, c.x))
        if 6.0 < c.z < 6.75 and 40 < a < 140: return 'Visor'
        if c.z < .95: return 'Bubblegum'
        if c.z > 5.62: return 'Butter'
        if 1.85 > c.z > 1.55: return 'Butter'
        return 'Sky'
    hull = lath('hull', bp, bpick, n=20, ang=40); LW([hull]); M.append(hull)
    M += LW([torus('b1', 1.205, .05, 'Chrome', (0, 0, .95), n=24, k=3), torus('b2', 1.17, .05, 'Chrome', (0, 0, 5.62), n=24, k=3)])
    noz = lath('noz', fillet([(.58, .06), (.62, -.05), (.72, -.42), (.84, -.70), (.80, -.76), (.62, -.50), (.52, -.22), (0, -.22)], [0, .03, .1, .04, .03, .1, .05, 0], 1), 'Chrome', n=12)
    flame = lath('flame', [(0, -.24), (.5, -.26), (.58, -.55), (.50, -.95), (.28, -1.30), (0, -1.48)], lambda c, n: 'Glow_Butter' if c.z > -.72 else 'Glow_Pink', n=16, ang=60)
    M += LW([noz, flame])
    # fins (two upper, one keel), each tipped with a glowing ball
    fo = fillet([(.95, 2.55), (1.25, 2.30), (1.85, 1.30), (2.22, .30), (2.30, -.40), (2.02, -.52), (1.62, -.15), (.95, .45)], [0, .15, .4, .3, .12, .12, .25, 0], 1)
    for a in (25, 155, 270):
        f = [prism('fin', fo, .20, 'Mint', bv=.06, seg=1), sphere('ft', .19, 'Glow_Pink', (2.26, 0, -.46), u=8, v=6)]
        place(f, rot=(0, 0, a)); M += LW(f)
    # round lit windows down both sides, headlights, little bus wheels underneath
    for s in (1, -1):
        for k in range(4):
            z = 2.35+k*.62; a = 10 if s > 0 else 170
            M += porthole(.29, W(R_(z), a, z)+RN(a)*.005, RN(a), glass=('Glow_Pink', 'Glow_Sky')[k % 2], n=8)
        a = 10 if s > 0 else 170; dr = [prism('door', rr(.60, .80, .24, .24, 3), .16, 'Bubblegum', bv=.03, seg=1), box('dh', (.05, .04, .16), 'Chrome', (.18, -.09, 0), bv=.015, seg=1)]
        place(dr, rot=(0, 0, 90*s)); place(dr, rot=(0, -10*s, 0)); place(dr, W(1.14, a, 4.95)); M += dr
    for sx in (-1, 1): M += bulb(.14, W(R_(6.45)*.98, 270+sx*45, 6.45), (sx*.55, -.8, -.2), 'Glow_White', 'Chrome', 8)
    for sx in (-1, 1):
        for z in (1.65, 4.75):
            c = W(1.0, 270+sx*36, z)
            M.append(cyl('tyre', .33, .22, 'Rubber', c, (0, 90, 0), bv=.06, seg=1, n=10)); M.append(cyl('hub', .17, .25, 'Chrome', c, (0, 90, 0), bv=0, n=8))
    # balloon bunch tied to a roof ring
    TIE = W(1.2, 90, 3.55)+Vector((0, 0, .06))
    M.append(torus('tie', .14, .045, 'Chrome', TIE, n=12, k=4)); M.append(sphere('bow', .13, 'Bubblegum', TIE+Vector((0, 0, .12)), scale=(1.6, .8, .8), u=10, v=6))
    BL = [((0, 0, 2.75), 'Balloon_Pink'), ((-.78, .25, 2.30), 'Balloon_Sky'), ((.76, -.15, 2.38), 'Balloon_Butter'), ((-.38, -.60, 3.05), 'Balloon_Mint'),
          ((.42, .62, 3.10), 'Balloon_Lilac'), ((.05, .95, 2.15), 'Balloon_Pink')]
    for (x, y, z), m in BL:
        c = TIE+Vector((x, y+.35, z)); r = .48
        M.append(sphere('bal', r, m, c, scale=(1, 1, 1.18), u=12, v=8))
        M.append(lathe('knot', [(.07, -.08), (0, .01)], m, c-Vector((0, 0, r*1.18-.01)), (180, 0, 0), n=6))
        M.append(tube('str', curve([TIE+Vector((0, 0, .12)), TIE+Vector((x*.45, y*.4+.05, z*.45)), c-Vector((0, 0, r*1.18+.06))], 3), .014, 'White', 3))
    # streamers: tied at the nose, rippling back over the body and fluttering free behind the tail
    for a0, m, ph in ((62, 'Bubblegum', 0), (118, 'Butter', 1.7), (-22, 'Lilac', 3.1), (202, 'Coral', 4.4)):
        P, N_ = [], []
        for i in range(22):
            z = 7.25-9.1*i/21; a = a0+(9 if z > 0 else 16)*math.sin(z*1.6+ph)
            r = R_(z)+.08 if z > .1 else R_(.1)+.08+(.1-z)*.22
            P.append(W(r, a, z)); N_.append(RN(a))
        M.append(ribbon('stm', P, N_, .32, m, .02, twist=lambda t: rad(130)*max(0, t-.8)/.2*math.sin(t*20)))
    M.append(sphere('knob', .17, 'Bubblegum', W(0, 90, 7.62), u=10, v=6))
    shipfin('PartyShip_2', {'PartyShip_2': M}, hull, ao=.8)

# ================================================================ 4. PartyShip_3: whale blimp
if want('PartyShip_3'):
    reset(); M = []
    pts = [(0, .0), (.22, .10), (.30, .55), (.42, 1.15), (.66, 1.85), (1.0, 2.6), (1.32, 3.35), (1.52, 4.1), (1.56, 4.8), (1.42, 5.45), (1.08, 5.95), (.62, 6.27), (0, 6.38)]
    prof = [(max(0, p.x), p.y) for p in curve([(r, z, 0) for r, z in pts], 2)]; prof[0] = (0, 0); prof[-1] = (0, 6.38)
    hull = lathe('hull', prof, 'Bubblegum', n=24, angle=60)
    paint(hull, lambda c, n: 'Cream' if -150 < math.degrees(math.atan2(c.y, c.x)) < -30 and 1.25 < c.z < 5.85 else 'Bubblegum')
    def shape(v):
        y = v.y*.84 if v.y < 0 else v.y*1.04
        if v.z < 2.4: y += .55*((2.4-v.z)/2.4)**2
        return Vector((v.x*.96, y, v.z))
    deform(hull, shape)
    flu = fillet([(0, .32), (.55, .16), (1.05, -.12), (1.45, -.45), (1.38, -.66), (.85, -.52), (.35, -.46), (0, -.26)], [0, .2, .25, .15, .1, .2, .2, 0], 2)
    flu = flu+[(-x, z) for x, z in flu[::-1]][1:-1]
    fl = prism('fluke', flu, .17, 'Bubblegum', bv=.06, seg=1); xform(fl, rot=(90, 0, 0)); xform(fl, rot=(-12, 0, 0)); xform(fl, (0, .58, .08)); M.append(fl)
    for sx in (-1, 1):
        fp_ = sphere('flip', 1, 'Bubblegum', (0, 0, 0), scale=(.78, .10, .36), u=10, v=6); xform(fp_, (sx*.62, 0, 0)); xform(fp_, rot=(0, sx*22, 0)); xform(fp_, rot=(0, 0, -sx*28)); xform(fp_, (sx*1.15, -.66, 4.65)); M.append(fp_)
    LW([hull]+M); M.insert(0, hull); bpy.context.view_layer.update()
    # face: big front eyes, blush, a smile
    for sx in (-1, 1):
        p, nn = hit(hull, (sx*.78, -9, .32), (0, 1, 0)); M += eye(.27, p, (nn+Vector((0, -.3, 0))).normalized())
        p, nn = hit(hull, (sx*1.05, -9, -.12), (0, 1, 0)); M.append(spot(.15, 'Blush', p, nn, h=.02, sink=.02, n=12))
    sm = []
    for t in [i/8*2-1 for i in range(9)]:
        p, nn = hit(hull, (t*.55, -9, -.22-.13*(1-t*t)), (0, 1, 0)); sm.append(p+nn*.015)
    M.append(tube('smile', sm, .035, 'Plum', 6))
    # party hat
    p, nn = hit(hull, (0, -4.55, 5), (0, 0, -1))
    hat = lath('hat', [(0, -.08), (.50, -.08), (.52, .0), (.06, 1.05), (0, 1.07)], lambda c, n: 'Sky' if int((math.atan2(c.y, c.x) % TAU)/TAU*8) % 2 else 'Butter', n=24, ang=50)
    hat = [hat, torus('brim', .51, .07, 'Bubblegum', (0, 0, -.02), n=20, k=4), sphere('pom', .17, 'Candy_Mint', (0, 0, 1.12), u=12, v=8)]
    place(hat, rot=(14, 0, 0)); place(hat, p-Vector((0, 0, .05))); M += hat
    # gondola under the belly
    p, nn = hit(hull, (0, -3.45, -5), (0, 0, 1)); GZ = p.z-.55
    g = lath('gond', fillet([(0, -.85), (.22, -.85), (.40, -.6), (.43, 0), (.40, .6), (.22, .85), (0, .85)], [0, .1, .2, .3, .2, .1, 0], 2), lambda c, n: 'Mint' if c.z < -.55 else 'Cream', n=12)
    LW([g]); xform(g, (0, -3.45, GZ)); M.append(g)
    M.append(torus('gt', .435, .03, 'Chrome', (0, -3.45, GZ), (90, 0, 0), n=16, k=4))
    for sx in (-1, 1):
        for k in range(3): M += [o for o in porthole(.11, (sx*.42, -3.95+k*.42, GZ+.06), (sx, 0, 0), glass='Glow_Butter', n=8) if not o.name.startswith('sh') or bpy.data.objects.remove(o)]
    for y in (-3.85, -3.05): M.append(tube('gs', [(0, y, GZ+.35), (0, y, p.z+.25)], .035, 'Chrome', 6))
    # paper-lantern garlands along both flanks
    for sx in (-1, 1):
        anchors = []
        for y in (-4.05, -3.15, -2.25, -1.5):
            q, nn = hit(hull, (sx*4, y, -.25), (-sx, 0, 0)); anchors.append(q-nn*.01)
        for i, (a, b) in enumerate(zip(anchors, anchors[1:])):
            rope = [a.lerp(b, t)+Vector((sx*.10*math.sin(t*math.pi), 0, -.36*math.sin(t*math.pi))) for t in [j/8 for j in range(9)]]
            M.append(tube('rope', rope, .02, 'Rope', 4)); low = rope[4]
            M.append(cyl('ls', .008, .14, 'Rope', low-Vector((0, 0, .07)), bv=0, n=4))
            lp = low-Vector((0, 0, .36)); m = ('Glow_Butter', 'Glow_Mint', 'Glow_Sky')[(i+(sx > 0)) % 3]
            M.append(lath('lan', [(.07, -.25), (.20, -.17), (.26, 0), (.20, .17), (.07, .25)], m, lp, n=8, ang=70))
            M.append(cyl('lc', .10, .06, 'Chrome', lp+Vector((0, 0, .25)), bv=0, n=8)); M.append(cyl('lc', .08, .05, 'Bubblegum', lp-Vector((0, 0, .25)), bv=0, n=8))
    # towed banner behind the tail
    tail = Vector((0, .2, .58)); BY0, BL_, BH = 1.05, 2.5, .78; BZC = .38
    def wave(y): u = (y-BY0)/BL_; return .14*math.sin(u*TAU*1.1)*(.35+.65*u)
    ban = grid('banner', lambda u, v: Vector((wave(BY0+u*BL_), BY0+u*BL_, BZC+(v-.5)*BH)), 20, 2, 'Candy_Butter', thick=.04, offset=0, ang=60, flip=False)
    M.append(ban)
    for z in (BZC+BH/2, BZC-BH/2): M.append(tube('tow', [tail, (0, BY0-.02, z)], .02, 'Rope', 5))
    M.append(cyl('pole', .035, BH+.12, 'Chrome', (0, BY0-.02, BZC), bv=.01, n=8))
    for zz in (BZC+BH/2, BZC-BH/2): M.append(tube('edge', [(wave(BY0+BL_*j/10), BY0+BL_*j/10, zz) for j in range(11)], .035, 'Bubblegum', 4))
    for s in (1, -1):
        tx = decal_text("PARTY!", .44, "Glow_Pink", bv=0, sp=1.08, res=1)
        xform(tx, rot=(0, 0, 90 if s > 0 else -90)); xform(tx, (s*.026, BY0+BL_/2, BZC-.01))
        deform(tx, lambda v: Vector((v.x+wave(v.y), v.y, v.z))); M.append(tx)
    shipfin('PartyShip_3', {'PartyShip_3': M}, hull, ao=.7, unshade=('Candy_Butter',))

# ================================================================ contact sheet
if ONLY is None or 'sheet' in ONLY:
    import shutil; fs = []
    for n in NAMES:
        f = f'{PREV}/{n}.png'
        if os.path.exists(f): c = f'{PREV}/_s_{n}.png'; shutil.copy(f, c); fs.append(c)
    if fs: tile(fs, f'{PREV}/sheet.png', 2)
    fs = []
    for n in NAMES[1:]:
        f = f'{PREV}/{n}_sky40.png'
        if os.path.exists(f): c = f'{PREV}/_s_{n}_sky.png'; shutil.copy(f, c); fs.append(c)
    for n in NAMES[1:]:
        f = f'{PREV}/{n}_night40.png'
        if os.path.exists(f): c = f'{PREV}/_s_{n}_night.png'; shutil.copy(f, c); fs.append(c)
    if fs: tile(fs, f'{PREV}/sheet_sky.png', 3)
for r in REPORT: print('SUMMARY', r[0], r[1], r[2], r[3], tuple(round(x, 2) for x in r[4]), tuple(round(x, 2) for x in r[5]), round(r[6]*2, 2))
