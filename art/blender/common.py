"""Shared Blender toolkit for Glitterbug: hard-surface helpers, organic SDF-ish blobs,
vertex AO/wear baking, preview renders and Unity FBX export. Units are metres, Z up, -Y is front."""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
MODELS = os.path.join(ROOT, 'game', 'Assets', 'Art', 'Models')

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple((x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4) for x in c) + (1.0,)

# name: (hex, metallic, smoothness, emission)
# Glitterbug look: glossy pastel toys from a 1960s space age. Clean surfaces, big rounded bevels, chrome trim, glowing bulbs.
PALETTE = {
    # glossy enamel plastics
    'Mint':        ('#6FE0BE', .0, .74, 0), 'MintDark': ('#2E9C86', .0, .66, 0),
    'Lilac':       ('#B79BFF', .0, .74, 0), 'LilacDark': ('#6E52C8', .0, .66, 0),
    'Peach':       ('#FFB08A', .0, .72, 0), 'Coral': ('#FF6F7D', .0, .74, 0),
    'Bubblegum':   ('#FF86C2', .0, .76, 0), 'Butter': ('#FFE07A', .0, .72, 0),
    'Sky':         ('#7CC8FF', .0, .74, 0), 'SkyDark': ('#3C7FD6', .0, .66, 0),
    'Cream':       ('#FFF4E2', .0, .70, 0), 'White': ('#FBFAFF', .0, .72, 0),
    'Plum':        ('#3B2A5C', .0, .62, 0), 'Ink': ('#211833', .0, .58, 0), 'Slate': ('#6C6488', .0, .60, 0),
    # matte and soft
    'Rubber':      ('#2A2140', .0, .36, 0), 'Glove': ('#9B7BFF', .0, .55, 0), 'Suit': ('#6FD8C4', .0, .30, 0), 'SuitDark': ('#3A9F94', .0, .30, 0),
    'Fabric_Pink': ('#FF9FC8', .0, .15, 0), 'Felt_Butter': ('#FFD86B', .0, .12, 0), 'Bristle': ('#FFF0C8', .0, .25, 0), 'Bristle_Pink': ('#FF9CC9', .0, .25, 0),
    'Wood': ('#E4A46A', .0, .45, 0), 'Rope': ('#F2D3A0', .0, .2, 0), 'Paper': ('#FFF9EE', .0, .25, 0),
    # metals
    'Chrome':      ('#EEF0FA', 1., .93, 0), 'ChromePink': ('#FFD3EC', 1., .88, 0), 'Gold': ('#FFCB5C', 1., .86, 0),
    'Brass':       ('#F2B85A', 1., .76, 0), 'Steel': ('#C8CCDA', 1., .70, 0), 'Gunmetal': ('#4A4766', 1., .62, 0),
    # glass and glow
    'Glass':       ('#CDEBFF', .0, .96, 0), 'Visor': ('#2B2052', .3, .95, 0), 'Screen': ('#1A1433', .0, .90, 0),
    'Glow_Mint':   ('#5CFFC8', .0, .5, 5), 'Glow_Pink': ('#FF6FC4', .0, .5, 5), 'Glow_Butter': ('#FFE38A', .0, .5, 6),
    'Glow_Sky':    ('#7FD8FF', .0, .5, 5), 'Glow_Lilac': ('#C49BFF', .0, .5, 5), 'Glow_White': ('#FFF8EC', .0, .5, 6), 'Glow_Red': ('#FF5A6E', .0, .5, 5),
    # creatures, candy, nature
    'Eye_White':   ('#FFFFFF', .0, .88, 0), 'Eye_Pupil': ('#140F22', .0, .92, 0), 'Blush': ('#FF8FB0', .0, .5, 0),
    'Candy_Pink':  ('#FF9ACB', .0, .82, 0), 'Candy_Mint': ('#9CF2D6', .0, .82, 0), 'Candy_Lilac': ('#CDB5FF', .0, .82, 0), 'Candy_Butter': ('#FFE9A0', .0, .82, 0),
    'Frosting':    ('#FFF2F8', .0, .55, 0), 'Sponge': ('#FFCF8A', .0, .30, 0), 'Jam': ('#FF4F7B', .0, .80, 0),
    'Crystal_Pink': ('#FF9AD5', .1, .95, .25), 'Crystal_Sky': ('#9AD8FF', .1, .95, .25), 'Crystal_Lilac': ('#C9A8FF', .1, .95, .25), 'Crystal_Mint': ('#8FFFE0', .1, .95, .25),
    'Petal_Pink':  ('#FF8CC6', .0, .45, 0), 'Petal_Butter': ('#FFE070', .0, .45, 0), 'Petal_Lilac': ('#B99BFF', .0, .45, 0), 'Petal_Sky': ('#86CCFF', .0, .45, 0),
    'Leaf':        ('#5FD6A0', .0, .45, 0), 'Leaf_Dark': ('#2FA57A', .0, .45, 0), 'Turf': ('#8EE6B8', .0, .30, 0),
    'Rock':        ('#C9B8E8', .0, .35, 0), 'Rock_Dark': ('#8C7AB8', .0, .35, 0), 'Rock_Peach': ('#F2C0A8', .0, .35, 0),
    'Balloon_Pink': ('#FF5FA8', .0, .88, 0), 'Balloon_Sky': ('#4FB4FF', .0, .88, 0), 'Balloon_Butter': ('#FFD23F', .0, .88, 0), 'Balloon_Mint': ('#3FE0A8', .0, .88, 0), 'Balloon_Lilac': ('#9D7BFF', .0, .88, 0),
    'Solar':       ('#2B3A8C', .4, .92, 0), 'Hazard': ('#FFD23F', .0, .70, 0), 'Sequin': ('#FF7FD0', 1., .95, 0), 'Glitter': ('#DCCBFF', 1., .90, 0),
}

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def mat(name):
    m = bpy.data.materials.get(name)
    if m: return m
    hx, metal, smooth, em = PALETTE[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    c = srgb(hx); b.inputs['Base Color'].default_value = c; m.diffuse_color = c
    b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = 1 - smooth
    if em: b.inputs['Emission Color'].default_value = c; b.inputs['Emission Strength'].default_value = em
    if name in ('Glass', 'Visor'): b.inputs['Alpha'].default_value = .35
    # preview AO multiply from vertex colour
    if name not in ('Glass', 'Visor') and not em:
        vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
        sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(vc.outputs['Color'], sep.inputs['Color'])
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
        mix.inputs['Factor'].default_value = .85; mix.inputs['A'].default_value = c
        nt.links.new(sep.outputs['Red'], mix.inputs['B']); nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])
    return m

