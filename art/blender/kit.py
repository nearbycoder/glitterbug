"""Hero-prop helpers for tools.py, props.py and machines.py: fasteners, hoses, mouldings, cloth, coins, banknotes,
cut gems, lettering, a studio preview, and a first-person preview that poses the real arm rig the way ViewModel.cs does."""
from common import *
import numpy as np
from mathutils import Quaternion
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, '../../game/Assets/Resources/Fonts/Fredoka-Bold.ttf')
OUT = os.environ.get('GB_PREVIEW', '/tmp'); DRAFT = bool(os.environ.get('DRAFT')); ONLY = os.environ.get('ONLY', '').split(',') if os.environ.get('ONLY') else None
def want(n): return ONLY is None or n in ONLY
TAU = 2*math.pi
def rad(a): return math.radians(a)
def polar(r, a, cx=0, cy=0): return (cx+r*math.cos(rad(a)), cy+r*math.sin(rad(a)))

# ---------- mesh basics ----------
def lathe(name, profile, m, loc=(0, 0, 0), rot=(0, 0, 0), n=48, scale=(1, 1, 1), angle=40):
    """common.lathe with reliable facing for open shells: list points bottom, up the outside, over the top, down the inside."""
    V_, F_, R_ = [], [], []
    for r, z in profile:
        R_.append([len(V_)] if r < 1e-5 else list(range(len(V_), len(V_)+n))); V_ += [(0, 0, z)] if r < 1e-5 else [(r*math.cos(TAU*i/n), r*math.sin(TAU*i/n), z) for i in range(n)]
    for a, b in zip(R_, R_[1:]):
        for i in range(n):
            j = (i+1) % n
            if len(a) == 1 and len(b) == 1: continue
            F_.append((a[0], b[j], b[i]) if len(a) == 1 else (a[i], a[j], b[0]) if len(b) == 1 else (a[i], a[j], b[j], b[i]))
    solid = len(R_[0]) == 1 and len(R_[-1]) == 1; return xform(mesh(name, V_, F_, m, angle, solid), loc, rot, scale)
def mesh(name, verts, faces, m, ang=40, recalc=True):
    bm = bmesh.new(); vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        try: bm.faces.new([vs[i] for i in f])
        except ValueError: pass
    if recalc: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); return smooth(link(me, name, m), ang)
def grid(name, fn, nu, nv, m, thick=0, offset=0, ang=50, closed_u=False, bv=0, flip=False):
    """Parametric sheet: fn(u, v) with u, v in 0..1, facing du x dv (flip reverses it); optional thickness makes it a solid."""
    V_, F_ = [], []; w = nu if closed_u else nu+1
    for j in range(nv+1):
        for i in range(w): V_.append(fn(i/nu, j/nv))
    for j in range(nv):
        for i in range(nu): a, b = j*w+i, j*w+(i+1) % w; F_.append((a, b, b+w, a+w)[::-1 if flip else 1])
    o = mesh(name, V_, F_, m, ang, False)
    if thick:
        s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = thick; s.offset = offset; apply_mods(o)
        if bv: bevel(o, bv, 1, 60)
        smooth(o, ang)
    return o
def deform(o, fn):
    for v in o.data.vertices: v.co = fn(v.co.copy())
    o.data.update(); return o
def flat(o):
    for p in o.data.polygons: p.use_smooth = False
    if 'sharp_face' not in o.data.attributes: pass
    return o
