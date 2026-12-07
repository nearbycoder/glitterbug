using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// Buildings on plots. Buildings on neighbouring plots join into a network that shares one store of glitter, sequins and
    /// gems, shares power, and sells through any Launch Pad in it. Glowing tubes join neighbours.
    [DefaultExecutionOrder(-40)]
    public class Net : MonoBehaviour
    {
        public static Net I;
        public class Bld
        {
            public Placed p;
            public BuildDef def;
            public GameObject go;
            public Transform part, part2;    // the moving bit: sunflower head, sifter drum, fuser plunger, rocket, bulb glow
            public int net = -1;
            public float anim, busy;
            public Vector3 pos, up;
            public Renderer glow;
            public Light lamp;      // a warm pool of light that fades in at night
            public float lampMax;
            public Vector3 rest;
        }
        public class Network
        {
            public readonly List<Bld> b = new List<Bld>();
            public float glitter, sequins, gems, energy, cap, energyCap, power, use, sat = 1;
            public float Stock => glitter + sequins + gems;
            public bool HasPad, HasRefine;
            public float launchT;
        }
        public readonly List<Bld> all = new List<Bld>();
        public readonly List<Network> nets = new List<Network>();
        public int[] occ;  // building index per plot, -1 free, -2 reserved (stations)
        readonly List<GameObject> tubes = new List<GameObject>();
        static State S => Game.I.S;

        void Awake() => I = this;
        void Start()
        {
            occ = new int[Planet.I.Count];
            for (int i = 0; i < occ.Length; i++) occ[i] = -1;
            // station plots and their rings are reserved
            foreach (var p in World.I.reserved) occ[p] = -2;
            World.Catch += Catch;
        }
        void OnDestroy() => World.Catch -= Catch;

        public bool Free(int plot) => occ[plot] == -1;
        public Bld At(int plot) => occ[plot] >= 0 ? all[occ[plot]] : null;

        // ---------------- placing ----------------
        public void Restore()
        {
            foreach (var b in all)
            {
                World.I.RemoveSolids(b);
                World.I.RemoveUses(b);
                Destroy(b.go);
            }
            all.Clear();
            for (int i = 0; i < occ.Length; i++)
                if (occ[i] >= 0) occ[i] = -1;
            foreach (var p in S.built) Spawn(p, false);
            Relink();
            // put stock back into the networks
            foreach (var b in all)
            {
                if (b.net < 0) continue;
                var n = nets[b.net];
                n.glitter += b.p.stock;
                n.sequins += b.p.sequins;
                n.gems += b.p.gems;
                n.energy += b.p.energy;
            }
        }
        /// Writes each network's stock back onto its first building, for saving.
        public void Flush()
        {
            foreach (var b in all) b.p.stock = b.p.sequins = b.p.gems = b.p.energy = 0;
            foreach (var n in nets)
                if (n.b.Count > 0)
                {
                    var f = n.b[0].p;
                    f.stock = n.glitter;
                    f.sequins = n.sequins;
                    f.gems = n.gems;
                    f.energy = n.energy;
                }
        }
        public Bld Place(string id, int plot)
        {
            var p = new Placed { id = id, plot = plot };
            S.built.Add(p);
            S.Set("ever_" + id, 1);
            var b = Spawn(p, true);
            Relink();
            Bots.I?.OnBuilt(b);
            Game.Dirty();
            return b;
        }
        public void Remove(Bld b)
        {
            Flush();
            // hand this building's share of the stock to a neighbour in the same network
            if (b.net >= 0)
                foreach (var x in nets[b.net].b)
                    if (x != b)
                    {
                        x.p.stock += b.p.stock;
                        x.p.sequins += b.p.sequins;
                        x.p.gems += b.p.gems;
                        break;
                    }
            S.built.Remove(b.p);
            Bots.I?.OnRemoved(b);
            World.I.RemoveSolids(b);
            World.I.RemoveUses(b);
            Destroy(b.go);
            int idx = all.IndexOf(b);
            all.RemoveAt(idx);
            for (int i = 0; i < occ.Length; i++)
            {
                if (occ[i] == idx) occ[i] = -1;
                else if (occ[i] > idx) occ[i]--;
            }
            float stock = 0;
            if (b.net >= 0) stock = nets[b.net].Stock;
            Relink();
            // the network's stock stays with what's left of it (it's on the first building in the flush)
            foreach (var n in nets) n.glitter = n.sequins = n.gems = 0;
            foreach (var x in all)
            {
                if (x.net < 0) continue;
                var n = nets[x.net];
                n.glitter += x.p.stock;
                n.sequins += x.p.sequins;
                n.gems += x.p.gems;
            }
            Flora.I?.Refresh(b.p.plot);
            Game.Dirty();
        }
        Bld Spawn(Placed p, bool fresh)
        {
            var def = Content.Building(p.id);
            var P = Planet.I;
            var d = P.dir[p.plot];
            var b = new Bld { p = p, def = def };
            // sit on the lowest corner so nothing floats on a slope
            float low = Planet.Radius(d);
            foreach (var c in P.corner[p.plot]) low = Mathf.Min(low, Planet.Radius(Vector3.Lerp(d, c, .8f).normalized));
            b.up = d;
            b.pos = d * low;
            b.go = new GameObject(def.name);
            b.go.transform.SetParent(transform, false);
            b.go.transform.position = b.pos;
            // face the nearest station, so the fronts look at where you usually come from
            var st = World.I.NearestStation(b.pos, false);
            b.go.transform.rotation = World.Facing(b.pos, st != null ? st.cannon.position : Vector3.up * 200) * Quaternion.Euler(0, p.rot * 60, 0);
            // hex plinth under every building (corner at +X like the plot's first corner is roughly)
            var pl = Art.Spawn("Plinth", b.go.transform);
            var e = P.corner[p.plot][0] - d;
            pl.transform.rotation = Quaternion.LookRotation(Vector3.Cross(Vector3.ProjectOnPlane(e, d).normalized, d), d);
            pl.transform.position = b.pos;
            float sc = Mathf.Clamp(P.scale[p.plot] / 3.1f, .85f, 1.1f);
            pl.transform.localScale = Vector3.one * sc;
            var m = Art.Spawn(def.model, b.go.transform);
            m.transform.localPosition = new Vector3(0, .35f, 0);
            b.part = Art.Find(m.transform, def.id switch {
                "sunflower" => "Head", "sifter" => "Drum", "fuser" => "Plunger", "pad" => "Rocket", "bulb" => "Glow", "garage" => "Door", _ => "-"
            });
            if (def.id == "fuser") b.part2 = Art.Find(m.transform, "Gem");
            if (b.part) b.rest = b.part.localPosition;
            if (b.part && def.id == "bulb") b.glow = b.part.GetComponent<Renderer>();
            // night lamp: each building throws a little coloured light onto its plinth and the ground round it
            if (def.id != "sunflower")
            {
                var lg = new GameObject("Lamp");
                lg.transform.SetParent(b.go.transform, false);
                lg.transform.position = b.pos + d * 2.2f + b.go.transform.forward * 1.1f;
                b.lamp = lg.AddComponent<Light>();
                b.lamp.type = LightType.Point;
                b.lamp.shadows = LightShadows.None;
                b.lamp.range = def.id == "bulb" ? 11 : 7;
                b.lamp.color = def.id switch
                {
                    "bulb" => new Color(1f, .9f, .6f), "hutch" => new Color(1f, .72f, .82f), "pad" => new Color(1f, .8f, .55f),
                    "sifter" or "fuser" => new Color(.8f, .7f, 1f), "catcher" or "hive" => new Color(.6f, 1f, .85f), _ => new Color(1f, .85f, .7f)
                };
                b.lampMax = def.id == "bulb" ? 4.5f : 2.2f;
                b.lamp.intensity = 0;
                b.lamp.enabled = false;
            }
            int idx = all.Count;
            all.Add(b);
            occ[p.plot] = idx;
            World.I.AddSolid(b.pos, def.radius * .75f, .5f, b, true);
            World.I.AddSolid(b.pos, def.radius * .55f, 2.6f, b, false);
            World.I.AddUse(b.pos, def.radius + 1.6f, () => UsePrompt(b), () => Use(b), b, 0);
            if (fresh)
            {
                Vfx.Confetti(b.pos + d * 2, 30);
                Vfx.Puff(b.pos, d, 10);
                b.anim = 1;
            }
            Flora.I?.Refresh(p.plot);
            return b;
        }
        string UsePrompt(Bld b)
        {
            if (Tools.I.Def.build) return $"[USE] Pack up the {b.def.name} (full refund)";
            if (b.def.id == "garage") return "[USE] Garage";
            if (b.net < 0) return null;
            var n = nets[b.net];
            if (n.Stock >= 1 && !n.HasPad) return $"[USE] Collect {Num.Kg(n.Stock)} from this network";
            if (b.def.id == "catcher" && Tools.I.Held > 0) return $"[USE] Drop your glitter in the Catcher";
            return null;
        }
        void Use(Bld b)
        {
            if (Tools.I.Def.build)
            {
                Sfx.Play("unbuild");
                Game.I.Refund(b.def.cost);
                Vfx.Puff(b.pos, b.up, 12);
                Remove(b);
                return;
            }
            if (b.def.id == "garage")
            {
                Ui.I.Open("garage");
                return;
            }
            var n = nets[b.net];
            if (b.def.id == "catcher" && Tools.I.Held > 0)
            {
                float room = n.cap - n.Stock;
                float got = Tools.I.DeliverAll(b.pos, j =>
                {
                    if (j.kg > room) return false;
                    room -= j.kg;
                    Add(n, j.goods, j.kg);
                    return true;
                });
                if (got > 0) Sfx.Play("catch");
                return;
            }
            // fill jars from the network, refined goods first
            int jars = 0;
            while (n.Stock >= .5f && !Tools.I.RackFull)
            {
                int g = n.gems > .5f ? 2 : n.sequins > .5f ? 1 : 0;
                float kg = Mathf.Min(g == 2 ? n.gems : g == 1 ? n.sequins : n.glitter, 40);
                if (g == 2) n.gems -= kg;
                else if (g == 1) n.sequins -= kg;
                else n.glitter -= kg;
                Tools.I.GiveJar(new Jar { kg = kg, goods = g });
                jars++;
            }
            if (jars > 0) Sfx.Play("pack");
            else
            {
                Sfx.Play("nope");
                Game.Say("Your rack is full.", 2, "point");
            }
        }
        public static void Add(Network n, int goods, float kg)
        {
            if (goods == 2) n.gems += kg;
            else if (goods == 1) n.sequins += kg;
            else n.glitter += kg;
        }
        /// Puts glitter into a building's network. Returns how much fitted.
        public float Deposit(Bld b, float kg)
        {
            if (b.net < 0) return 0;
            var n = nets[b.net];
            float room = Mathf.Max(0, n.cap - n.Stock);
            float k = Mathf.Min(room, kg);
            n.glitter += k;
            return k;
        }
        public float Room(Bld b) => b.net < 0 ? 0 : Mathf.Max(0, nets[b.net].cap - nets[b.net].Stock);
        bool Catch(Vector3 at, Jar j)
        {
            foreach (var b in all)
            {
                if (b.def.id != "catcher" || b.net < 0) continue;
                var mouth = b.pos + b.up * 3.2f;
                if ((at - mouth).sqrMagnitude < 2.2f * 2.2f)
                {
                    var n = nets[b.net];
                    Add(n, j.goods, j.kg); // catchers always take the jar; the store can overflow a little
                    Vfx.Sparkle(mouth, 6, .5f);
                    Sfx.Play("catch", .8f, .1f, mouth);
                    b.anim = .6f;
                    return true;
                }
            }
            return false;
        }

        // ---------------- networks ----------------
        void Relink()
        {
            foreach (var t in tubes) Destroy(t);
            tubes.Clear();
            nets.Clear();
            foreach (var b in all) b.net = -1;
            var P = Planet.I;
            foreach (var b in all)
            {
                if (b.net >= 0) continue;
                var n = new Network();
                int ni = nets.Count;
                nets.Add(n);
                var q = new Queue<Bld>();
                b.net = ni;
                q.Enqueue(b);
                while (q.Count > 0)
                {
                    var x = q.Dequeue();
                    n.b.Add(x);
                    foreach (var nb in P.nb[x.p.plot])
                    {
                        var y = At(nb);
                        if (y == null) continue;
                        if (y.net < 0)
                        {
                            y.net = ni;
                            q.Enqueue(y);
                        }
                        if (all.IndexOf(y) > all.IndexOf(x)) Tube(x, y);
                    }
                }
                foreach (var x in n.b)
                {
                    n.cap += x.def.store;
                    if (x.def.id == "pad") n.HasPad = true;
                    if (x.def.id == "sifter" || x.def.id == "fuser") n.HasRefine = true;
                    if (x.def.id == "bulb") n.energyCap += 360; // tuned with tools/sim (was 120)
                }
            }
        }
        void Tube(Bld a, Bld b)
        {
            var t = Art.Spawn("Tube", transform);
            var pa = a.pos + a.up * .75f;
            var pb = b.pos + b.up * .75f;
            t.transform.position = (pa + pb) * .5f;
            // the tube runs along its local Y in Blender, which is Unity's -Z after the axis swap; stretch it on that axis
            var dir = pb - pa;
            t.transform.rotation = Quaternion.LookRotation(dir, (pa + pb).normalized);
            t.transform.localScale = new Vector3(1, 1, dir.magnitude);
            tubes.Add(t);
        }

        // ---------------- running ----------------
        void Update()
        {
            if (!Game.I || !Game.I.playing) return;
            float dt = Time.deltaTime;
            var sun = Sky.I ? Sky.I.SunDir : Vector3.up;
            foreach (var n in nets)
            {
                // power: sunflowers by daylight, bulbs smooth it out
                n.power = n.use = 0;
                foreach (var b in n.b)
                {
                    if (b.def.power > 0)
                    {
                        float light = Mathf.Clamp01(Vector3.Dot(b.up, sun) * 2.5f + .15f);
                        n.power += b.def.power * light * S.PetalPower;
                    }
                    else if (b.def.power < 0) n.use -= b.def.power;
                }
                float spare = n.power - n.use;
                if (spare >= 0)
                {
                    n.energy = Mathf.Min(n.energyCap, n.energy + spare * dt);
                    n.sat = n.use > 0 ? 1 : 0;
                }
                else
                {
                    float need = -spare * dt;
                    float give = Mathf.Min(need, n.energy);
                    n.energy -= give;
                    n.sat = n.use > 0 ? Mathf.Clamp01((n.power + give / dt) / n.use) : 0;
                }
                // refining
                foreach (var b in n.b)
                {
                    b.busy = 0;
                    if (b.def.id == "sifter" && n.glitter > 0)
                    {
                        float k = Mathf.Min(n.glitter, 2f * S.RefineSpeed * n.sat * dt); // kg/s per Sifter, tuned with tools/sim (was .5)
                        n.glitter -= k;
                        n.sequins += k;
                        S.Inc("sequins", k);
                        b.busy = k > 0 ? n.sat : 0;
                    }
                    else if (b.def.id == "fuser" && n.glitter > 0 && n.sequins > 0)
                    {
                        float k = Mathf.Min(Mathf.Min(n.glitter, n.sequins), 1f * S.RefineSpeed * n.sat * dt); // kg/s per Fuser, tuned with tools/sim (was .35)
                        n.glitter -= k;
                        n.sequins -= k;
                        n.gems += 2 * k;
                        S.Inc("gems", 2 * k);
                        b.busy = k > 0 ? n.sat : 0;
                    }
                }
                // launching
                if (n.HasPad)
                {
                    n.launchT -= dt;
                    bool ready = n.HasRefine ? n.sequins + n.gems >= 4 || n.glitter > n.cap * .8f : n.Stock >= 2;
                    if (n.launchT <= 0 && ready)
                    {
                        n.launchT = 9;
                        Launch(n);
                    }
                }
            }
            Animate(dt, sun);
        }
        void Launch(Network n)
        {
            Bld pad = n.b.Find(b => b.def.id == "pad");
            var at = pad.pos + pad.up * 2;
            double v = 0;
            float kg = n.HasRefine ? n.sequins + n.gems : n.Stock;
            if (!n.HasRefine || n.glitter > n.cap * .8f)
            {
                v += Game.I.Sell(n.glitter, 0, at, 1, 0, true);
                n.glitter = 0;
            }
            v += Game.I.Sell(n.sequins, 1, at, 1, 0, true);
            v += Game.I.Sell(n.gems, 2, at, 1, 0, true);
            n.sequins = n.gems = 0;
            S.Inc("launches");
            pad.anim = 1;
            Ui.Pay(v, at, 0);
            Sfx.Play("launch", .9f, .06f, at);
            Vfx.Shot(at, pad.up, kg * .5f);
        }
        void Animate(float dt, Vector3 sun)
        {
            float night = Sky.I ? Sky.I.Night : 0;
            var cam = Camera.main ? Camera.main.transform.position : Vector3.zero;
            foreach (var b in all)
            {
                if (b.lamp)
                {
                    // only nearby lamps, and only after dusk; Bulbs shine brighter the fuller their network's battery
                    float k = Mathf.Clamp01((night - .25f) / .5f);
                    if (b.def.id == "bulb" && b.net >= 0) k *= .35f + .65f * (nets[b.net].energyCap > 0 ? nets[b.net].energy / nets[b.net].energyCap : 0);
                    bool on = k > .01f && (b.pos - cam).sqrMagnitude < 90 * 90;
                    if (b.lamp.enabled != on) b.lamp.enabled = on;
                    if (on) b.lamp.intensity = k * b.lampMax * (1 + Mathf.Sin(Time.time * 2.1f + b.p.plot) * .04f);
                }
                if (b.anim > 0)
                {
                    b.anim = Mathf.MoveTowards(b.anim, 0, dt * 1.2f);
                    float s = 1 + Mathf.Sin(b.anim * Mathf.PI * 3) * b.anim * .08f;
                    b.go.transform.localScale = new Vector3(1 / s, s, 1 / s);
                }
                if (!b.part) continue;
                switch (b.def.id)
                {
                    case "sunflower":
                        // turn the head towards the sun when it's up, droop at night
                        var want = Vector3.Dot(b.up, sun) > -.1f ? Quaternion.LookRotation(-Vector3.ProjectOnPlane(sun, b.up).normalized - sun * .5f, b.up)
                                                                 : Quaternion.LookRotation(b.go.transform.forward - b.up * .6f, b.up);
                        b.part.rotation = Quaternion.Slerp(b.part.rotation, want, 1 - Mathf.Exp(-1.5f * dt));
                        break;
                    case "sifter":
                        b.part.localRotation *= Quaternion.Euler(b.busy * 140 * dt, 0, 0);
                        break;
                    case "fuser":
                        b.part.localPosition = new Vector3(b.part.localPosition.x, b.part.localPosition.y,
                                                           b.part.localPosition.z) ;
                        b.part.localScale = new Vector3(1, 1 - .25f * b.busy * Mathf.Abs(Mathf.Sin(Time.time * 3)), 1);
                        if (b.part2) b.part2.localRotation *= Quaternion.Euler(0, 90 * dt * (.3f + b.busy), 0);
                        break;
                    case "pad":
                        float h = b.anim > 0 ? Mathf.Sin((1 - b.anim) * Mathf.PI) * 6 : 0;
                        b.part.localPosition = b.rest + Vector3.up * h;
                        break;
                    case "bulb":
                        if (b.glow && b.net >= 0)
                        {
                            var n = nets[b.net];
                            float f = n.energyCap > 0 ? n.energy / n.energyCap : 0;
                            var mpb = new MaterialPropertyBlock();
                            mpb.SetVector("_Tint", new Vector4(.4f + .6f * f, .4f + .6f * f, .3f + .4f * f, 1));
                            b.glow.SetPropertyBlock(mpb);
                        }
                        break;
                }
            }
        }
        public int Count(string id)
        {
            int c = 0;
            foreach (var b in all)
                if (b.def.id == id) c++;
            return c;
        }
    }
}