def link(me, name, m=None):
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    if m: o.data.materials.append(mat(m))
    return o
def active(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o

def apply_mods(o):
    active(o)
    for md in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)
    return o
def bevel(o, w, seg=3, angle=35):
    b = o.modifiers.new('b', 'BEVEL'); b.width = w; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(angle); b.harden_normals = False; b.miter_outer = 'MITER_ARC' if False else 'MITER_SHARP'
    return apply_mods(o)
def subsurf(o, lv=2):
    s = o.modifiers.new('s', 'SUBSURF'); s.levels = lv; s.render_levels = lv; return apply_mods(o)
def smooth(o, angle=40):
    active(o); bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle)); return o

def xform(o, loc=(0,0,0), rot=(0,0,0), scale=(1,1,1)):
    M = Matrix.Translation(loc) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))
    o.data.transform(M); o.data.update(); return o

def box(name, size, m, loc=(0,0,0), rot=(0,0,0), bv=.01, seg=3):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = link(me, name, m)
    if bv: bevel(o, min(bv, min(size)*.49), seg)
    xform(o, loc, rot); return smooth(o)

def cyl(name, r, h, m, loc=(0,0,0), rot=(0,0,0), bv=.005, seg=2, n=32, r2=None):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=h)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = link(me, name, m)
    if bv: bevel(o, bv, seg, 50)
    xform(o, loc, rot); return smooth(o)

def sphere(name, r, m, loc=(0,0,0), scale=(1,1,1), rot=(0,0,0), u=32, v=20):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = link(me, name, m); xform(o, loc, rot, scale); return smooth(o, 180)