def place(objs, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    for o in [objs] if hasattr(objs, 'data') else flatten(objs): xform(o, loc, rot, scale)
    return objs
def disc(r, m, loc=(0, 0, 0), d=(0, 0, 1), n=24):
    """Flat face with inner rings, so baked shading stays clean out to the rim."""
    V_ = [(0, 0, 0)]+[(r*k*math.cos(TAU*i/n), r*k*math.sin(TAU*i/n), 0) for k in (.6, 1) for i in range(n)]; F_ = [(0, 1+i, 1+(i+1) % n) for i in range(n)]+[(1+i, 1+n+i, 1+n+(i+1) % n, 1+(i+1) % n) for i in range(n)]
    return aim(mesh('disc', V_, F_, m, 40, False), loc, d)
def stripes(o, n, pick, m):
    """Paint the sectors of an n-sided lathe for which pick(i) is true in a second material (two tones, no extra triangles)."""
    o.data.materials.append(mat(m))
    for i, p in enumerate(o.data.polygons): p.material_index = 1 if pick(i % n) else 0
    return o
def wrap(o, r, at):
    """Wrap a front-facing part (text, badge) round a cylinder: at(angle in degrees, along, radius) -> point."""
    return deform(o, lambda v: at(v.z/r*180/math.pi, v.x, r-v.y))
def ring(fn, n, axis='Z', start=0, centre=(0, 0, 0)):
    """n copies of fn(i) spun about an axis through centre."""
    P = []; c = Vector(centre)
    for i in range(n):
        q = fn(i); q = q if isinstance(q, (list, tuple)) else [q]; M = Matrix.Translation(c) @ Matrix.Rotation(rad(start)+TAU*i/n, 4, axis) @ Matrix.Translation(-c)
        for o in q: o.data.transform(M); P.append(o)
    return P
def aim(o, loc, d, roll=0):
    """Point an object's local +Z along d and move it to loc."""
    q = Vector(d).to_track_quat('Z', 'Y').to_matrix().to_4x4(); o.data.transform(Matrix.Translation(Vector(loc)) @ q @ Matrix.Rotation(rad(roll), 4, 'Z')); o.data.update(); return o
def aims(objs, loc, d, roll=0):
    for o in objs: aim(o, loc, d, roll)
    return objs

# ---------- sweeps ----------
def sweep(name, path, prof, m, closed=False, up=(0, 0, 1), scale=None, twist=None, ang=40, caps=True, pclosed=True, side=None):
    """Sweep a 2D profile (side, up) along a polyline keeping 'up' as steady as possible. Mitred, so it makes straps and frames."""
    P = [Vector(p) for p in path]; N = len(P); U = Vector(up); R_ = []; V_ = []; F_ = []; k = len(prof)
    for i, p in enumerate(P):
        a = P[(i-1) % N] if closed or i else None; b = P[(i+1) % N] if closed or i < N-1 else None
        d0 = (p-a).normalized() if a is not None else None; d1 = (b-p).normalized() if b is not None else None
        t = (d0 or d1) if d0 is None or d1 is None else ((d0+d1).normalized() if (d0+d1).length > 1e-6 else d1)
        mit = 1.0 if d0 is None or d1 is None else 1/max(.35, t.dot(d1)); s = t.cross(U)
        s = Vector(side) if side else s.normalized() if s.length > 1e-5 else Vector((1, 0, 0)); u = s.cross(t).normalized(); sc = scale(i/(N-1 if not closed else N)) if scale else 1
        if twist: q = Quaternion(t, twist(i/max(1, N-1))); s, u = q @ s, q @ u
        # widen only the axis lying in the bend plane
        bend = (d1-d0) if d0 is not None and d1 is not None else Vector(); bs = abs(bend.normalized().dot(s)) if bend.length > 1e-6 else 0
        ms, mu = 1+(mit-1)*bs, 1+(mit-1)*(1-bs)
        V_ += [p+s*(x*sc*ms)+u*(y*sc*mu) for x, y in prof]
    for i in range(N if closed else N-1):
        for j in range(k if pclosed else k-1): a, b = i*k+j, i*k+(j+1) % k; c = (i+1) % N*k; F_.append((a, b, c+(j+1) % k, c+j))
    if caps and not closed and pclosed: F_ += [tuple(range(k))[::-1], tuple((N-1)*k+j for j in range(k))]
    return mesh(name, V_, F_, m, ang)
def strap(name, path, w, t, m, closed=False, up=(0, 0, 1), e=None, **kw):
    """Flat strap with softened edges."""
    e = e or t*.45; h = w/2; return sweep(name, path, [(-h, t/2-e), (-h+e, t/2), (h-e, t/2), (h, t/2-e), (h, -t/2+e), (h-e, -t/2), (-h+e, -t/2), (-h, -t/2+e)], m, closed, up, **kw)
def curve(pts, k=6, closed=False):
    """Catmull-Rom resample."""
    P = [Vector(p) for p in pts]; N = len(P); Q = []
    for i in range(N if closed else N-1):
        p0 = P[(i-1) % N] if closed or i else P[0]; p1 = P[i]; p2 = P[(i+1) % N]; p3 = P[(i+2) % N] if closed or i+2 < N else P[-1]
        for s in range(k): t = s/k; Q.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t**3))
    if not closed: Q.append(P[-1])
    return Q
def along(path, n, closed=False, ends=False):
    """n evenly spaced (point, tangent) along a polyline."""
    P = [Vector(p) for p in path]+([Vector(path[0])] if closed else []); L = [0]
    for a, b in zip(P, P[1:]): L.append(L[-1]+(b-a).length)
    R_ = []
    for i in range(n):
        d = L[-1]*(i/(n if closed else n-1) if closed or ends else (i+.5)/n); k = min(len(P)-2, max(0, next((j for j in range(len(P)-1) if L[j+1] >= d-1e-9), len(P)-2)))
        R_.append((P[k].lerp(P[k+1], (d-L[k])/max(1e-9, L[k+1]-L[k])), (P[k+1]-P[k]).normalized()))
    return R_
