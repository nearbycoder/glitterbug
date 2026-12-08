using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// Every robot cleaner. Bunbots hop round the plots near their hutch and bring the glitter home. Glitterbugs fly to the
    /// nearest dirty plot, mow it in neat stripes, and lob the jar to the nearest Catcher, or straight to space if there's none.
    /// All of them are drawn instanced.
    [DefaultExecutionOrder(-30)]
    public class Bots : MonoBehaviour
    {
        public static Bots I;
        public enum Kind { Bun, Bug }
        public enum Do { Idle, Go, Mow, Home, Wait, Lob }
        public class Bot
        {
            public Kind kind;
            public Net.Bld home;
            public Do state;
            public Vector3 pos, fwd = Vector3.forward;
            public float alt, load, t, hop, seed, open;
            public int plot = -1;
            public readonly List<Vector3> path = new List<Vector3>();
            public int step;
        }
        public readonly List<Bot> bots = new List<Bot>();
        readonly HashSet<int> claimed = new HashSet<int>();
        Art.Batch bunBody, bunEarL, bunEarR, bugBody, bugShellL, bugShellR;
        Matrix4x4 earL, earR, shellL, shellR;
        readonly List<Matrix4x4> m0 = new List<Matrix4x4>(), m1 = new List<Matrix4x4>(), m2 = new List<Matrix4x4>();
        static State S => Game.I.S;
        public const float BunCap = 12, BugCap = 18; // BunCap tuned with tools/sim (was 6)
        /// How many rings of plots round its hutch a Bunbot cleans (3 rings is 37 plots, about 20 m across).
        public const int BunReach = 3;
        /// Dirty plots a Bunbot on this plot could reach: shown while placing a hutch.
        public static int DirtyInReach(int plot)
        {
            var P = Planet.I;
            var seen = new HashSet<int> { plot };
            var ring = new List<int> { plot };
            int n = 0;
            for (int r = 0; r <= BunReach; r++)
            {
                var next = new List<int>();
                foreach (var i in ring)
                {
                    if (!Glitter.I.clean[i] && Net.I.occ[i] == -1) n++;
                    foreach (var k in P.nb[i])
                        if (seen.Add(k)) next.Add(k);
                }
                ring = next;
            }
            return n;
        }

        void Awake() => I = this;
        void Start()
        {
            bunBody = Art.Combined("Bunbot", null, new[] { "EarL", "EarR" });
            bunEarL = Art.Combined("Bunbot", new[] { "EarL" });
            bunEarR = Art.Combined("Bunbot", new[] { "EarR" });
            bugBody = Art.Combined("Glitterbug", null, new[] { "ShellL", "ShellR" });
            bugShellL = Art.Combined("Glitterbug", new[] { "ShellL" });
            bugShellR = Art.Combined("Glitterbug", new[] { "ShellR" });
            earL = Rest("Bunbot", "EarL");
            earR = Rest("Bunbot", "EarR");
            shellL = Rest("Glitterbug", "ShellL");
            shellR = Rest("Glitterbug", "ShellR");
        }
        static Matrix4x4 Rest(string model, string part)
        {
            var m = Art.Model(model);
            var t = m ? Art.Find(m.transform, part) : null;
            return t ? m.transform.worldToLocalMatrix * t.localToWorldMatrix : Matrix4x4.identity;
        }
        public int Count(Kind k)
        {
            int n = 0;
            foreach (var b in bots)
                if (b.kind == k) n++;
            return n;
        }
        public void OnBuilt(Net.Bld b)
        {
            if (b.def.id == "hutch") Spawn(Kind.Bun, b);
            if (b.def.id == "hive")
                for (int i = 0; i < S.Brood; i++) Spawn(Kind.Bug, b);
        }
        public void OnRemoved(Net.Bld b)
        {
            for (int i = bots.Count - 1; i >= 0; i--)
                if (bots[i].home == b)
                {
                    if (bots[i].plot >= 0) claimed.Remove(bots[i].plot);
                    bots.RemoveAt(i);
                }
        }
        public void Restore()
        {
            bots.Clear();
            claimed.Clear();
            foreach (var b in Net.I.all) OnBuilt(b);
        }
        void Spawn(Kind k, Net.Bld home)
        {
            var b = new Bot { kind = k, home = home, pos = home.pos + home.go.transform.forward * 2.2f, seed = Random.value * 100 };
            b.fwd = home.go.transform.forward;
            b.alt = b.pos.magnitude;
            bots.Add(b);
        }

        // ---------------- thinking ----------------
        float broodT;
        void Update()
        {
            if (!Game.I || !Game.I.playing) return;
            float dt = Time.deltaTime;
            // hives grow their brood when Bigger Broods is bought
            broodT -= dt;
            if (broodT < 0)
            {
                broodT = 2;
                foreach (var h in Net.I.all)
                    if (h.def.id == "hive")
                    {
                        int have = 0;
                        foreach (var b in bots)
                            if (b.home == h) have++;
                        if (have < S.Brood) Spawn(Kind.Bug, h);
                    }
                S.Max("bugs", Count(Kind.Bug));
            }
            foreach (var b in bots)
            {
                if (b.kind == Kind.Bun) Bun(b, dt);
                else Bug(b, dt);
            }
            Draw();
        }
        /// A lawnmower path over a plot, in stripes `lane` metres apart.
        void Mow(Bot b, int plot, float lane)
        {
            var P = Planet.I;
            b.path.Clear();
            b.step = 0;
            float s = P.scale[plot];
            // stripes along the plot's east axis, alternating direction
            bool flip = false;
            for (float v = -s + lane * .5f; v < s; v += lane)
            {
                // find the x range inside the hex on this row
                float lo = float.MaxValue, hi = float.MinValue;
                var c = P.local[plot];
                for (int k = 0; k < c.Length; k++)
                {
                    var a = c[k];
                    var e = c[(k + 1) % c.Length];
                    if ((a.y - v) * (e.y - v) > 0 || Mathf.Approximately(a.y, e.y)) continue;
                    float x = a.x + (v - a.y) / (e.y - a.y) * (e.x - a.x);
                    lo = Mathf.Min(lo, x);
                    hi = Mathf.Max(hi, x);
                }
                if (hi <= lo) continue;
                lo += .15f;
                hi -= .15f;
                var p0 = P.FromLocal(plot, new Vector2(flip ? hi : lo, v));
                var p1 = P.FromLocal(plot, new Vector2(flip ? lo : hi, v));
                b.path.Add(p0);
                b.path.Add(p1);
                flip = !flip;
            }
        }
        /// Moves a bot along the ground towards a direction; returns true on arrival.
        bool Walk(Bot b, Vector3 target, float speed, float dt, bool fly)
        {
            var up = b.pos.normalized;
            var to = Vector3.ProjectOnPlane(target.normalized * b.pos.magnitude - b.pos, up);
            float d = to.magnitude;
            if (d < .2f) return true;
            var want = to / d;
            b.fwd = Vector3.Slerp(Vector3.ProjectOnPlane(b.fwd, up).normalized, want, 1 - Mathf.Exp(-(fly ? 4 : 9) * dt));
            float step = Mathf.Min(d, speed * dt);
            var np = b.pos + b.fwd * step;
            var nup = np.normalized;
            float g = Planet.Radius(nup);
            float wantAlt = fly ? g + 2.2f + Mathf.Sin(Time.time * 2 + b.seed) * .25f : g;
            b.alt = fly ? Mathf.Lerp(b.alt, wantAlt, 1 - Mathf.Exp(-3 * dt)) : g;
            if (!fly) b.alt = Mathf.Max(b.alt, g);
            b.pos = nup * b.alt;
            return false;
        }
        void Bun(Bot b, float dt)
        {
            float spd = 2.1f * S.BunSpeed, cap = BunCap * S.BunSpeed;
            b.hop += dt * spd * 2.2f;
            switch (b.state)
            {
                case Do.Idle:
                    b.t -= dt;
                    if (b.t > 0) break;
                    b.t = 1.5f;
                    int p = NearDirty(b.home.p.plot, BunReach, true);
                    if (p >= 0)
                    {
                        b.plot = p;
                        claimed.Add(p);
                        Mow(b, p, .5f);
                        b.state = Do.Go;
                    }
                    // nothing left in reach: say so once, or players think Bunbots are broken
                    else if (Glitter.I.Cleaned < Glitter.I.Count) Talk.Event("bun_dry");
                    break;
                case Do.Go:
                    if (b.path.Count == 0 || Walk(b, b.path[0], spd, dt, false)) b.state = Do.Mow;
                    break;
                case Do.Mow:
                    if (Glitter.I.clean[b.plot] || b.step >= b.path.Count)
                    {
                        Release(b);
                        b.state = b.load > .5f ? Do.Home : Do.Idle;
                        break;
                    }
                    if (Walk(b, b.path[b.step], spd * .8f, dt, false)) b.step++;
                    float kg = Glitter.I.Sweep(b.pos + b.fwd * .2f, b.fwd, .3f, .22f, cap - b.load, 1);
                    b.load += kg;
                    if (b.load >= cap - .01f)
                    {
                        b.state = Do.Home;
                    }
                    break;
                case Do.Home:
                    if (Walk(b, b.home.pos + b.home.go.transform.forward * 1.6f, spd, dt, false))
                    {
                        float k = Net.I.Deposit(b.home, b.load);
                        b.load -= k;
                        if (k > 0 && Near(b.pos)) Vfx.Stream(b.pos + b.pos.normalized * .3f, b.home.pos + b.home.up * 1, 6, Art.GoodsTint[0]);
                        if (b.load > .1f)
                        {
                            b.state = Do.Wait;
                            b.t = 3;
                        }
                        else b.state = b.plot >= 0 && !Glitter.I.clean[b.plot] ? Do.Go : Do.Idle;
                    }
                    break;
                case Do.Wait:
                    // the network is full: sit by the door and wiggle until there's room
                    b.t -= dt;
                    if (b.t <= 0)
                    {
                        b.t = 3;
                        float k = Net.I.Deposit(b.home, b.load);
                        b.load -= k;
                        if (b.load <= .1f) b.state = Do.Idle;
                    }
                    break;
            }
        }
        void Bug(Bot b, float dt)
        {
            float spd = 4.2f * S.BugSpeed;
            switch (b.state)
            {
                case Do.Idle:
                    b.open = Mathf.MoveTowards(b.open, 0, dt * 2);
                    b.t -= dt;
                    if (b.t > 0) break;
                    b.t = 2;
                    int p = NearDirty(b.home.p.plot, 9 + Mathf.RoundToInt(S.Lvl("bugwings") * 2.5f), false);
                    if (p >= 0)
                    {
                        b.plot = p;
                        claimed.Add(p);
                        Mow(b, p, .9f);
                        b.state = Do.Go;
                    }
                    break;
                case Do.Go:
                    b.open = Mathf.MoveTowards(b.open, 1, dt * 3);
                    if (b.path.Count == 0 || Walk(b, b.path[0], spd * 2.2f, dt, true)) b.state = Do.Mow;
                    break;
                case Do.Mow:
                    b.open = Mathf.MoveTowards(b.open, 0, dt * 3);
                    if (Glitter.I.clean[b.plot] || b.step >= b.path.Count)
                    {
                        Release(b);
                        b.state = b.load > .5f ? Do.Lob : Do.Idle;
                        b.t = 0;
                        break;
                    }
                    if (Walk(b, b.path[b.step], spd, dt, false)) b.step++;
                    b.load += Glitter.I.Sweep(b.pos + b.fwd * .3f, b.fwd, .5f, .3f, BugCap - b.load, 1);
                    if (b.load >= BugCap - .01f)
                    {
                        b.state = Do.Lob;
                        b.t = 0;
                    }
                    break;
                case Do.Lob:
                    b.open = Mathf.MoveTowards(b.open, 1, dt * 3);
                    b.t += dt;
                    if (b.t < .6f) break;
                    var c = NearestCatcher(b.pos, 45);
                    var from = b.pos + b.pos.normalized * .8f;
                    if (c != null)
                    {
                        var mouth = c.pos + c.up * 3.2f;
                        World.I.Throw(new Jar { kg = b.load }, from, World.Lob(from, mouth, 1.6f), false);
                    }
                    else
                    {
                        // nowhere to send it: straight to space, at the raw price
                        Game.I.Sell(b.load, 0, from, 1, 0, true);
                        if (Near(b.pos)) Vfx.Shot(from, b.pos.normalized, b.load * .3f);
                    }
                    b.load = 0;
                    if (Near(b.pos)) Sfx.Play("lob", .6f, .1f, b.pos);
                    b.state = b.plot >= 0 && !Glitter.I.clean[b.plot] ? Do.Go : Do.Idle;
                    b.t = .3f;
                    break;
            }
        }
        static bool Near(Vector3 p) => Camera.main && (Camera.main.transform.position - p).sqrMagnitude < 60 * 60;
        void Release(Bot b)
        {
            if (b.plot >= 0) claimed.Remove(b.plot);
        }
        Net.Bld NearestCatcher(Vector3 p, float range)
        {
            Net.Bld best = null;
            float bd = range * range;
            foreach (var x in Net.I.all)
                if (x.def.id == "catcher")
                {
                    float d = (x.pos - p).sqrMagnitude;
                    if (d < bd)
                    {
                        bd = d;
                        best = x;
                    }
                }
            return best;
        }
        /// Nearest dirty, unclaimed plot within `rings` steps of a plot (breadth first, so the closest come first).
        int NearDirty(int from, int rings, bool skipBuildings)
        {
            var P = Planet.I;
            var seen = new HashSet<int> { from };
            var ring = new List<int> { from };
            for (int r = 0; r <= rings; r++)
            {
                var next = new List<int>();
                foreach (var i in ring)
                {
                    if (!Glitter.I.clean[i] && !claimed.Contains(i) && Net.I.occ[i] == -1) return i;
                    foreach (var n in P.nb[i])
                        if (seen.Add(n)) next.Add(n);
                }
                ring = next;
            }
            return -1;
        }

        // ---------------- drawing ----------------
        void Draw()
        {
            var cam = Camera.main;
            if (!cam) return;
            var cp = cam.transform.position;
            // bunbots
            m0.Clear(); m1.Clear(); m2.Clear();
            foreach (var b in bots)
            {
                if (b.kind != Kind.Bun || (b.pos - cp).sqrMagnitude > 120 * 120) continue;
                var up = b.pos.normalized;
                float hop = b.state == Do.Idle || b.state == Do.Wait ? Mathf.Abs(Mathf.Sin(Time.time * 3 + b.seed)) * .06f : Mathf.Abs(Mathf.Sin(b.hop)) * .14f;
                var rot = Quaternion.LookRotation(Vector3.ProjectOnPlane(b.fwd, up).normalized, up); // models face +Z after import
                var m = Matrix4x4.TRS(b.pos + up * hop, rot, Vector3.one);
                m0.Add(m);
                float flop = Mathf.Sin(b.hop * 2) * 12 + (b.state == Do.Wait ? Mathf.Sin(Time.time * 9) * 20 : 0);
                m1.Add(m * earL * Matrix4x4.Rotate(Quaternion.Euler(flop, 0, 0)));
                m2.Add(m * earR * Matrix4x4.Rotate(Quaternion.Euler(-flop, 0, 0)));
            }
            Art.Draw(bunBody, m0);
            Art.Draw(bunEarL, m1);
            Art.Draw(bunEarR, m2);
            m0.Clear(); m1.Clear(); m2.Clear();
            foreach (var b in bots)
            {
                if (b.kind != Kind.Bug || (b.pos - cp).sqrMagnitude > 160 * 160) continue;
                var up = b.pos.normalized;
                var rot = Quaternion.LookRotation(Vector3.ProjectOnPlane(b.fwd, up).normalized, up);
                float wob = b.open > .1f ? Mathf.Sin(Time.time * 30 + b.seed) * 6 * b.open : 0;
                var m = Matrix4x4.TRS(b.pos, rot, Vector3.one);
                m0.Add(m);
                float a = b.open * 55 + wob;
                m1.Add(m * shellL * Matrix4x4.Rotate(Quaternion.Euler(0, 0, -a)));
                m2.Add(m * shellR * Matrix4x4.Rotate(Quaternion.Euler(0, 0, a)));
            }
            Art.Draw(bugBody, m0);
            Art.Draw(bugShellL, m1);
            Art.Draw(bugShellR, m2);
        }
    }
}