def torus(name, R, r, m, loc=(0,0,0), rot=(0,0,0), n=48, k=12, arc=1.0, scale=(1,1,1)):
    return lathe_ring(name, R, r, m, loc, rot, n, k, scale)
def lathe_ring(name, R, r, m, loc, rot, n, k, scale):
    bm = bmesh.new(); vs = []
    for i in range(n):
        a = 2*math.pi*i/n; ring = []
        for j in range(k):
            b = 2*math.pi*j/k; rr = R + r*math.cos(b); ring.append(bm.verts.new((rr*math.cos(a), rr*math.sin(a), r*math.sin(b))))
        vs.append(ring)
    for i in range(n):
        for j in range(k):
            bm.faces.new((vs[i][j], vs[(i+1)%n][j], vs[(i+1)%n][(j+1)%k], vs[i][(j+1)%k]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = link(me, name, m); xform(o, loc, rot, scale); return smooth(o, 180)

def lathe(name, profile, m, loc=(0,0,0), rot=(0,0,0), n=48, scale=(1,1,1), angle=40):
    """profile: [(radius, z), ...] revolved about Z."""
    bm = bmesh.new(); rings = []
    for r, z in profile:
        if r < 1e-5: rings.append([bm.verts.new((0, 0, z))])
        else: rings.append([bm.verts.new((r*math.cos(2*math.pi*i/n), r*math.sin(2*math.pi*i/n), z)) for i in range(n)])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i+1) % n
            if len(a) == 1 and len(b) == 1: continue
            if len(a) == 1: bm.faces.new((a[0], b[j], b[i]))
            elif len(b) == 1: bm.faces.new((a[i], a[j], b[0]))
            else: bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = link(me, name, m); xform(o, loc, rot, scale); return smooth(o, angle)

def tube(name, pts, r, m, n=12, closed=False, radii=None, smooth_pts=0):
    """Sweep a circle along a polyline (Catmull-Rom smoothed)."""
    P = [Vector(p) for p in pts]
    if smooth_pts:
        Q, R2 = [], []
        N = len(P)
        for i in range(N if closed else N-1):
            p0 = P[(i-1) % N] if closed or i > 0 else P[0]; p1 = P[i]; p2 = P[(i+1) % N]; p3 = P[(i+2) % N] if closed or i+2 < N else P[-1]
            for s in range(smooth_pts):
                t = s/smooth_pts
                Q.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t**3))
                if radii: R2.append(radii[i]*(1-t)+radii[(i+1) % N]*t)
        if not closed: Q.append(P[-1]); R2.append(radii[-1] if radii else 0)
        P = Q; radii = R2 if radii else None
    bm = bmesh.new(); rings = []; up = Vector((0, 0, 1)); prev = None
    for i, p in enumerate(P):
        a = P[(i-1) % len(P)] if closed or i > 0 else p; b = P[(i+1) % len(P)] if closed or i < len(P)-1 else p
        t = (b-a).normalized()
        if prev is None:
            ref = up if abs(t.z) < .95 else Vector((1, 0, 0)); x = t.cross(ref).normalized()
        else: x = (prev - t*prev.dot(t)).normalized()
        prev = x; y = t.cross(x); rr = radii[i] if radii else r
        rings.append([bm.verts.new(p + (x*math.cos(2*math.pi*k/n) + y*math.sin(2*math.pi*k/n))*rr) for k in range(n)])
    L = len(rings)
    for i in range(L if closed else L-1):
        for k in range(n): bm.faces.new((rings[i][k], rings[i][(k+1) % n], rings[(i+1) % L][(k+1) % n], rings[(i+1) % L][k]))
    if not closed: bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); return smooth(link(me, name, m), 50)

def prism(name, outline, depth, m, loc=(0,0,0), rot=(0,0,0), bv=.01, seg=3, holes=()):
    """Extrude a 2D outline (XZ plane) along Y. Holes supported through curve fill."""
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = depth/2
    for path in (outline, *holes):
        sp = cu.splines.new('POLY'); sp.points.add(len(path)-1); sp.use_cyclic_u = True
        for q, p in zip(sp.points, path): q.co = (p[0], p[1], 0, 1)
    tmp = bpy.data.objects.new('t', cu); bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg)); bpy.data.objects.remove(tmp)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1), verts=bm.verts, edges=bm.edges); bm.to_mesh(me); bm.free()
    o = link(me, name, m); o.data.materials.clear(); o.data.materials.append(mat(m))
    me.transform(Matrix.Rotation(math.radians(90), 4, 'X'))
    if bv: bevel(o, bv, seg, 40)
    xform(o, loc, rot); return smooth(o)