def hose(name, pts, r, m, ribs=30, depth=.14, n=12, taper=None, k=8):
    """Corrugated hose: fat rings with pinched valleys."""
    Q = along(curve(pts, k), ribs*3+1, ends=True); rr = []
    for i, _ in enumerate(Q): t = i/(len(Q)-1); rr.append(r*(1-depth if i % 3 == 0 else 1)*(taper(t) if taper else 1))
    return tube(name, [q[0] for q in Q], r, m, n, radii=rr)
def stitches(path, n, m, l=.010, r=.0016, up=(0, 0, 1), closed=False, lift=0):
    P = []
    for p, t in along(path, n, closed): o = box('st', (r*2, l, r*1.6), m, bv=r*.7, seg=1); s = t.cross(Vector(up)).normalized(); u = s.cross(t); M = Matrix((s, t, u)).transposed().to_4x4(); o.data.transform(Matrix.Translation(p+u*lift) @ M); P.append(o)
    return P
def frame(name, outline, prof, m, y=0, ang=40):
    """Moulding round a closed XZ outline. prof: (outwards, towards viewer)."""
    return sweep(name, [(x, y, z) for x, z in outline], [(a, b) for a, b in prof], m, True, up=(0, -1, 0), ang=ang)

def wedge(r0, r1, a0, a1, depth, m, loc=(0, 0, 0), k=3, bv=0, seg=1, gap=0):
    """Sector of a ring in the XZ plane, angles from +X towards +Z. gap: parallel-sided groove left between neighbours."""
    g0, g1 = math.degrees(gap/2/max(r0, 1e-4)) if r0 > 1e-4 else 0, math.degrees(gap/2/r1)
    return prism('wd', [polar(r1, a0+g1+(a1-a0-2*g1)*i/k) for i in range(k+1)]+([polar(r0, a1-g0-(a1-a0-2*g0)*i/k) for i in range(k+1)] if r0 > 1e-4 else [(0, 0)]), depth, m, loc, bv=bv, seg=seg)
def arctext(s, r, h, depth, m, centre=(0, 0, 0), mid=90, sp=1.0, **kw):
    """Letters set round a circle in the XZ plane, reading clockwise."""
    o = text(s, h, depth, m, sp=sp, **kw); c = Vector(centre)
    def f(v): a = rad(mid)-v.x/r; q = r+v.z; return Vector((c.x+q*math.cos(a), c.y+v.y, c.z+q*math.sin(a)))
    return deform(o, f)

# ---------- fasteners ----------
def rivet(r, loc, d=(0, -1, 0), m='Brass', n=8, h=.55): return aim(lathe('rv', [(r, -r*.3), (r, r*.12), (r*.72, r*h*.8), (0, r*h)], m, n=n, angle=60), loc, d)
def screw(r, loc, d=(0, -1, 0), m='Steel', slot='Gunmetal', roll=25, cross=False, n=12):
    P = [lathe('sc', [(r, -r*.4), (r, r*.16), (r*.84, r*.36), (0, r*.40)], m, n=n, angle=35)]+[box('sl', (r*1.45, r*.26, r*.10), slot, (0, 0, r*.375), (0, 0, a), 0) for a in ((0, 90) if cross else (0,))]
    return aims(P, loc, d, roll)
def hexbolt(r, loc, d=(0, -1, 0), m='Steel', washer=None, roll=12):
    P = [lathe('hx', [(r, -r*.1), (r, r*.62), (r*.84, r*.80), (0, r*.80)], m, n=6, angle=20)]
    if washer: P.append(lathe('ws', [(r*1.42, -r*.2), (r*1.42, r*.16), (r*.9, r*.2)], washer, n=12, angle=30))
    return aims(P, loc, d, roll)
def bulb(r, loc, d=(0, -1, 0), m='Glow_Butter', sock='Brass', n=10):
    """(socket, lamp) for marquee lights."""
    return aim(lathe('bs', [(r*1.35, -r*.5), (r*1.38, r*.10), (r*1.16, r*.30), (r*.95, r*.12)], sock, n=n, angle=50), loc, d), aim(lathe('bl', [(r*.98, 0), (r, r*.35), (r*.72, r*.92), (0, r*1.12)], m, n=n, angle=80), loc, d)
def knurl(name, r, h, m, n=24, depth=.07, loc=(0, 0, 0), rot=(0, 0, 0), bv=.1):
    """Grippy fluted knob body."""
    rs = [r*(1-(depth if i % 2 else 0)) for i in range(n*2)]; V_, F_ = [], []; e = h*bv; k = n*2
    for z, s in ((-h/2, .93), (-h/2+e, 1), (h/2-e, 1), (h/2, .93)): V_ += [(rs[i]*s*math.cos(TAU*i/k), rs[i]*s*math.sin(TAU*i/k), z) for i in range(k)]
    for j in range(3): F_ += [(j*k+i, j*k+(i+1) % k, (j+1)*k+(i+1) % k, (j+1)*k+i) for i in range(k)]
    F_ += [tuple(range(k))[::-1], tuple(3*k+i for i in range(k))]; return xform(mesh(name, V_, F_, m, 32), loc, rot)

