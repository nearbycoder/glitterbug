using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// What grows and lies about on Pompom: candy rocks and crystals, giant leftover party props, grass tufts, and the flowers
    /// that bloom on every plot the moment it's clean. Small things are instanced per ground chunk; big props are objects.
    [DefaultExecutionOrder(-50)]
    public class Flora : MonoBehaviour
    {
        public static Flora I;
        static readonly string[] Flowers = { "Flower_1", "Flower_2", "Flower_3", "Flower_4", "Tuft" };
        Art.Batch[] fb;
        Art.Batch[] rocks;
        // per chunk, per flower kind
        List<Matrix4x4>[,] lists;
        bool[] chunkDirty;
        class Grow
        {
            public int plot;
            public float t;
        }
        readonly List<Grow> growing = new List<Grow>();
        readonly List<Matrix4x4> tmp = new List<Matrix4x4>();
        readonly List<Matrix4x4>[] rockLists = new List<Matrix4x4>[5];
        readonly List<int>[] rockChunk = new List<int>[5];
        public readonly List<Vector3> propSpots = new List<Vector3>();

        void Awake() => I = this;
        void Start()
        {
            var P = Planet.I;
            fb = new Art.Batch[Flowers.Length];
            for (int i = 0; i < Flowers.Length; i++) fb[i] = Art.Combined(Flowers[i], null, null, i < 4);
            rocks = new Art.Batch[5];
            for (int i = 0; i < 5; i++)
            {
                rocks[i] = Art.Combined("Rock_" + (i + 1));
                rockLists[i] = new List<Matrix4x4>();
                rockChunk[i] = new List<int>();
            }
            lists = new List<Matrix4x4>[P.chunks.Count, Flowers.Length];
            for (int c = 0; c < P.chunks.Count; c++)
                for (int k = 0; k < Flowers.Length; k++) lists[c, k] = new List<Matrix4x4>();
            chunkDirty = new bool[P.chunks.Count];
            Scatter();
            Glitter.Cleared += OnCleared;
        }
        void OnDestroy() => Glitter.Cleared -= OnCleared;

        /// Rocks and props, the same every game. Glitter under them is cleared so plots can always be finished.
        void Scatter()
        {
            var P = Planet.I;
            var r = new System.Random(4242);
            var used = new List<Vector3>();
            bool Clear(Vector3 d, float metres)
            {
                foreach (var s in Planet.Stations)
                    if (Planet.Arc(s, d) < 34) return false;
                foreach (var u in used)
                    if (Planet.Arc(u, d) < metres) return false;
                return true;
            }
            Vector3 Rand() => new Vector3((float)r.NextDouble() * 2 - 1, (float)r.NextDouble() * 2 - 1, (float)r.NextDouble() * 2 - 1).normalized;
            // giant props
            string[] props = { "Prop_Cake", "Prop_Hat", "Prop_Gift", "Prop_Arch", "Prop_Disco", "Prop_Horn" };
            for (int i = 0, tries = 0; i < 18 && tries < 2000; tries++)
            {
                var d = Rand();
                if (!Clear(d, 70)) continue;
                used.Add(d);
                propSpots.Add(d);
                var name = props[i % props.Length];
                var g = Art.Spawn(name, transform);
                var p = Planet.Ground(d);
                g.transform.position = p;
                g.transform.rotation = World.Facing(p, p + Random.onUnitSphere) ;
                g.transform.rotation = Quaternion.AngleAxis((float)r.NextDouble() * 360, p.normalized) * g.transform.rotation;
                float rad = name == "Prop_Arch" ? .6f : name == "Prop_Horn" ? 2.5f : 3f;
                if (name == "Prop_Arch")
                {
                    var f = g.transform.right * 4.7f;
                    World.I.AddSolid(p + f, .5f, 8, g, false);
                    World.I.AddSolid(p - f, .5f, 8, g, false);
                }
                else World.I.AddSolid(p, rad, 6, g, true);
                ClearUnder(d, rad + .3f);
                i++;
            }
            // rocks: dense in the lilac rocks, sparse elsewhere
            for (int i = 0, tries = 0; i < 260 && tries < 20000; tries++)
            {
                var d = Rand();
                int plot = P.PlotAt(d);
                bool lilac = P.biome[plot] == Biome.Lilac;
                if (!lilac && r.NextDouble() > .25) continue;
                if (!Clear(d, 9)) continue;
                used.Add(d);
                int k = r.Next(5);
                float s = .6f + (float)r.NextDouble() * .7f;
                var p = Planet.Ground(d);
                var rot = Quaternion.AngleAxis((float)r.NextDouble() * 360, d) * World.Facing(p, p + Vector3.Cross(d, Vector3.up + Vector3.right * .1f));
                rockLists[k].Add(Matrix4x4.TRS(p - d * .1f, rot, Vector3.one * s));
                rockChunk[k].Add(P.chunk[plot]);
                float rad = new[] { 1.7f, 1.2f, 1.1f, 1.0f, 1.8f }[k] * s;
                World.I.AddSolid(p, rad, 1.5f * s, null, true);
                ClearUnder(d, rad * .8f);
                i++;
            }
            // grass tufts on the meadow, always there (they poke out of the glitter too)
            for (int i = 0; i < P.Count; i++)
            {
                if (P.biome[i] != Biome.Meadow) continue;
                var rr = new System.Random(i * 31 + 7);
                int n = 2 + rr.Next(3);
                for (int j = 0; j < n; j++)
                {
                    var loc = new Vector2((float)rr.NextDouble() * 2 - 1, (float)rr.NextDouble() * 2 - 1) * P.scale[i] * .8f;
                    if (!P.Inside(i, loc)) continue;
                    var d = P.FromLocal(i, loc);
                    var p = Planet.Ground(d);
                    lists[P.chunk[i], 4].Add(Matrix4x4.TRS(p, Quaternion.AngleAxis(rr.Next(360), d) * World.Facing(p, p + Vector3.Cross(d, Vector3.right)), Vector3.one * (.8f + (float)rr.NextDouble() * .6f)));
                }
            }
        }
        static void ClearUnder(Vector3 d, float r)
        {
            var c = Planet.Ground(d);
            var f = Vector3.ProjectOnPlane(Vector3.forward, d);
            if (f.sqrMagnitude < .01f) f = Vector3.ProjectOnPlane(Vector3.right, d);
            // a few overlapping squares make a rough circle
            for (int a = 0; a < 3; a++) World.I.KeepClean(c, Quaternion.AngleAxis(a * 30, d) * f, r * .86f, r * .86f);
        }

        // ---------------- blooming ----------------
        public void Restore()
        {
            growing.Clear();
            for (int c = 0; c < chunkDirty.Length; c++) chunkDirty[c] = true;
        }
        public void Refresh(int plot)
        {
            if (chunkDirty != null) chunkDirty[Planet.I.chunk[plot]] = true;
        }
        void OnCleared(int plot, int who)
        {
            if (!Game.I || !Game.I.playing) return;
            growing.Add(new Grow { plot = plot });
            var p = Planet.Ground(Planet.I.dir[plot]);
            bool near = Camera.main && (Camera.main.transform.position - p).sqrMagnitude < 70 * 70;
            if (near)
            {
                Vfx.Bloom(p);
                if (who == 0)
                {
                    Sky.Wave(p);
                    Sfx.Play("bloom", 1, .05f);
                }
                else Sfx.Play("bloom_far", .6f, .1f, p);
            }
        }
        /// Flowers for a plot, the same each time: positions inside the hex, a kind, a size.
        void FlowersFor(int plot, float grow, System.Action<int, Matrix4x4> add)
        {
            var P = Planet.I;
            var r = new System.Random(plot * 977 + 3);
            int n = P.biome[plot] == Biome.Meadow ? 7 : 4 + r.Next(3);
            int fav = r.Next(4);
            for (int j = 0; j < n; j++)
            {
                var loc = new Vector2((float)r.NextDouble() * 2 - 1, (float)r.NextDouble() * 2 - 1) * P.scale[plot] * .85f;
                if (!P.Inside(plot, loc)) continue;
                var d = P.FromLocal(plot, loc);
                var p = Planet.Ground(d);
                int k = r.NextDouble() < .55 ? fav : r.Next(4);
                float s = (.8f + (float)r.NextDouble() * .7f) * grow;
                // a little overshoot as they pop up
                add(k, Matrix4x4.TRS(p, Quaternion.AngleAxis(r.Next(360), d) * World.Facing(p, p + Vector3.Cross(d, Vector3.right)), Vector3.one * Mathf.Max(.001f, s)));
            }
        }
        void Rebuild(int c)
        {
            var P = Planet.I;
            for (int k = 0; k < 4; k++) lists[c, k].Clear();
            foreach (var i in P.chunks[c].plots)
            {
                if (!Glitter.I.clean[i] || Net.I.occ[i] >= 0 && Net.I.occ[i] != -2 || IsGrowing(i)) continue;
                if (Net.I.occ[i] == -2) continue;
                FlowersFor(i, 1, (k, m) => lists[c, k].Add(m));
            }
        }
        bool IsGrowing(int plot)
        {
            foreach (var g in growing)
                if (g.plot == plot) return true;
            return false;
        }
        static float Pop(float t)
        {
            // ease out with a bounce: 0 -> 1.15 -> 1
            t = Mathf.Clamp01(t);
            return t < .7f ? Mathf.SmoothStep(0, 1.15f, t / .7f) : Mathf.Lerp(1.15f, 1, (t - .7f) / .3f);
        }
        void LateUpdate()
        {
            if (fb == null) return;
            var P = Planet.I;
            float dt = Time.deltaTime;
            for (int c = 0; c < chunkDirty.Length; c++)
                if (chunkDirty[c] && P.chunks[c].visible)
                {
                    chunkDirty[c] = false;
                    Rebuild(c);
                }
            // draw visible chunks
            var cam = Camera.main;
            if (!cam) return;
            var cp = cam.transform.position;
            for (int k = 0; k < Flowers.Length; k++)
            {
                tmp.Clear();
                for (int c = 0; c < P.chunks.Count; c++)
                {
                    if (!P.chunks[c].visible) continue;
                    // little things are only drawn close up
                    if ((P.chunks[c].dir * Planet.R - cp).sqrMagnitude > (k == 4 ? 70 * 70 : 110 * 110)) continue;
                    tmp.AddRange(lists[c, k]);
                }
                Art.Draw(fb[k], tmp);
            }
            for (int k = 0; k < 5; k++)
            {
                tmp.Clear();
                for (int i = 0; i < rockLists[k].Count; i++)
                    if (P.chunks[rockChunk[k][i]].visible) tmp.Add(rockLists[k][i]);
                Art.Draw(rocks[k], tmp);
            }
            // growing ones
            for (int g = growing.Count - 1; g >= 0; g--)
            {
                var gr = growing[g];
                gr.t += dt;
                if (gr.t > 1.4f)
                {
                    growing.RemoveAt(g);
                    chunkDirty[P.chunk[gr.plot]] = true;
                    continue;
                }
            }
            for (int k = 0; k < 4; k++)
            {
                tmp.Clear();
                foreach (var gr in growing)
                {
                    if (Net.I.occ[gr.plot] != -1) continue;
                    float t0 = gr.t;
                    int idx = 0;
                    FlowersFor(gr.plot, 1, (kk, m) =>
                    {
                        float tt = Pop((t0 - idx++ * .06f) / .8f);
                        if (kk == k) tmp.Add(m * Matrix4x4.Scale(Vector3.one * Mathf.Max(.001f, tt)));
                    });
                }
                Art.Draw(fb[k], tmp);
            }
        }
    }
}