def rrect(w, h, r, n=8, cx=0, cy=0):
    pts = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n+1):
            a = math.radians(a0 + 90*i/n); pts.append((cx+sx*(w/2-r)+r*math.cos(a), cy+sy*(h/2-r)+r*math.sin(a)))
    return pts

def boolean(o, cutter, op='DIFFERENCE', keep=False):
    md = o.modifiers.new('bo', 'BOOLEAN'); md.object = cutter; md.operation = op; md.solver = 'EXACT'; apply_mods(o)
    if not keep: bpy.data.objects.remove(cutter)
    return o

def blob(name, elems, m, res=.006, sub=0, sm=6, decimate=None):
    """Organic union. elems: ('cap', p0, p1, r0, r1) or ('ell', centre, (rx,ry,rz), rotDeg). Voxel-remeshed then relaxed."""
    parts = []
    for e in elems:
        if e[0] == 'cap':
            p0, p1, r0, r1 = Vector(e[1]), Vector(e[2]), e[3], e[4]; n = 10
            pts = [p0.lerp(p1, i/n) for i in range(n+1)]
            parts.append(tube('c', pts, r0, m, n=20, radii=[r0*(1-i/n)+r1*i/n for i in range(n+1)]))
            parts.append(sphere('s', r0, m, p0, u=20, v=12)); parts.append(sphere('s', r1, m, p1, u=20, v=12))
        else:
            parts.append(sphere('e', 1, m, e[1], e[2], e[3] if len(e) > 3 else (0, 0, 0), 32, 20))
    o = join(parts, name)
    r = o.modifiers.new('r', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = res; r.use_smooth_shade = True
    if sm:
        s = o.modifiers.new('sm', 'SMOOTH'); s.factor = .5; s.iterations = sm
    if decimate:
        d = o.modifiers.new('d', 'DECIMATE'); d.ratio = decimate
    apply_mods(o); return smooth(o, 180)

def join(objs, name):
    objs = [o for o in objs if o]
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name
    # merge duplicate material slots
    active(o); bpy.ops.object.material_slot_remove_unused()
    return o

def mirror_copy(o, axis=0, name=None):
    c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c)
    s = [1, 1, 1]; s[axis] = -1; c.data.transform(Matrix.Diagonal((*s, 1))); c.data.flip_normals(); c.name = name or o.name+'_M'; return c
def dup(o, loc=(0,0,0), rot=(0,0,0), name=None, scale=(1,1,1)):
    c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c); xform(c, loc, rot, scale); c.name = name or o.name; return c