# ---------- lettering, money, jewels ----------
def text(s, h, depth, m, loc=(0, 0, 0), rot=(0, 0, 0), bv=0, sp=1.04, res=2, align='CENTER', offset=0):
    """Front-facing (-Y) letters, centred, cap height roughly h."""
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = s; cu.font = bpy.data.fonts.load(FONT, check_existing=True); cu.size = h/.70; cu.extrude = depth/2; cu.bevel_depth = bv; cu.bevel_resolution = 0; cu.offset = -bv*.85+offset; cu.align_x = align; cu.align_y = 'CENTER'; cu.resolution_u = res; cu.space_character = sp
    o = bpy.data.objects.new('t', cu); bpy.context.scene.collection.objects.link(o); active(o); bpy.ops.object.convert(target='MESH'); o = bpy.context.object; me = o.data
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bm.to_mesh(me); bm.free()
    me.transform(Matrix.Rotation(rad(90), 4, 'X')); me.materials.clear(); me.materials.append(mat(m)); xform(o, loc, rot); return smooth(o, 30)
def star(r, r2=None, n=5, a0=90): r2 = r2 or r*.45; return [polar(r if i % 2 == 0 else r2, a0+180*i/n) for i in range(n*2)]
def coin(r, t, m='Gold', mark='$', mm=None, loc=(0, 0, 0), rot=(0, 0, 0), n=20, detail=1):
    """Rimmed coin lying flat (Z up), struck on both faces when detail > 1."""
    h = t/2; P = [lathe('cn', [(0, -h*.45), (r*.80, -h*.45), (r*.86, -h), (r*.96, -h), (r, -h*.55), (r, h*.55), (r*.96, h), (r*.86, h), (r*.80, h*.45), (0, h*.45)], m, n=n, angle=50)]
    if detail:
        for s in (1, -1)[:detail]: g = text(mark, r*.95, h*1.0, mm or m, res=1); xform(g, (0, 0, s*h*.45), (-90 if s > 0 else 90, 0, 0)); P.append(g)
    return place(P, loc, rot)
def bill(w=.16, h=.07, bend=None, lod=0, m='Money', m2='Paper', loc=(0, 0, 0), rot=(0, 0, 0), t=.0009):
    """Two-sided banknote facing -Y. The print is done with per-face materials, so it costs no extra geometry. bend: fn(Vector) -> Vector."""
    if lod == 0: X, Z = [0, .09, .36, .64, .91, 1], [0, .19, .81, 1]
    else: X, Z = [0, .045, .085, .30, .345, .40, .60, .655, .70, .915, .955, 1], [0, .095, .18, .34, .66, .82, .905, 1]
    nx, nz = len(X)-1, len(Z)-1
    def ink(i, j):
        e = min(i, nx-1-i, j, nz-1-j)
        if lod == 0: return 0 if e == 0 or i == 2 else 1
        if e < 2: return e
        if 4 <= i <= 6: return 1 if 3 <= j <= 3 or i == 5 else 0
        return 1 if j == 3 and i in (2, 8) else 0
    V_, F_, I_ = [], [], []
    for s in (-1, 1):
        o = len(V_); V_ += [((x-.5)*w, s*t/2, (z-.5)*h) for z in Z for x in X]
        for j in range(nz):
            for i in range(nx): a = o+j*(nx+1)+i; q = (a, a+1, a+nx+2, a+nx+1); F_.append(q if s < 0 else q[::-1]); I_.append(ink(i, j))
    if bend: V_ = [bend(Vector(v)) for v in V_]
    me = bpy.data.meshes.new('bill'); me.from_pydata(V_, [], F_); me.materials.append(mat(m)); me.materials.append(mat(m2)); me.polygons.foreach_set('material_index', I_); me.update(); o = bpy.data.objects.new('bill', me); bpy.context.scene.collection.objects.link(o); return xform(smooth(o, 60), loc, rot)
def curl(r, axis='x'):
    """Bend function: wraps a bill round a cylinder of radius r."""
    return lambda v: Vector((r*math.sin(v.x/r), v.y*math.cos(v.x/r)+r*(1-math.cos(v.x/r)), v.z))
