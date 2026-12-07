using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace GB
{
    /// All the little particles: glitter flicks from the brush, confetti, sparkles, puffs and cannon shots. A small CPU particle
    /// system with real round-planet gravity, drawn as instanced camera-facing sprites.
    [DefaultExecutionOrder(50)]
    public class Vfx : MonoBehaviour
    {
        public static Vfx I;
        public Material mat;
        struct P
        {
            public Vector3 p, v;
            public float life, max, size, grav, drag, spin, rot;
            public Color c;
            public int cell;   // 0 dot, 1 star, 2 confetti, 3 ring
            public float add, grow;
        }
        const int Max = 3000;
        readonly P[] ps = new P[Max];
        int n;
        Mesh quad;
        readonly List<Matrix4x4> mats = new List<Matrix4x4>(Max);
        readonly Vector4[] cols = new Vector4[1023], cells = new Vector4[1023];
        MaterialPropertyBlock mpb;
        public static readonly Color[] Party = { new Color(1f, .55f, .8f), new Color(.7f, .6f, 1f), new Color(.55f, .9f, 1f), new Color(1f, .9f, .45f),
                                                 new Color(.6f, 1f, .75f), new Color(1f, .7f, .55f) };

        void Awake()
        {
            I = this;
            quad = new Mesh();
            quad.SetVertices(new[] { new Vector3(-.5f, -.5f, 0), new Vector3(.5f, -.5f, 0), new Vector3(.5f, .5f, 0), new Vector3(-.5f, .5f, 0) });
            quad.SetUVs(0, new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) });
            quad.SetTriangles(new[] { 0, 2, 1, 0, 3, 2 }, 0);
            quad.bounds = new Bounds(Vector3.zero, Vector3.one * 4000);
            mpb = new MaterialPropertyBlock();
            if (mat) mat.SetTexture("_Tex", Atlas());
        }
        /// A 2x2 sprite atlas made in code: soft dot, four-point star, confetti strip, ring.
        static Texture2D Atlas()
        {
            const int S = 128;
            var t = new Texture2D(S * 2, S * 2, TextureFormat.RGBA32, true) { name = "FxAtlas", wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[S * S * 4];
            for (int cy = 0; cy < 2; cy++)
                for (int cx = 0; cx < 2; cx++)
                {
                    int cell = cy * 2 + cx;
                    for (int y = 0; y < S; y++)
                        for (int x = 0; x < S; x++)
                        {
                            float u = (x + .5f) / S * 2 - 1, v = (y + .5f) / S * 2 - 1, r = Mathf.Sqrt(u * u + v * v), a = 0;
                            if (cell == 0) a = Mathf.Pow(Mathf.Clamp01(1 - r), 1.6f);
                            else if (cell == 1)
                            {
                                float st = Mathf.Max(Mathf.Clamp01(1 - Mathf.Abs(u) * 9) * Mathf.Clamp01(1 - Mathf.Abs(v)), Mathf.Clamp01(1 - Mathf.Abs(v) * 9) * Mathf.Clamp01(1 - Mathf.Abs(u)));
                                a = Mathf.Clamp01(st * 1.4f + Mathf.Pow(Mathf.Clamp01(1 - r * 1.6f), 3));
                            }
                            else if (cell == 2) a = Mathf.Abs(u) < .85f && Mathf.Abs(v) < .45f ? 1 : 0;
                            else a = Mathf.Clamp01(1 - Mathf.Abs(r - .75f) * 7) ;
                            px[(cy * S + y) * S * 2 + cx * S + x] = new Color32(255, 255, 255, (byte)(a * 255));
                        }
                }
            t.SetPixels32(px);
            t.Apply(true, true);
            return t;
        }
        static void Add(P p)
        {
            if (!I) return;
            if (I.n >= Max) return;
            I.ps[I.n++] = p;
        }
        static Color Pick() => Party[Random.Range(0, Party.Length)];

        // ---------------- effects ----------------
        public static void Sweep(Vector3 centre, Vector3 up, Vector3 fwd, float halfW, float kg)
        {
            int cnt = Mathf.Clamp(Mathf.CeilToInt(kg * 160), 2, 10);
            var right = Vector3.Cross(up, fwd);
            for (int i = 0; i < cnt; i++)
            {
                var p = Planet.Ground(centre) + right * Random.Range(-halfW, halfW) + up * .04f;
                Add(new P { p = p, v = up * Random.Range(.8f, 2.2f) + fwd * Random.Range(.3f, 1.4f) + right * Random.Range(-.6f, .6f), life = 0, max = Random.Range(.5f, 1f),
                            size = Random.Range(.04f, .09f), grav = 1, drag = 1.5f, c = Color.Lerp(Pick(), Color.white, .3f), cell = Random.value < .5f ? 1 : 0, add = .8f });
                if (Random.value < .06f) Puff(p, up, 1);
            }
        }
        public static void Puff(Vector3 at, Vector3 up, int cnt)
        {
            for (int i = 0; i < cnt; i++)
            {
                var d = Random.insideUnitSphere;
                d = Vector3.ProjectOnPlane(d, up).normalized;
                Add(new P { p = at + up * .1f, v = d * Random.Range(1, 2.5f) + up * .4f, max = Random.Range(.5f, .9f), size = Random.Range(.25f, .45f), grow = 1.5f,
                            drag = 3, c = new Color(1, .9f, .98f, .5f), cell = 0, add = 0 });
            }
        }
        public static void Confetti(Vector3 at, int cnt, float speed = 5)
        {
            var up = at.normalized;
            for (int i = 0; i < cnt; i++)
            {
                var d = (Random.insideUnitSphere + up * 1.2f).normalized;
                Add(new P { p = at, v = d * Random.Range(speed * .4f, speed), max = Random.Range(2f, 3.6f), size = Random.Range(.09f, .16f), grav = .5f, drag = 1.2f,
                            spin = Random.Range(-12f, 12f), rot = Random.value * 6, c = Pick(), cell = 2, add = 0 });
            }
        }
        /// A big sky burst: a shell of glowing stars and a puff of confetti, sized for watching from far away.
        public static void Firework(Vector3 at, float scale = 1)
        {
            var c = Pick();
            var c2 = Pick();
            for (int i = 0; i < 64; i++)
                Add(new P { p = at, v = Random.onUnitSphere * Random.Range(7.5f, 9f) * scale, max = Random.Range(1.3f, 2f), size = Random.Range(.3f, .5f) * scale,
                            drag = 1.5f, c = Color.Lerp(i % 3 == 0 ? c2 : c, Color.white, .3f), cell = 1, add = 1, spin = Random.Range(-3f, 3f) });
            for (int i = 0; i < 36; i++)
                Add(new P { p = at, v = Random.onUnitSphere * Random.Range(2f, 6f) * scale, max = Random.Range(2f, 3.2f), size = Random.Range(.22f, .36f) * scale,
                            grav = .15f, drag = 1.2f, spin = Random.Range(-12f, 12f), rot = Random.value * 6, c = Pick(), cell = 2, add = 0 });
        }
        public static void Sparkle(Vector3 at, int cnt, float spread = 1.2f)
        {
            for (int i = 0; i < cnt; i++)
                Add(new P { p = at + Random.insideUnitSphere * spread, v = Random.insideUnitSphere * .8f, max = Random.Range(.5f, 1.2f), size = Random.Range(.12f, .3f),
                            drag = 2, c = Color.Lerp(Pick(), Color.white, .5f), cell = 1, add = 1, spin = Random.Range(-3f, 3f) });
        }
        public static void Ring(Vector3 at, Color c, float size)
        {
            Add(new P { p = at, max = .5f, size = size, grow = 5, c = c, cell = 3, add = 1 });
        }
        /// The cannon's shot: a long glittery streak up into the sky.
        public static void Shot(Vector3 at, Vector3 dir, float kg)
        {
            int cnt = Mathf.Clamp((int)(20 + kg), 20, 90);
            for (int i = 0; i < cnt; i++)
            {
                float k = i / (float)cnt;
                Add(new P { p = at + Random.insideUnitSphere * .3f, v = dir * Mathf.Lerp(26, 60, k) + Random.insideUnitSphere * 2.5f, max = Random.Range(1.5f, 3f),
                            size = Random.Range(.15f, .4f), drag = .1f, c = Color.Lerp(Pick(), Color.white, .3f), cell = Random.value < .5f ? 1 : 0, add = 1 });
            }
        }
        /// A plot has just been finished.
        public static void Bloom(Vector3 at)
        {
            Confetti(at + at.normalized * .3f, 26, 4.2f);
            Sparkle(at + at.normalized * .6f, 14, 2.4f);
        }
        public static void Pop(Vector3 at, Color c)
        {
            for (int i = 0; i < 14; i++)
                Add(new P { p = at, v = Random.onUnitSphere * Random.Range(2, 5), max = Random.Range(.6f, 1.2f), size = Random.Range(.1f, .2f), grav = .7f, drag = 2,
                            spin = Random.Range(-10f, 10f), c = c, cell = 2 });
            Ring(at, Color.white, .8f);
        }
        /// Glitter pouring between two points (bots unloading, the vac sucking).
        public static void Stream(Vector3 from, Vector3 to, int cnt, Color c)
        {
            for (int i = 0; i < cnt; i++)
            {
                float t = Random.Range(.5f, .9f);
                Add(new P { p = from + Random.insideUnitSphere * .15f, v = (to - from) / t, max = t, size = Random.Range(.04f, .09f), c = c, cell = Random.value < .4f ? 1 : 0, add = .8f });
            }
        }

        // ---------------- simulate and draw ----------------
        void LateUpdate()
        {
            float dt = Time.deltaTime;
            var cam = Camera.main;
            if (!cam || n == 0) return;
            var cr = cam.transform.rotation;
            var cp = cam.transform.position;
            mats.Clear();
            int k = 0;
            for (int i = 0; i < n; i++)
            {
                var p = ps[i];
                p.life += dt;
                if (p.life >= p.max)
                {
                    ps[i] = ps[--n];
                    i--;
                    continue;
                }
                if (p.grav > 0) p.v -= p.p.normalized * Planet.Gravity * 1.8f * p.grav * dt;
                p.v *= Mathf.Exp(-p.drag * dt);
                p.p += p.v * dt;
                p.rot += p.spin * dt;
                // land on the ground and lie still
                if (p.grav > 0)
                {
                    float g = Planet.Radius(p.p.normalized) + .02f;
                    if (p.p.magnitude < g)
                    {
                        p.p = p.p.normalized * g;
                        p.v = Vector3.zero;
                        p.spin = 0;
                    }
                }
                ps[i] = p;
            }
            for (int i = 0; i < n; i++)
            {
                var p = ps[i];
                float t = p.life / p.max;
                float a = Mathf.Clamp01(t * 8) * Mathf.Clamp01((1 - t) * 3);
                float s = p.size * (1 + p.grow * t);
                if (p.cell == 1) s *= .7f + .3f * Mathf.Sin(p.life * 20 + i);
                // confetti tumbles: squash one axis with its spin
                var rot = cr * Quaternion.Euler(0, 0, p.rot * Mathf.Rad2Deg);
                var sc = p.cell == 2 ? new Vector3(s, s * Mathf.Abs(Mathf.Cos(p.rot * 1.7f)) + s * .1f, s) : new Vector3(s, s, s);
                mats.Add(Matrix4x4.TRS(p.p, rot, sc));
                var c = p.c;
                cols[k] = new Vector4(c.r, c.g, c.b, c.a * a);
                cells[k] = new Vector4(p.cell, p.add, 0, 0);
                k++;
                if (k == 1023 || i == n - 1)
                {
                    mpb.SetVectorArray("_PColor", cols);
                    mpb.SetVectorArray("_PCell", cells);
                    var rp = new RenderParams(mat) { matProps = mpb, shadowCastingMode = ShadowCastingMode.Off, receiveShadows = false,
                                                     worldBounds = new Bounds(cp, Vector3.one * 4000) };
                    Graphics.RenderMeshInstanced(rp, quad, 0, mats, k);
                    mats.Clear();
                    k = 0;
                }
            }
        }
    }
}