def bake_ao(objs, dist=.35, rays=40, strength=1.0, ground=None, others=None):
    """Vertex colour: R = ambient occlusion, G = convex edge wear, B = per-part random."""
    random.seed(3); allv, allf = [], []
    for o in list(objs) + list(others or []):
        base = len(allv); M = o.matrix_world
        allv += [M @ v.co for v in o.data.vertices]; allf += [tuple(base+i for i in p.vertices) for p in o.data.polygons]
    if ground is not None:
        b = len(allv); allv += [Vector((-9, -9, ground)), Vector((9, -9, ground)), Vector((9, 9, ground)), Vector((-9, 9, ground))]; allf.append((b, b+1, b+2, b+3))
    tree = BVHTree.FromPolygons(allv, allf, epsilon=0)
    dirs = []
    for i in range(rays):
        z = (i+.5)/rays; a = i*2.399963; rr = math.sqrt(1-z*z); dirs.append(Vector((rr*math.cos(a), rr*math.sin(a), z)))
    for o in objs:
        me = o.data; M = o.matrix_world; N = M.to_3x3()
        while me.color_attributes: me.color_attributes.remove(me.color_attributes[0])
        att = me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
        conv = [0.0]*len(me.vertices); cnt = [0]*len(me.vertices)
        for e in me.edges:
            a, b = me.vertices[e.vertices[0]], me.vertices[e.vertices[1]]; d = (b.co-a.co)
            if d.length < 1e-7: continue
            d.normalize(); conv[a.index] -= a.normal.dot(d); conv[b.index] += b.normal.dot(d); cnt[a.index] += 1; cnt[b.index] += 1
        vals = []
        for v in me.vertices:
            n = (N @ v.normal).normalized(); p = M @ v.co + n*.0015; q = n.to_track_quat('Z', 'Y'); h = 0.0
            for d in dirs:
                hit = tree.ray_cast(p, q @ d, dist)
                if hit[0] is not None: h += 1 - hit[3]/dist*.8
            vals.append(max(0, 1-strength*h/rays))
        par = list(range(len(me.vertices)))
        def find(a):
            while par[a] != a: par[a] = par[par[a]]; a = par[a]
            return a
        for e in me.edges: par[find(e.vertices[0])] = find(e.vertices[1])
        irnd = {}
        for lp in me.loops:
            i = lp.vertex_index; rnd = irnd.setdefault(find(i), random.random()); w = max(0, min(1, conv[i]/max(1, cnt[i])*1.6))
            att.data[lp.index].color_srgb = (vals[i], w, rnd, 1)

def uv_box(o, scale=1.0):
    """Cube-projected UVs in metres so tiling detail is consistent."""
    me = o.data
    if not me.uv_layers: me.uv_layers.new(name='UVMap')
    uv = me.uv_layers[0].data
    for p in me.polygons:
        n = p.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            uv[li].uv = ((c.y, c.z), (c.x, c.z), (c.x, c.y))[ax] if ax != 2 else (c.x, c.y)
            uv[li].uv *= scale

def _quad_bad(f, tol=.01):
    """Concave, bow-tie or non-planar (> tol of its size) quad."""
    P = [v.co for v in f.verts]; c = sum(P, Vector())/4; n = f.normal
    if n.length < 1e-12: return True
    size = max((p-c).length for p in P)
    if max(abs((p-c).dot(n)) for p in P) > tol*size: return True
    s = [(P[i]-P[i-1]).cross(P[(i+1) % 4]-P[i]).dot(n) for i in range(4)]
    return min(s) <= 0

def engine_safe(o, eps=1e-5):
    """Unity discards polygons it reads as self-intersecting: faces with coincident corners (zero-length edges
    left by bevels/curve fills), concave or non-planar n-gons and quads. Weld the ends of edges shorter than eps,
    then triangulate every n-gon and every bad quad (quads keep Blender's own 0-2 split, concave ones get
    the valid split). Corner normals are carried through and re-applied, so shading is unchanged.
    Edits o.data in place; shape keys, UVs, vertex AO and material slots are preserved by bmesh."""
    me = o.data
    if o.type != 'MESH' or not me.polygons: return 0
    bm = bmesh.new(); bm.from_mesh(me)
    short = [e for e in bm.edges if e.calc_length() < eps]
    bad = [f for f in bm.faces if len(f.verts) > 4 or (len(f.verts) == 4 and _quad_bad(f))]
    if not short and not bad: bm.free(); return 0
    # carry the exported corner normals through the edit so shading can't change
    import numpy as np
    cn = np.empty(len(me.loops)*3, 'f4'); me.corner_normals.foreach_get('vector', cn)
    lay = bm.loops.layers.float_vector.new('_cn')
    for f in bm.faces:
        for l in f.loops: l[lay] = tuple(cn[l.index*3:l.index*3+3])
    if short:   # weld the ends of each zero-length edge (no loop-data interpolation, unlike dissolve_degenerate)
        root = {}
        def find(v):
            while v in root: v = root[v]
            return v
        for e in short:
            a, b = find(e.verts[0]), find(e.verts[1])
            if a is not b: root[b] = a
        bmesh.ops.weld_verts(bm, targetmap={v: find(v) for v in root})
        for v in {find(v) for v in root}:   # split smooth fans there so every corner keeps its own normal
            if v.is_valid:
                for e in v.link_edges: e.smooth = False
    faces = [f for f in bm.faces if len(f.verts) > 4 or (len(f.verts) == 4 and _quad_bad(f))]
    concave = [f for f in faces if len(f.verts) == 4 and _quad_bad(f, 1e9)]
    bmesh.ops.triangulate(bm, faces=[f for f in faces if f not in concave], quad_method='FIXED', ngon_method='BEAUTY')
    if concave: bmesh.ops.triangulate(bm, faces=concave, quad_method='BEAUTY', ngon_method='BEAUTY')
    ns = [tuple(l[lay]) for f in bm.faces for l in f.loops]   # to_mesh writes loops in this same order
    bm.loops.layers.float_vector.remove(lay)
    n0 = len(me.polygons); bm.to_mesh(me); bm.free(); me.normals_split_custom_set(ns)
    me.update(); return len(me.polygons)-n0