def gem(r, m='Gem_Clear', n=8, h=1.15, loc=(0, 0, 0), rot=(0, 0, 0), table=.56):
    """Round brilliant: table, star and kite crown facets, girdle, pavilion. Flat shaded; culet points down."""
    V_, F_ = [], []; def_ = lambda rr, z, off, k: [(rr*r*math.cos(TAU*(i+off)/k), rr*r*math.sin(TAU*(i+off)/k), z*r) for i in range(k)]
    T = def_(table, .34, 0, n); S = def_(.80, .22, .5, n); G = def_(1, .03, 0, n*2); G2 = def_(1, -.03, 0, n*2); L = def_(.52, -.46*h, 0, n); V_ = T+S+G+G2+L+[(0, 0, -.90*h*r)]
    t, s, g, g2, l, c = 0, n, 2*n, 4*n, 6*n, 7*n; F_.append(tuple(range(n)))
    for i in range(n):
        j = (i+1) % n; a, b, d = g+2*i, g+2*i+1, g+(2*i+2) % (2*n)
        F_ += [(t+i, s+i, t+j), (t+i, a, s+i), (s+i, a, b), (s+i, b, d), (t+j, s+i, d)]   # star, kite halves and upper girdle
        a2, b2, d2 = a+2*n, b+2*n, d+2*n; F_ += [(a, a2, b2, b), (b, b2, d2, d), (a2, l+i, b2), (b2, l+i, l+j), (b2, l+j, d2), (l+i, c, l+j)]
    return xform(flat(mesh('gem', V_, F_, m, 0)), loc, rot)
def dial(r, loc, d=(0, -1, 0), roll=0, bez='Brass', face='Cream', needle=40, red=True, depth=None, ticks=9, n=28, red_m='Coral', glass=None):
    """Pressure gauge: stepped bezel, face, red arc, ticks, needle and hub. Faces d; 'up' follows roll."""
    h = depth or r*.5; P = [lathe('gz', [(r*.9, -h), (r*1.0, -h*.9), (r*1.02, -r*.06), (r*1.10, 0), (r*1.10, r*.10), (r*1.0, r*.19), (r*.90, r*.16), (r*.86, r*.04)], bez, n=n, angle=45), disc(r*.89, face, (0, 0, r*.055), n=n)]
    def arcp(r0, r1, a0, a1, k, m, z): return prism('ga', [polar(r0, a0+(a1-a0)*i/k) for i in range(k+1)]+[polar(r1, a1+(a0-a1)*i/k) for i in range(k+1)], r*.03, m, bv=0)
    Q = []
    if red: Q.append(arcp(r*.60, r*.76, -35, 25, 5, red_m, 0))
    for i in range(ticks): a = -35+250*i/(ticks-1); o = prism('gt', rrect(r*.05, r*(.20 if i % 2 == 0 else .12), r*.01, 1), r*.04, 'Ink', bv=0); xform(o, (0, 0, r*.68)); xform(o, rot=(0, 90-a, 0)); Q.append(o)
    nd = prism('gn', [(-r*.055, -r*.20), (r*.055, -r*.20), (r*.02, r*.66), (-r*.02, r*.66)], r*.05, 'Coral', bv=0); xform(nd, (0, -r*.05, 0), (0, needle, 0)); Q.append(nd)
    for o in Q: xform(o, rot=(-90, 0, 0)); xform(o, (0, 0, r*.07))     # XZ plane -> facing +Z
    P += Q+[cyl('gh', r*.12, r*.10, bez, (0, 0, r*.13), n=12, bv=r*.02, seg=1)]
    return aims(P, loc, d, roll)
def chain(path, n, r, m, w=.28, k=5, seg=10):
    P = []
    for i, (p, t) in enumerate(along(path, n, ends=True)):
        o = torus('ln', r, r*w, m, n=seg, k=k, scale=(1.45, 1, 1)); ref = Vector((0, 0, 1)) if abs(t.z) < .9 else Vector((0, 1, 0)); s = t.cross(ref).normalized(); u = t.cross(s); M = Matrix((t, s, u)).transposed().to_4x4()
        o.data.transform(Matrix.Translation(p) @ M @ Matrix.Rotation(rad(90*(i % 2)+12), 4, 'X')); P.append(o)
    return P

# ---------- finishing ----------
def tris(objs): return sum(len(p.vertices)-2 for o in objs for p in o.data.polygons)
def weighted(o):
    """Area-weighted normals: flat panels shade flat right up to their bevels."""
    w = o.modifiers.new('wn', 'WEIGHTED_NORMAL'); w.keep_sharp = True; w.weight = 50; w.thresh = .01; return apply_mods(o)
def pack(groups, pivots=None, wn=True):
    """{name: [parts]} -> joined meshes, optionally re-pivoted."""
    objs = []
    if os.environ.get('TRIS'):
        from collections import Counter
        c = Counter()
        for p in groups.values():
            for o in flatten(p): c[o.name.split('.')[0]] += tris([o])
        print('TRIS', c.most_common(30))
    for n, p in groups.items():
        o = join([q for q in flatten(p)], n)
        if pivots and n in pivots: v = Vector(pivots[n]); o.data.transform(Matrix.Translation(-v)); o.location = v
        if wn: weighted(o)
        objs.append(o)
    bpy.context.view_layer.update(); return objs
