using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace GB
{
    public enum Biome { Meadow, Lilac, Peach, Butter }

    /// Pompom: a Goldberg hex sphere of 10,242 plots over gently rolling analytic terrain. Builds the ground meshes,
    /// answers "which plot is this?" and "how high is the ground here?", and hands out plot-local coordinates the glitter
    /// atlas uses. The planet's centre is the world origin, so "up" anywhere is just the normalised position.
    [DefaultExecutionOrder(-90)]
    public class Planet : MonoBehaviour
    {
        public static Planet I;
        public const float R = 150, Gravity = 3.2f;
        public const int Level = 5, K = 3; // icosphere level, and rings per plot in the ground mesh
        public Material ground;
        public int Count { get; private set; }

        // ---- per plot ----
        public Vector3[] dir;        // centre direction (unit)
        public Vector3[] east, north; // tangent frame at the centre
        public int[][] nb;           // neighbours, ordered round the plot
        public Vector3[][] corner;   // corner directions, ordered the same way
        public Vector2[][] local;    // corners in plot-local metres
        public float[] scale;        // half the tile size in metres (tile spans -scale..scale)
        public Biome[] biome;
        public float[] height;       // ground height at the centre (metres above R)
        public int[] chunk;
        public static readonly Vector3[] Stations = {
            // the base at the north pole, and three stations spread round just south of the equator
            Vector3.up, Quaternion.Euler(0, 0, 100) * Vector3.up, Quaternion.Euler(0, 120, 0) * Quaternion.Euler(0, 0, 100) * Vector3.up,
            Quaternion.Euler(0, 240, 0) * Quaternion.Euler(0, 0, 100) * Vector3.up };
        public static readonly string[] StationNames = { "BASE", "WEST", "SOUTH", "EAST" };

        // ---- chunks ----
        public class Chunk
        {
            public Mesh mesh;
            public Vector3 dir;
            public float cos; // cos of its angular radius
            public bool visible;
            public readonly List<int> plots = new List<int>();
        }
        public readonly List<Chunk> chunks = new List<Chunk>();
        public static System.Action Built;

        void Awake()
        {
            I = this;
            var t = Time.realtimeSinceStartup;
            Build();
            Debug.Log($"[planet] {Count} plots, {chunks.Count} chunks in {(Time.realtimeSinceStartup - t) * 1000:0} ms");
        }

        // =================== terrain ===================
        static float Smooth(float a, float b, float x)
        {
            float t = Mathf.Clamp01((x - a) / (b - a));
            return t * t * (3 - 2 * t);
        }
        /// Ground height above R for a unit direction. Rolling dunes, soft mesas, and flat pads round the four stations.
        public static float Height(Vector3 d)
        {
            float h = Noise.Fbm(d * 2.1f, 3) * 4.2f;                  // big rolling hills
            h += Noise.Fbm(d * 7.5f + new Vector3(3, 1, 7), 2) * 1.1f; // dunes
            float m = Noise.N(d * 3.3f + new Vector3(9, 4, 2));         // soft frosting mesas
            h += Smooth(.28f, .42f, m) * 2.6f;
            h += Noise.N(d * 26f) * .12f;                                // lumps underfoot
            for (int i = 0; i < Stations.Length; i++)
            {
                float a = Vector3.Dot(d, Stations[i]);
                if (a > .97f)
                {
                    float r = Mathf.Acos(Mathf.Min(1, a)) * R;               // metres from the station
                    h = Mathf.Lerp(.6f, h, Smooth(14, 30, r));
                }
            }
            return h;
        }
        public static float Radius(Vector3 d) => R + Height(d);
        public static Vector3 Ground(Vector3 d)
        {
            d.Normalize();
            return d * Radius(d);
        }
        /// Surface normal by finite differences.
        public static Vector3 Normal(Vector3 d)
        {
            d.Normalize();
            return Normal(d, Radius(d));
        }
        /// Surface normal at unit direction d whose ground radius is already known.
        public static Vector3 Normal(Vector3 d, float r)
        {
            var t = Vector3.Cross(d, Mathf.Abs(d.y) < .9f ? Vector3.up : Vector3.right).normalized;
            var b = Vector3.Cross(d, t);
            const float e = .6f / R;
            Vector3 p = d * r, pt = (d + t * e).normalized, pb = (d + b * e).normalized;
            pt *= Radius(pt);
            pb *= Radius(pb);
            var n = Vector3.Cross(pt - p, pb - p).normalized;
            return Vector3.Dot(n, d) < 0 ? -n : n;
        }
        public static Biome BiomeAt(Vector3 d, out float edge)
        {
            float a = Noise.Fbm(d * 1.5f + new Vector3(40, 2, 11), 3), b = Noise.Fbm(d * 1.5f + new Vector3(-7, 30, 5), 3);
            edge = Mathf.Min(Mathf.Abs(a), Mathf.Abs(b));
            if (Vector3.Dot(d, Vector3.up) > .93f) return Biome.Meadow;
            return a > 0 ? (b > 0 ? Biome.Meadow : Biome.Lilac) : (b > 0 ? Biome.Peach : Biome.Butter);
        }
        public static readonly Color[] BiomeCol = { new Color(.55f, .86f, .66f), new Color(.72f, .62f, .9f), new Color(1f, .72f, .62f),
                                                    new Color(1f, .88f, .55f) };
        public static readonly Color[] BiomeCol2 = { new Color(.36f, .74f, .58f), new Color(.56f, .47f, .8f), new Color(.95f, .58f, .55f),
                                                     new Color(.97f, .76f, .45f) };
        public static readonly string[] BiomeName = { "Mint Meadow", "Lilac Rocks", "Peach Dunes", "Butter Sands" };
        /// Clean-ground colour: biome blends softly into its neighbours, with dapples.
        public static Color GroundColor(Vector3 d)
        {
            var bi = BiomeAt(d, out float edge);
            float dap = Noise.N(d * 40) * .5f + .5f, big = Noise.N(d * 9 + new Vector3(5, 5, 5)) * .5f + .5f;
            var c = Color.Lerp(BiomeCol[(int)bi], BiomeCol2[(int)bi], Smooth(.35f, .75f, big * .7f + dap * .3f));
            if (edge < .06f)
            {
                // soften the border towards a cream sandy edge
                c = Color.Lerp(c, new Color(1f, .93f, .82f), (1 - edge / .06f) * .45f);
            }
            return c;
        }

        // =================== the sphere ===================
        void Build()
        {
            // icosphere
            float t = (1 + Mathf.Sqrt(5)) / 2;
            var v = new List<Vector3> { new Vector3(-1, t, 0), new Vector3(1, t, 0), new Vector3(-1, -t, 0), new Vector3(1, -t, 0),
                                        new Vector3(0, -1, t), new Vector3(0, 1, t), new Vector3(0, -1, -t), new Vector3(0, 1, -t),
                                        new Vector3(t, 0, -1), new Vector3(t, 0, 1), new Vector3(-t, 0, -1), new Vector3(-t, 0, 1) };
            // turn it so a vertex (a pentagon plot) never sits under a station: rotate slightly
            var rot = Quaternion.Euler(13, 7, 3);
            for (int i = 0; i < v.Count; i++) v[i] = rot * v[i].normalized;
            var f = new List<int> { 0, 11, 5, 0, 5, 1, 0, 1, 7, 0, 7, 10, 0, 10, 11, 1, 5, 9, 5, 11, 4, 11, 10, 2, 10, 7, 6, 7, 1, 8,
                                    3, 9, 4, 3, 4, 2, 3, 2, 6, 3, 6, 8, 3, 8, 9, 4, 9, 5, 2, 4, 11, 6, 2, 10, 8, 6, 7, 9, 8, 1 };
            for (int l = 0; l < Level; l++)
            {
                var mid = new Dictionary<long, int>();
                int Mid(int a, int b)
                {
                    long key = a < b ? (long)a << 32 | (uint)b : (long)b << 32 | (uint)a;
                    if (mid.TryGetValue(key, out int m)) return m;
                    v.Add((v[a] + v[b]).normalized);
                    return mid[key] = v.Count - 1;
                }
                var nf = new List<int>(f.Count * 4);
                for (int i = 0; i < f.Count; i += 3)
                {
                    int a = f[i], b = f[i + 1], c = f[i + 2], ab = Mid(a, b), bc = Mid(b, c), ca = Mid(c, a);
                    nf.AddRange(new[] { a, ab, ca, b, bc, ab, c, ca, bc, ab, bc, ca });
                }
                f = nf;
            }
            Count = v.Count;
            dir = v.ToArray();
            // vertex -> faces
            var faces = new List<int>[Count];
            for (int i = 0; i < Count; i++) faces[i] = new List<int>(6);
            for (int i = 0; i < f.Count; i += 3)
                for (int k = 0; k < 3; k++) faces[f[i + k]].Add(i);
            nb = new int[Count][];
            corner = new Vector3[Count][];
            local = new Vector2[Count][];
            east = new Vector3[Count];
            north = new Vector3[Count];
            scale = new float[Count];
            biome = new Biome[Count];
            height = new float[Count];
            chunk = new int[Count];
            for (int i = 0; i < Count; i++)
            {
                var c = dir[i];
                var e = Vector3.Cross(Mathf.Abs(c.y) > .999f ? Vector3.forward : Vector3.up, c).normalized;
                var n = Vector3.Cross(c, e);
                east[i] = e;
                north[i] = n;
                // neighbours: the other vertices of each face, sorted by angle
                var set = new List<int>();
                foreach (var fi in faces[i])
                    for (int k = 0; k < 3; k++)
                        if (f[fi + k] != i && !set.Contains(f[fi + k])) set.Add(f[fi + k]);
                set.Sort((a, b) => Ang(i, a).CompareTo(Ang(i, b)));
                nb[i] = set.ToArray();
                int s = set.Count;
                corner[i] = new Vector3[s];
                local[i] = new Vector2[s];
                float mx = 0;
                for (int k = 0; k < s; k++)
                {
                    var cd = (c + dir[set[k]] + dir[set[(k + 1) % s]]).normalized;
                    corner[i][k] = cd;
                    local[i][k] = Local(i, cd);
                    mx = Mathf.Max(mx, local[i][k].magnitude);
                }
                scale[i] = mx * 1.04f;
                biome[i] = BiomeAt(c, out _);
                height[i] = Height(c);
            }
            BuildChunks();
            Built?.Invoke();
        }
        float Ang(int i, int j)
        {
            var d = dir[j] - dir[i];
            return Mathf.Atan2(Vector3.Dot(d, north[i]), Vector3.Dot(d, east[i]));
        }
        /// Gnomonic projection of a direction onto plot i's tangent plane, in metres.
        public Vector2 Local(int i, Vector3 d)
        {
            var c = dir[i];
            var q = d / Mathf.Max(1e-4f, Vector3.Dot(d, c));
            return new Vector2(Vector3.Dot(q, east[i]), Vector3.Dot(q, north[i])) * R;
        }
        public Vector3 FromLocal(int i, Vector2 p) => (dir[i] + (east[i] * p.x + north[i] * p.y) / R).normalized;
        public bool Inside(int i, Vector2 p)
        {
            var c = local[i];
            for (int k = 0; k < c.Length; k++)
            {
                var a = c[k];
                var b = c[(k + 1) % c.Length];
                if ((b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x) < 0) return false;
            }
            return true;
        }

        // =================== lookup ===================
        const int Cube = 48;
        int[] table;
        int CellOf(Vector3 d)
        {
            float ax = Mathf.Abs(d.x), ay = Mathf.Abs(d.y), az = Mathf.Abs(d.z);
            int face;
            float u, w;
            if (ax >= ay && ax >= az) { face = d.x > 0 ? 0 : 1; u = d.y / ax; w = d.z / ax; }
            else if (ay >= az) { face = d.y > 0 ? 2 : 3; u = d.x / ay; w = d.z / ay; }
            else { face = d.z > 0 ? 4 : 5; u = d.x / az; w = d.y / az; }
            int x = Mathf.Clamp((int)((u * .5f + .5f) * Cube), 0, Cube - 1), y = Mathf.Clamp((int)((w * .5f + .5f) * Cube), 0, Cube - 1);
            return (face * Cube + y) * Cube + x;
        }
        /// The plot under a direction (or position). Greedy walk from a coarse table, so it's a handful of dot products.
        public int PlotAt(Vector3 p)
        {
            var d = p.normalized;
            if (table == null) BuildTable();
            int i = table[CellOf(d)];
            return Walk(i, d);
        }
        public int Walk(int i, Vector3 d)
        {
            for (int guard = 0; guard < 64; guard++)
            {
                float best = Vector3.Dot(dir[i], d);
                int bi = -1;
                foreach (var j in nb[i])
                {
                    float x = Vector3.Dot(dir[j], d);
                    if (x > best) { best = x; bi = j; }
                }
                if (bi < 0) return i;
                i = bi;
            }
            return i;
        }
        void BuildTable()
        {
            table = new int[6 * Cube * Cube];
            int guess = 0;
            for (int face = 0; face < 6; face++)
                for (int y = 0; y < Cube; y++)
                    for (int x = 0; x < Cube; x++)
                    {
                        float u = (x + .5f) / Cube * 2 - 1, w = (y + .5f) / Cube * 2 - 1;
                        Vector3 d = face switch {
                            0 => new Vector3(1, u, w), 1 => new Vector3(-1, u, w), 2 => new Vector3(u, 1, w), 3 => new Vector3(u, -1, w),
                            4 => new Vector3(u, w, 1), _ => new Vector3(u, w, -1)
                        };
                        guess = WalkFar(guess, d.normalized);
                        table[(face * Cube + y) * Cube + x] = guess;
                    }
        }
        int WalkFar(int i, Vector3 d)
        {
            // a greedy walk always reaches the nearest centre on a Delaunay mesh like this one
            return Walk(i, d);
        }
        /// Plots whose centre is within `metres` of a direction.
        public void Near(Vector3 d, float metres, List<int> into)
        {
            into.Clear();
            int s = PlotAt(d);
            float cosLim = Mathf.Cos((metres + 4.2f) / R);
            var seen = new HashSet<int> { s };
            var q = new Queue<int>();
            q.Enqueue(s);
            while (q.Count > 0)
            {
                int i = q.Dequeue();
                into.Add(i);
                foreach (var j in nb[i])
                    if (!seen.Contains(j) && Vector3.Dot(dir[j], d) > cosLim)
                    {
                        seen.Add(j);
                        q.Enqueue(j);
                    }
            }
        }
        public static float Arc(Vector3 a, Vector3 b) => Mathf.Acos(Mathf.Clamp(Vector3.Dot(a.normalized, b.normalized), -1, 1)) * R;

        // =================== meshes ===================
        public const int TilesX = 128, Tile = 32;
        public int TilesY => (Count + TilesX - 1) / TilesX;
        public Vector2 AtlasUV(int i, Vector2 loc)
        {
            float s = scale[i];
            float tx = (loc.x / s * .5f + .5f) * (Tile - 1) + .5f, ty = (loc.y / s * .5f + .5f) * (Tile - 1) + .5f;
            int cx = i % TilesX, cy = i / TilesX;
            return new Vector2((cx * Tile + tx) / (TilesX * Tile), (cy * Tile + ty) / (TilesY * Tile));
        }
        public Vector2 FracUV(int i) => new Vector2((i % TilesX + .5f) / TilesX, (i / TilesX + .5f) / TilesY);

        void BuildChunks()
        {
            // group plots by their nearest seed among a well spread set of chunk centres (the level-2 icosphere: 162)
            var seeds = new List<int>();
            for (int i = 0; i < 162; i++) seeds.Add(i); // the first 162 vertices of the subdivided sphere are the level-2 sphere
            var go = new GameObject("Ground");
            go.transform.SetParent(transform, false);
            foreach (var s in seeds) chunks.Add(new Chunk { dir = dir[s] });
            for (int i = 0; i < Count; i++)
            {
                int best = 0;
                float bd = -2;
                for (int c = 0; c < chunks.Count; c++)
                {
                    float x = Vector3.Dot(dir[i], chunks[c].dir);
                    if (x > bd) { bd = x; best = c; }
                }
                chunk[i] = best;
                chunks[best].plots.Add(i);
            }
            // vertex data for every chunk is pure maths, so it is built on all cores (one at a time on the web)
            var data = new ChunkData[chunks.Count];
            void Make(int ci) => data[ci] = MakeChunk(chunks[ci]);
#if UNITY_WEBGL && !UNITY_EDITOR
            for (int ci = 0; ci < chunks.Count; ci++) Make(ci);
#else
            System.Threading.Tasks.Parallel.For(0, chunks.Count, Make);
#endif
            for (int ci = 0; ci < chunks.Count; ci++)
            {
                var ch = chunks[ci];
                var dd = data[ci];
                var m = new Mesh { name = "Ground" + ci, indexFormat = dd.pos.Count > 65000 ? IndexFormat.UInt32 : IndexFormat.UInt16 };
                m.SetVertices(dd.pos);
                m.SetNormals(dd.nrm);
                m.SetColors(dd.col);
                m.SetUVs(0, dd.uv0);
                m.SetUVs(1, dd.uv1);
                m.SetTriangles(dd.tri, 0);
                m.RecalculateBounds();
                ch.mesh = m;
                ch.cos = dd.minCos;
                var cg = new GameObject("Chunk" + ci);
                cg.transform.SetParent(go.transform, false);
                cg.AddComponent<MeshFilter>().sharedMesh = m;
                var mr = cg.AddComponent<MeshRenderer>();
                mr.sharedMaterial = ground;
                mr.shadowCastingMode = ShadowCastingMode.On;
                renderers.Add(mr);
            }
        }
        class ChunkData
        {
            public readonly List<Vector3> pos = new List<Vector3>(), nrm = new List<Vector3>();
            public readonly List<Color32> col = new List<Color32>();
            public readonly List<Vector2> uv0 = new List<Vector2>(), uv1 = new List<Vector2>();
            public readonly List<int> tri = new List<int>();
            public float minCos = 1;
        }
        ChunkData MakeChunk(Chunk ch)
        {
            var dd = new ChunkData();
            var pos = dd.pos;
            var tri = dd.tri;
            foreach (var i in ch.plots)
            {
                int sides = corner[i].Length, b = pos.Count;
                var fuv = FracUV(i);
                // vertices ring by ring: centre, then ring r has sides*r vertices
                for (int r = 0; r <= K; r++)
                {
                    if (r == 0) { AddV(i, dir[i], fuv, dd); continue; }
                    for (int s = 0; s < sides; s++)
                    {
                        Vector3 a = Vector3.Lerp(dir[i], corner[i][s], (float)r / K), c2 = Vector3.Lerp(dir[i], corner[i][(s + 1) % sides], (float)r / K);
                        for (int st = 0; st < r; st++) AddV(i, Vector3.Lerp(a, c2, (float)st / r).normalized, fuv, dd);
                    }
                }
                // triangles between ring r-1 and ring r
                int Idx(int r, int s, int st)
                {
                    if (r == 0) return b;
                    int start = 1 + sides * (r - 1) * r / 2;
                    int k = (s * r + st) % (sides * r);
                    return b + start + k;
                }
                for (int r = 1; r <= K; r++)
                    for (int s = 0; s < sides; s++)
                        for (int st = 0; st < r; st++)
                        {
                            // outer edge vertices (r,s,st) and (r,s,st+1); inner (r-1,s,st)
                            int o0 = Idx(r, s, st), o1 = Idx(r, s, st + 1), i0 = Idx(r - 1, s, st);
                            tri.Add(i0); tri.Add(o1); tri.Add(o0);
                            if (st < r - 1)
                            {
                                int i1 = Idx(r - 1, s, st + 1);
                                tri.Add(i0); tri.Add(i1); tri.Add(o1);
                            }
                        }
                foreach (var cd in corner[i]) dd.minCos = Mathf.Min(dd.minCos, Vector3.Dot(cd, ch.dir));
            }
            // tris wound so that the normal points out; check one and flip all if needed
            if (tri.Count >= 3)
            {
                var n = Vector3.Cross(pos[tri[1]] - pos[tri[0]], pos[tri[2]] - pos[tri[0]]);
                if (Vector3.Dot(n, pos[tri[0]]) < 0)
                    for (int k = 0; k < tri.Count; k += 3) (tri[k + 1], tri[k + 2]) = (tri[k + 2], tri[k + 1]);
            }
            return dd;
        }
        readonly List<MeshRenderer> renderers = new List<MeshRenderer>();
        void AddV(int i, Vector3 d, Vector2 fuv, ChunkData dd)
        {
            float r = Radius(d);
            dd.pos.Add(d * r);
            dd.nrm.Add(Normal(d, r));
            dd.col.Add(GroundColor(d));
            dd.uv0.Add(AtlasUV(i, Local(i, d)));
            dd.uv1.Add(fuv);
        }

        /// Hides chunks round the back of the planet. The horizon on a ball this small is only ~25 m away when standing.
        void LateUpdate()
        {
            var cam = Camera.main;
            if (!cam) return;
            var p = cam.transform.position;
            float d = p.magnitude;
            // cos of the angle to the horizon, padded for hills
            float hor = Mathf.Acos(Mathf.Clamp((R - 8) / Mathf.Max(d, R - 7), -1, 1));
            var pd = p / d;
            for (int c = 0; c < chunks.Count; c++)
            {
                float ang = Mathf.Acos(Mathf.Clamp(Vector3.Dot(pd, chunks[c].dir), -1, 1)) - Mathf.Acos(chunks[c].cos);
                bool vis = ang < hor + .02f || ForceAll;
                chunks[c].visible = vis;
                if (renderers[c].enabled != vis) renderers[c].enabled = vis;
            }
        }
        public static bool ForceAll;
    }
}