def export(name, objs=None, sub='', anim=False):
    d = os.path.join(MODELS, sub); os.makedirs(d, exist_ok=True)
    for o in (objs or bpy.context.scene.objects):
        if o.type == 'MESH':
            if o.modifiers: print(f'WARN {name}/{o.name}: unapplied modifiers {[m.type for m in o.modifiers]}, engine_safe checks the base mesh')
            k = engine_safe(o)
            if k: print(f'ENGINE_SAFE {name}/{o.name}: +{k} faces')
    bpy.ops.object.select_all(action='DESELECT')
    for o in (objs or bpy.context.scene.objects):
        if o.type in ('MESH', 'ARMATURE', 'EMPTY'): o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(d, name+'.fbx'), use_selection=True, apply_scale_options='FBX_SCALE_ALL', object_types={'MESH', 'ARMATURE', 'EMPTY'},
        axis_forward='-Z', axis_up='Y', bake_space_transform=not anim, use_mesh_modifiers=True, mesh_smooth_type='OFF', colors_type='SRGB', add_leaf_bones=False, bake_anim=anim, use_tspace=False)
    tris = sum(len(p.vertices)-2 for o in (objs or bpy.context.scene.objects) if o.type == 'MESH' for p in o.data.polygons)
    print(f'EXPORTED {name} tris={tris}')

def preview(path, cam=(1.6, -2.2, 1.4), look=(0, 0, .5), lens=50, size=(900, 700), bg='#5C4658', engine='BLENDER_EEVEE', transparent=False, key=1.0):
    sc = bpy.context.scene; sc.render.engine = engine
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = srgb(bg); w.node_tree.nodes['Background'].inputs[1].default_value = .7
    dist = (Vector(cam)-Vector(look)).length
    def area(loc, e, s, c):
        l = bpy.data.lights.new('l', 'AREA'); l.energy = e*dist*dist*key; l.size = s*dist; l.color = c; o = bpy.data.objects.new('l', l); sc.collection.objects.link(o)
        o.location = Vector(look)+Vector(loc)*dist; o.rotation_euler = (Vector(look)-o.location).to_track_quat('-Z', 'Y').to_euler(); return o
    ls = [area((-.7, -.6, 1.0), 26, .6, (1, .93, .82)), area((1.0, -.2, .5), 12, .6, (.75, .85, 1)), area((.2, 1.0, .9), 24, .4, (1, .8, .75))]
    c = bpy.data.cameras.new('c'); c.lens = lens; co = bpy.data.objects.new('c', c); sc.collection.objects.link(co); co.location = cam
    co.rotation_euler = (Vector(look)-Vector(cam)).to_track_quat('-Z', 'Y').to_euler(); sc.camera = co
    c.clip_start = .005
    sc.render.resolution_x, sc.render.resolution_y = size; sc.render.resolution_percentage = 100; sc.render.film_transparent = transparent
    sc.view_settings.view_transform = 'AgX' if not transparent else 'Standard'; sc.view_settings.look = 'AgX - Medium High Contrast' if not transparent else 'None'
    sc.render.filepath = path; sc.render.image_settings.file_format = 'PNG'; bpy.ops.render.render(write_still=True)
    for o in ls+[co]: bpy.data.objects.remove(o)