def flatten(p):
    for q in p:
        if isinstance(q, (list, tuple)): yield from flatten(q)
        elif q is not None: yield q
def ship(name, objs, sub='Props'):
    if DRAFT: print(f'DRAFT {name} tris={tris(objs)}')
    else: export(name, objs, sub)
def studio():
    """Softbox world so metal has something to reflect."""
    sc = bpy.context.scene; w = bpy.data.worlds.get('studio')
    if w: sc.world = w; return
    w = bpy.data.worlds.new('studio'); sc.world = w; w.use_nodes = True; nt = w.node_tree; L = nt.links; bg = nt.nodes['Background']; tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sep.inputs[0])
    r = nt.nodes.new('ShaderNodeValToRGB'); mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -1; L.new(sep.outputs['Z'], mr.inputs['Value']); L.new(mr.outputs[0], r.inputs[0]); e = r.color_ramp.elements; e[0].position = .30; e[0].color = (.030, .016, .030, 1); e[1].position = 1; e[1].color = (.75, .72, .80, 1)
    for p, c in ((.47, (.10, .06, .085, 1)), (.53, (.34, .23, .24, 1)), (.66, (.30, .24, .30, 1)), (.74, (1.5, 1.25, 1.0, 1)), (.86, (1.5, 1.3, 1.1, 1)), (.90, (.35, .33, .42, 1))): q = e.new(p); q.color = c
    L.new(r.outputs[0], bg.inputs[0]); lp = nt.nodes.new('ShaderNodeLightPath'); mx = nt.nodes.new('ShaderNodeMixShader'); b2 = nt.nodes.new('ShaderNodeBackground'); b2.inputs[0].default_value = srgb('#5C4658'); b2.inputs[1].default_value = .55; bg.inputs[1].default_value = .85; L.new(lp.outputs['Is Camera Ray'], mx.inputs[0]); L.new(bg.outputs[0], mx.inputs[1]); L.new(b2.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], nt.nodes['World Output'].inputs[0])
def shoot(path, cam, look, lens=50, size=(900, 700), key=1.0, fov=None, floor=None):
    """preview() with studio reflections, soft key, cool fill and warm rim."""
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE'; studio(); T = []; d = (Vector(cam)-Vector(look)).length
    for m in bpy.data.materials: m.use_backface_culling = True     # Unity culls back faces, so the preview must too
    g = bpy.data.materials.get('Glass')
    if g: g.surface_render_method = 'BLENDED'; g.use_backface_culling = True; g.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .13
    for p, en, s, c in (((-.7, -.6, 1.0), 20, .5, (1, .93, .82)), ((1.0, -.2, .5), 8, .6, (.75, .85, 1)), ((.2, 1.0, .9), 20, .4, (1, .8, .75))):
        l = bpy.data.lights.new('l', 'AREA'); l.energy = en*d*d*key; l.size = s*d; l.color = c; o = bpy.data.objects.new('l', l); sc.collection.objects.link(o); f = Vector(look)-Vector(cam); a = math.atan2(f.x, f.y); o.location = Vector(look)+Matrix.Rotation(-a, 3, 'Z') @ Vector(p)*d; o.rotation_euler = (Vector(look)-o.location).to_track_quat('-Z', 'Y').to_euler(); T.append(o)
    if floor is not None: T.append(box('floor', (40, 40, .02), 'Stone_Warm', (0, 0, floor-.01), bv=0))
    c = bpy.data.cameras.new('c'); c.lens = lens; c.clip_start = .004; co = bpy.data.objects.new('c', c); sc.collection.objects.link(co); co.location = cam; co.rotation_euler = (Vector(look)-Vector(cam)).to_track_quat('-Z', 'Y').to_euler(); sc.camera = co; T.append(co)
    if fov: c.sensor_fit = 'VERTICAL'; c.angle = rad(fov)
    sc.render.resolution_x, sc.render.resolution_y = size; sc.render.resolution_percentage = 100; sc.render.film_transparent = False; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.filepath = path; sc.render.image_settings.file_format = 'PNG'; bpy.ops.render.render(write_still=True)
    for o in T: bpy.data.objects.remove(o)
def sheet(name, views, size=(800, 640), **kw):
    """Several views tiled into one PNG. views: [(cam, look[, lens])]."""
    fs = []
    for i, v in enumerate(views): f = f'{OUT}/_{name}{i}.png'; shoot(f, v[0], v[1], v[2] if len(v) > 2 else 50, size, **kw); fs.append(f)
    tile(fs, f'{OUT}/{name}.png')
def tile(fs, out, cols=None):
    ims = []
    for f in fs: im = bpy.data.images.load(f, check_existing=False); a = np.empty(im.size[0]*im.size[1]*4, np.float32); im.pixels.foreach_get(a); ims.append(a.reshape(im.size[1], im.size[0], 4)); bpy.data.images.remove(im); os.remove(f)
    n = len(ims); c = cols or (1 if n == 1 else 2 if n in (2, 4) else 3); rows = [ims[i:i+c] for i in range(0, n, c)]
    while len(rows[-1]) < c: rows[-1].append(np.zeros_like(ims[0]))
    A = np.concatenate([np.concatenate(r, 1) for r in rows[::-1]], 0); im = bpy.data.images.new('s', A.shape[1], A.shape[0]); im.pixels.foreach_set(A.ravel()); im.filepath_raw = out; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)

# ---------- first-person preview: a port of ViewModel.Arm.Pose ----------
C = Matrix(((-1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))); Ci = C.inverted()     # Unity camera space <-> Blender
def uE(x, y, z): return Matrix.Rotation(rad(y), 4, 'Y') @ Matrix.Rotation(rad(x), 4, 'X') @ Matrix.Rotation(rad(z), 4, 'Z')
def uLook(f, u):
    f = Vector(f).normalized(); x = Vector(u).cross(f).normalized(); y = f.cross(x); return Matrix((x, y, f)).transposed().to_4x4()
class Arm:
    N = ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky')
    def __init__(s, left=False, path=None):
        before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=path or os.path.join(MODELS, 'Player', 'Rig_Arm.fbx')); new = [o for o in bpy.data.objects if o not in before]; s.left = left
        s.ob = next(o for o in new if o.type == 'MESH'); arm = next(o for o in new if o.type == 'ARMATURE'); bpy.context.view_layer.update(); X = Matrix.Diagonal((-1 if left else 1, 1, 1, 1))
        s.rest = [X @ Ci @ s.ob.matrix_world @ v.co for v in s.ob.data.vertices]; s.J = {b.name: X @ Ci @ arm.matrix_world @ b.head_local for b in arm.data.bones}; names = [g.name for g in s.ob.vertex_groups]
        s.w = [[(names[g.group], g.weight) for g in v.groups if g.weight > 1e-3] for v in s.ob.data.vertices]; s.ob.modifiers.clear(); s.ob.parent = None; s.ob.matrix_world = Matrix(); s.parent = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
        for o in new:
            if o is not s.ob: bpy.data.objects.remove(o)
        if not left: pass
        else: s.ob.data.flip_normals()
    def pose(s, palm, rot, elbow, scale, curl, thumb):
        palm = Vector(palm); wrist = palm-rot.to_3x3() @ Vector((0, 0, .085*scale)); d = (wrist-Vector(elbow)).normalized(); rr = uLook(d, rot.to_3x3() @ Vector((0, 1, 0))+Vector((0, .25, 0))); W = s.J['Hand']; M = {}
        root = Matrix.Translation(wrist) @ rr @ Matrix.Scale(scale, 4) @ Matrix.Translation(-W); hand = Matrix.Translation(wrist) @ rot @ Matrix.Scale(scale, 4) @ Matrix.Translation(-W)
        def get(n):
            if n in M: return M[n]
            if n == 'Hand': r = hand
            elif n[:-1] in s.N:
                k = s.N.index(n[:-1]); j = int(n[-1])-1; a = thumb*(30 if j == 0 else 38) if k == 0 else curl*(62, 82, 58)[j]*(1+(k-2)*.05)
                ax = (Matrix.Rotation(rad(50 if s.left else -50), 3, 'Z') @ Vector((.75, -.65 if s.left else .65, 0))).normalized() if k == 0 else Vector((1, 0, 0)); p = s.J[n]
                r = get(s.parent[n]) @ Matrix.Translation(p) @ Matrix.Rotation(rad(a), 4, ax) @ Matrix.Translation(-p)
            else: r = root
            M[n] = r; return r
        for v, p, w in zip(s.ob.data.vertices, s.rest, s.w):
            t = sum(x for _, x in w) or 1; q = Vector((0, 0, 0))
            for n, x in w: q += (get(n) @ p)*(x/t)
            v.co = C @ q if w else C @ (root @ p)
        s.ob.data.update()
def hold(objs, p, q, s):
    """Put a tool in Unity camera space (local position, rotation, scale)."""
    M = C @ Matrix.Translation(Vector(p)) @ q @ Matrix.Scale(s, 4) @ Ci
    for o in objs: o.matrix_world = M @ o.matrix_world
    return M
ER, EL, HS = (.46, -.62, -.02), (-.46, -.62, -.02), 1.22
def fp(name, tool, objs, size=(1280, 720), fov=75, extra=()):
    """Render what the player sees. tool: Bucket, Shovel or Vacuum, same numbers as ViewModel.cs at rest."""
    R, L = Arm(), Arm(True); V3 = Vector
    def at(p, q, o): return V3(p)+q.to_3x3() @ V3(o)
    if tool == 'Bucket': p, q, s = (.24, -.13, .52), uE(4, -8, 4), .80; R.pose(at(p, q, (0, .028, -.01)), uE(14, -6, 0) @ Quaternion().slerp(q.to_quaternion(), .35).to_matrix().to_4x4(), ER, HS, .92, .8); L.pose((-.40, -.55, .36), uE(0, 14, -10), EL, HS, .3, .1)
    if tool == 'Shovel': p, q, s = (.40, -.30, .40), uE(7, -42, 14), .92; R.pose(at(p, q, (0, .022, -.012)), q @ uE(12, 0, 0), ER, HS, .95, .9); L.pose(at(p, q, (-.026, 0, .50)), q @ uLook((.35, .94, .1), (-.94, .35, 0)), (-.22, -.80, .30), HS, .92, .7)
    if tool == 'Vacuum': p, q, s = (.27, -.155, .50), uE(4, -17, 3), .86; R.pose(at(p, q, (.005, .032, -.005)), q @ uLook((-.72, -.08, .69), (.1, 1, 0)), (.58, -.46, -.05), HS, .9, .7); L.pose(at(p, q, (-.14, -.14, .26)), q @ uLook((.45, .30, .84), (-.80, .55, .1)), (-.42, -.72, .02), HS, .45, .2)
    M = hold(objs, p, q, s); shoot(f'{OUT}/{name}.png', (0, 0, 0), (0, -1, -.0001), size=size, fov=fov)
    for i, (cam, look) in enumerate(extra): shoot(f'{OUT}/{name}_x{i}.png', M @ V3(cam), M @ V3(look), 50, (900, 700))
    return M
def gallery(name, objs, cams=None, size=(520, 460), lens=50, d=.62, look=(0, 0, 0), cols=3, **kw):
    """Each object alone, from a flattering three-quarter view, tiled."""
    fs = []
    for i, o in enumerate(objs):
        for q in objs: q.hide_render = q is not o
        c, l = (cams or {}).get(o.name, (None, None)); l = l or look; f = f'{OUT}/_{name}{i}.png'; shoot(f, c or (l[0]+d*.42, l[1]-d*.86, l[2]+d*.30), l, lens, size, **kw); fs.append(f)
    for q in objs: q.hide_render = False
    tile(fs, f'{OUT}/{name}.png', cols)
def around(o, r, a0=0, z0=0):
    """Wrap a front-facing part round the Z axis. r: radius, or fn(height) for cones; a0: degrees from the front."""
    f = r if callable(r) else (lambda z: r)
    def g(v): R = f(v.z+z0); a = rad(a0)+v.x/R; R -= v.y; return Vector((R*math.sin(a), -R*math.cos(a), v.z+z0))
    return deform(o, g)
def stick(surf, o, p, roll=0, lift=0):
    """Lay a front-facing badge on the nearest spot of a surface, upright unless rolled."""
    _, q, n, _ = surf.closest_point_on_mesh(Vector(p)); u = (Vector((0, 0, 1))-n*n.z).normalized(); s = u.cross(n).normalized()
    xform(o, rot=(0, roll, 0)); M = Matrix((s, -n, u)).transposed().to_4x4(); o.data.transform(Matrix.Translation(q+n*lift) @ M); return o
def solo(path, o, objs, *a, **kw):
    """Render one object of a set on its own."""
    h = [q.hide_render for q in objs]
    for q in objs: q.hide_render = q is not o
    shoot(path, *a, **kw)
    for q, v in zip(objs, h): q.hide_render = v
def dice(pts, step, closed=True):
    """Extra points along long straight runs, so baked shading at the corners doesn't darken the whole edge."""
    P = [Vector(p) for p in pts]; Q = []
    for a, b in zip(P, P[1:]+P[:1] if closed else P[1:]): n = max(1, round((b-a).length/step)); Q += [a.lerp(b, i/n) for i in range(n)]
    return Q if closed else Q+[P[-1]]
def cuts(o, **axes):
    """Slice a big panel along x=, y= or z= lists (same reason as dice)."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    for ax, vals in axes.items():
        no = [0, 0, 0]; no['xyz'.index(ax)] = 1
        for v in vals: bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], plane_co=[v*q for q in no], plane_no=no)
    bm.to_mesh(o.data); bm.free(); return o
def side(name, outline, t, m, x, **kw): return xform(xform(prism(name, outline, t, m, **kw), rot=(0, 0, 90)), (x, 0, 0))     # (y, z) profile extruded along X
def lift(o, m, lo):
    """Keep baked shading on one material above a floor, for linings with lettering stuck on them."""
    k = [i for i, s in enumerate(o.material_slots) if s.material.name == m]; c = o.data.color_attributes[0].data
    for p in o.data.polygons:
        if p.material_index in k:
            for l in p.loop_indices: v = c[l].color_srgb; c[l].color_srgb = (max(v[0], lo), v[1], v[2], 1)
