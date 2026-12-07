using System;
using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// Things you can bump into and stand on, things you can use, the four stations, and jars in flight.
    [DefaultExecutionOrder(-60)]
    public class World : MonoBehaviour
    {
        public static World I;

        // ---------------- solids ----------------
        public class Solid
        {
            public Vector3 pos;  // base centre on the ground
            public float r, h;   // radius and height
            public bool walkOn;  // you can stand on top
            public object owner;
        }
        public readonly List<Solid> solids = new List<Solid>();
        public Solid AddSolid(Vector3 pos, float r, float h, object owner = null, bool walkOn = true)
        {
            var s = new Solid { pos = pos, r = r, h = h, owner = owner, walkOn = walkOn };
            solids.Add(s);
            return s;
        }
        public void RemoveSolids(object owner) => solids.RemoveAll(s => s.owner == owner);
        /// Pushes a body at np out of every solid it overlaps (below its top).
        public Vector3 Collide(Vector3 np, float r, float alt)
        {
            for (int k = 0; k < solids.Count; k++)
            {
                var s = solids[k];
                var d = np - s.pos;
                float reach = s.r + r;
                if (d.sqrMagnitude > (reach + s.h + 2) * (reach + s.h + 2)) continue;
                var up = s.pos.normalized;
                float h = Vector3.Dot(d, up);
                if (h > s.h - .05f || h < -2) continue;
                var flat = d - up * h;
                float m = flat.magnitude;
                if (m < reach && m > 1e-4f) np += flat / m * (reach - m);
            }
            return np;
        }
        /// Ground radius under a direction for a body at altitude alt (radius from the centre): terrain or the top of a solid.
        public float GroundAt(Vector3 up, float alt)
        {
            float g = Planet.Radius(up);
            var p = up * alt;
            for (int k = 0; k < solids.Count; k++)
            {
                var s = solids[k];
                if (!s.walkOn) continue;
                var d = p - s.pos;
                if (d.sqrMagnitude > (s.r + s.h + 2) * (s.r + s.h + 2)) continue;
                var su = s.pos.normalized;
                float h = Vector3.Dot(d, su);
                var flat = d - su * h;
                if (flat.sqrMagnitude < s.r * s.r * .8f && h >= s.h - .45f) g = Mathf.Max(g, s.pos.magnitude + s.h);
            }
            return g;
        }

        // ---------------- things you can use ----------------
        public class Use
        {
            public Vector3 pos;
            public float radius = 3;
            public Func<string> prompt;   // null or empty hides it
            public Action act;
            public Func<bool> hold;        // when set, the use is a hold (survey, untie): returns false to cancel
            public float holdTime;
            public object owner;
            public int priority;
        }
        public readonly List<Use> uses = new List<Use>();
        public Use current;
        public string prompt;
        public float holdT;
        public Use AddUse(Vector3 pos, float radius, Func<string> prompt, Action act, object owner = null, int priority = 0)
        {
            var u = new Use { pos = pos, radius = radius, prompt = prompt, act = act, owner = owner, priority = priority };
            uses.Add(u);
            return u;
        }
        public void RemoveUses(object owner) => uses.RemoveAll(u => u.owner == owner);

        // ---------------- stations ----------------
        public class Station
        {
            public int index;
            public Vector3 dir;
            public Transform root, cannon, barrel, locker, tele, mouth, muzzle;
            public Vector3 barrelRest;
            public bool Open => Game.I.S.stations[index];
            public Vector3 Mouth => mouth ? mouth.position : cannon ? cannon.position + cannon.up * 1.5f : dir * 160;
            public Vector3 Muzzle => muzzle ? muzzle.position : Mouth + cannon.up * 3;
            public GameObject closedSign;
        }
        public Station[] stations;
        public Transform mop;

        void Awake()
        {
            I = this;
        }
        void Start()
        {
            BuildStations();
        }
        public static Quaternion Facing(Vector3 at, Vector3 towards)
        {
            var up = at.normalized;
            var f = Vector3.ProjectOnPlane(towards - at, up);
            if (f.sqrMagnitude < 1e-4f) f = Vector3.ProjectOnPlane(Vector3.forward, up);
            if (f.sqrMagnitude < 1e-4f) f = Vector3.ProjectOnPlane(Vector3.right, up);
            return Quaternion.LookRotation(f.normalized, up);
        }
        /// A point on the ground a given distance and bearing from a direction. Bearing 0 faces the planet's north.
        public static Vector3 Offset(Vector3 d, float metres, float bearing)
        {
            d.Normalize();
            var n = Vector3.ProjectOnPlane(Vector3.up, d);
            if (n.sqrMagnitude < 1e-4f) n = Vector3.ProjectOnPlane(Vector3.forward, d);
            n.Normalize();
            var dirT = Quaternion.AngleAxis(bearing, d) * n;
            return Planet.Ground(Quaternion.AngleAxis(metres / Planet.R * Mathf.Rad2Deg, Vector3.Cross(d, dirT)) * d);
        }
        void BuildStations()
        {
            stations = new Station[4];
            for (int i = 0; i < 4; i++)
            {
                var d = Planet.Stations[i];
                var st = stations[i] = new Station { index = i, dir = d };
                var root = new GameObject("Station_" + Planet.StationNames[i]).transform;
                root.SetParent(transform, false);
                st.root = root;
                var c = Planet.Ground(d);
                root.position = c;
                root.rotation = Facing(c, c + Vector3.ProjectOnPlane(Vector3.up, d) + Vector3.forward * .01f);
                var plat = Art.Spawn(i == 0 ? "BaseStation" : "Station", root);
                AddSolid(c, i == 0 ? 5.9f : 4.1f, i == 0 ? 7.5f : 4.8f, st, false);
                int idx = i;
                // cannon in front of the dome, its mouth facing the dome so you walk up to it
                var cp = Offset(d, i == 0 ? 15 : 12, 0);
                st.cannon = Art.Spawn("Cannon", root).transform;
                st.cannon.position = cp;
                st.cannon.rotation = Facing(cp, c);
                st.barrel = Art.Find(st.cannon, "Barrel");
                st.mouth = Art.Find(st.cannon, "Mouth");
                st.muzzle = Art.Find(st.cannon, "Muzzle");
                if (st.barrel) st.barrelRest = st.barrel.localPosition;
                AddSolid(cp, 1.9f, 2.4f, st, false);
                AddUse(st.Mouth, 4.5f, () => CannonPrompt(idx), () => CannonUse(idx), st, 2);
                // teleporter off to one side
                var tp = Offset(d, i == 0 ? 12 : 10, -55);
                st.tele = Art.Spawn("Teleporter", root).transform;
                st.tele.position = tp;
                st.tele.rotation = Facing(tp, cp);
                AddUse(tp, 2.6f, () => TelePrompt(idx), () => TeleUse(idx), st, 1);
                if (i == 0)
                {
                    var lp = Offset(d, 12, 55);
                    st.locker = Art.Spawn("Locker", root).transform;
                    st.locker.position = lp;
                    st.locker.rotation = Facing(lp, Offset(d, 9, 0));
                    AddSolid(lp, 1.0f, 2.4f, st, false);
                    AddUse(lp, 3.4f, () => "[USE] Supply Locker", () => Ui.I.Open("locker"), st, 1);
                    // between the teleporter and the cannon, looking out over the glitter with the cannon on the right
                    spawn = Offset(d, 9.5f, -22);
                    spawnLook = Offset(d, 40, -22);
                }
                else
                {
                    st.closedSign = new GameObject("Closed");
                    st.closedSign.transform.SetParent(st.cannon, false);
                }
                // the station grounds start clean and can't be built on
                var near = new List<int>();
                Planet.I.Near(d, 19, near);
                foreach (var n in near)
                    if (Planet.Arc(Planet.I.dir[n], d) < 19)
                    {
                        Glitter.I.Finish(n, 2);
                        reserved.Add(n);
                    }
            }
        }
        public Vector3 spawn, spawnLook;
        readonly List<(Vector3 c, Vector3 f, float w, float d)> keep = new List<(Vector3, Vector3, float, float)>();
        /// Clears glitter under something solid (props, rocks, wrecks) and remembers it, so Encore can clear it again.
        public void KeepClean(Vector3 c, Vector3 f, float w, float d)
        {
            keep.Add((c, f, w, d));
            Glitter.I.Sweep(c, f, w, d, 1e9f, 2, .3f);
        }
        public void ResetStations()
        {
            foreach (var p in reserved) Glitter.I.Finish(p, 2);
            foreach (var k in keep) Glitter.I.Sweep(k.c, k.f, k.w, k.d, 1e9f, 2, .3f);
        }
        public readonly HashSet<int> reserved = new HashSet<int>();
        public void Restore()
        {
            foreach (var s in stations)
                if (s.closedSign) s.closedSign.SetActive(!s.Open);
        }
        public Station NearestStation(Vector3 p, bool open = true)
        {
            Station best = null;
            float bd = float.MaxValue;
            foreach (var s in stations)
            {
                if (open && !s.Open) continue;
                float d = (s.cannon.position - p).sqrMagnitude;
                if (d < bd)
                {
                    bd = d;
                    best = s;
                }
            }
            return best;
        }
        string CannonPrompt(int i)
        {
            var st = stations[i];
            var S = Game.I.S;
            if (!st.Open) return $"[USE] Repair the {Planet.StationNames[i]} cannon  <b>{Num.Money(Content.StationCost[i])}</b>";
            float kg = Tools.I.Held + CarKg(st);
            return kg > .01f ? $"[USE] Fire {Num.Kg(kg)} to the Party Planet" : null;
        }
        /// A ride-on parked (or driven) up to the cannon empties its hopper into the shot too.
        static float CarKg(Station st)
        {
            var c = Vehicles.I ? Vehicles.I.car : null;
            return c != null && (c.pos - st.cannon.position).sqrMagnitude < 16 * 16 ? c.load : 0;
        }
        void CannonUse(int i)
        {
            var st = stations[i];
            var S = Game.I.S;
            if (!st.Open)
            {
                if (!Game.I.Spend(Content.StationCost[i]))
                {
                    Sfx.Play("nope");
                    Game.Say("Repairs cost " + Num.Money(Content.StationCost[i]) + ". Sweep a bit more first!", 3, "point");
                    return;
                }
                S.stations[i] = true;
                S.Inc("stations");
                st.closedSign.SetActive(false);
                Sfx.Play("unlock");
                Vfx.Confetti(st.cannon.position + st.cannon.up * 3, 60);
                Game.Big($"{Planet.StationNames[i]} STATION OPEN", "Cannon and teleporter repaired");
                Talk.Event("station");
                return;
            }
            Fire(st, 1, 0);
        }
        /// Fires everything the player carries from a cannon.
        public void Fire(Station st, float bonus, int kind)
        {
            float kg = 0;
            double paid = 0;
            var at = st.Mouth;
            Tools.I.DeliverAll(at, j =>
            {
                paid += Game.I.Sell(j.kg, j.goods, at, bonus, kind, true);
                kg += j.kg;
                return true;
            });
            if (CarKg(st) > 0)
            {
                float ck = Vehicles.I.Unload();
                paid += Game.I.Sell(ck, 0, at, bonus, kind, true);
                kg += ck;
                Game.Dirty();
            }
            if (kg <= 0) return;
            Game.I.S.Inc("shots");
            Ui.Pay(paid, at, kind);
            Shoot(st, kg);
        }
        /// The cannon's show: recoil, a whump, confetti and a glittering shot into space.
        public void Shoot(Station st, float kg)
        {
            Sfx.Play("cannon", 1, .05f, st.cannon.position);
            if (st.barrel) recoil[st.index] = 1;
            Vfx.Confetti(st.Muzzle, 18 + (int)Mathf.Min(40, kg));
            Vfx.Shot(st.Muzzle, st.muzzle ? st.muzzle.parent.up : st.cannon.up, kg);
            if (Player.I && (Player.I.transform.position - st.cannon.position).sqrMagnitude < 100) Player.I.Shake(.25f);
        }
        readonly float[] recoil = new float[4];
        string TelePrompt(int i)
        {
            var st = stations[i];
            if (!st.Open) return "Teleporter offline: repair this station's cannon";
            return "[USE] Teleport";
        }
        void TeleUse(int i)
        {
            if (!stations[i].Open) return;
            Ui.I.Open("teleport");
        }
        public void TeleportTo(int i)
        {
            var st = stations[i];
            var p = Offset(st.dir, 11, 200);
            Player.I.Teleport(p + p.normalized * .2f, 0);
            Player.I.LookAt(st.cannon.position);
            Sfx.Play("teleport");
            Vfx.Sparkle(Player.I.transform.position + Player.I.Up, 40);
            Game.I.S.Inc("teleports");
        }

        // ---------------- jars in flight ----------------
        class Flying
        {
            public Jar jar;
            public Vector3 p, v;
            public Transform t;
            public float age;
            public bool byPlayer;
        }
        readonly List<Flying> flying = new List<Flying>();
        class Lying
        {
            public Jar jar;
            public Transform t;
            public Use use;
        }
        readonly List<Lying> lying = new List<Lying>();
        public static event Func<Vector3, Jar, bool> Catch; // networks offer to catch jars here
        public void Throw(Jar j, Vector3 from, Vector3 vel, bool byPlayer)
        {
            var go = Art.Spawn("Jar", transform);
            go.transform.position = from;
            Art.SetFill(go, j.kg, j.goods);
            flying.Add(new Flying { jar = j, p = from, v = vel, t = go.transform, byPlayer = byPlayer });
            if (byPlayer) Sfx.Play("throw");
        }
        float throwHold;
        void Update()
        {
            if (!Game.I || !Game.I.playing) return;
            float dt = Time.deltaTime;
            // cannon recoil
            for (int i = 0; i < 4; i++)
                if (stations != null && stations[i].barrel && recoil[i] > 0)
                {
                    recoil[i] = Mathf.MoveTowards(recoil[i], 0, dt * 2.5f);
                    stations[i].barrel.localPosition = stations[i].barrelRest - stations[i].barrel.localRotation * Vector3.up * Mathf.Sin(recoil[i] * Mathf.PI) * .35f;
                }
            // magnet: jars fly into nearby cannons by themselves
            var pp = Player.I.transform.position;
            if (Game.I.S.Lvl("magnet") > 0 && !Player.I.Driving)
            {
                var st = NearestStation(pp);
                if (st != null && (st.cannon.position - pp).sqrMagnitude < 14 * 14 && Game.I.S.rack.Count > 0)
                {
                    magnetT -= dt;
                    if (magnetT <= 0)
                    {
                        magnetT = .25f;
                        var j = Tools.I.TakeJar();
                        if (j != null) Throw(j, pp + Player.I.Up * 1.3f, Lob(pp + Player.I.Up * 1.3f, st.Mouth, 1.3f), true);
                    }
                }
            }
            // throwing: hold to aim (an arc shows), let go to throw
            bool held = In.Throw && !Player.I.Driving && !Player.Frozen && Game.I.S.rack.Count + (Tools.I.Load > 0 ? 1 : 0) > 0;
            if (held) throwHold += dt;
            else if (throwHold > 0)
            {
                var cam = Player.I.cam.transform;
                var j = Tools.I.TakeJar();
                if (j != null)
                {
                    var from = cam.position + cam.forward * .6f - cam.up * .2f;
                    Throw(j, from, ThrowVel(cam), true);
                    Game.I.S.Inc("throws");
                }
                throwHold = 0;
            }
            Aiming = held;
            // flying jars
            for (int i = flying.Count - 1; i >= 0; i--)
            {
                var f = flying[i];
                f.age += dt;
                f.v -= f.p.normalized * Planet.Gravity * 1.6f * dt;
                var np = f.p + f.v * dt;
                f.t.position = np;
                f.t.rotation = Quaternion.AngleAxis(f.age * 400, Vector3.Cross(f.v, np).normalized + Vector3.up * .01f) * Quaternion.LookRotation(f.v, np);
                // cannons
                bool done = false;
                foreach (var st in stations)
                {
                    if (!st.Open) continue;
                    if (Seg(f.p, np, st.Mouth) < 1.6f)
                    {
                        float bonus = f.byPlayer ? 1.1f : 1;
                        double v = Game.I.Sell(f.jar.kg, f.jar.goods, st.Mouth, bonus, f.byPlayer ? 2 : 0);
                        if (f.byPlayer)
                        {
                            Game.I.S.Inc("swish");
                            Sfx.Play("swish");
                            Ui.Swish();
                        }
                        Shoot(st, f.jar.kg);
                        done = true;
                        break;
                    }
                }
                if (!done && Catch != null)
                    foreach (Func<Vector3, Jar, bool> c in Catch.GetInvocationList())
                        if (c(np, f.jar))
                        {
                            done = true;
                            if (f.byPlayer) Sfx.Play("catch");
                            break;
                        }
                if (!done && np.magnitude < Planet.Radius(np.normalized) + .15f)
                {
                    // missed: it lies on the ground for picking up
                    Sfx.Play("jar_land", .7f, .1f, np);
                    var g = np.normalized * Planet.Radius(np.normalized);
                    f.t.position = g + np.normalized * .25f;
                    f.t.rotation = Quaternion.LookRotation(Vector3.ProjectOnPlane(f.v, np).normalized + np.normalized * .01f, np.normalized) * Quaternion.Euler(0, 0, 90);
                    var l = new Lying { jar = f.jar, t = f.t };
                    l.use = AddUse(g, 2.2f, () => $"[USE] Pick up jar ({Num.Kg(l.jar.kg)})", () => PickUp(l), l, 3);
                    lying.Add(l);
                    flying.RemoveAt(i);
                    continue;
                }
                f.p = np;
                if (done || f.age > 20)
                {
                    Destroy(f.t.gameObject);
                    flying.RemoveAt(i);
                }
            }
            UpdateUse(dt);
        }
        float magnetT;
        public static bool Aiming;
        public Vector3 ThrowVel(Transform cam)
        {
            float pw = 9.5f * Game.I.S.Throw;
            return cam.forward * pw + Player.I.Up * 2.2f + Player.I.hvel * .6f;
        }
        public static Vector3 Lob(Vector3 from, Vector3 to, float time)
        {
            var g = -from.normalized * Planet.Gravity * 1.6f;
            return (to - from) / time - .5f * g * time;
        }
        static float Seg(Vector3 a, Vector3 b, Vector3 p)
        {
            var ab = b - a;
            float t = Mathf.Clamp01(Vector3.Dot(p - a, ab) / Mathf.Max(1e-5f, ab.sqrMagnitude));
            return Vector3.Distance(a + ab * t, p);
        }
        void PickUp(Lying l)
        {
            if (Tools.I.RackFull)
            {
                Sfx.Play("nope");
                Game.Say("No room on your rack for that jar.", 2.5f, "point");
                return;
            }
            Tools.I.GiveJar(l.jar);
            Sfx.Play("pack");
            uses.Remove(l.use);
            lying.Remove(l);
            Destroy(l.t.gameObject);
        }

        // ---------------- picking what to use ----------------
        void UpdateUse(float dt)
        {
            current = null;
            prompt = null;
            if (Player.Frozen || In.Blocked)
            {
                holdT = 0;
                return;
            }
            var p = Player.I.transform.position;
            var look = Player.I.cam.transform.forward;
            float best = float.MaxValue;
            foreach (var u in uses)
            {
                float d = Vector3.Distance(u.pos, p);
                if (d > u.radius + (Player.I.Driving ? 3 : 0)) continue;
                var s = u.prompt?.Invoke();
                if (string.IsNullOrEmpty(s)) continue;
                // prefer what you're looking at, then what's near, then priority
                float facing = Vector3.Dot((u.pos - p).normalized, look);
                float score = d - facing * 1.5f - u.priority * .5f;
                if (score < best)
                {
                    best = score;
                    current = u;
                    prompt = s;
                }
            }
            if (current == null)
            {
                holdT = 0;
                return;
            }
            if (current.hold != null)
            {
                if (In.InteractHeld && current.hold())
                {
                    holdT += dt / current.holdTime;
                    if (holdT >= 1)
                    {
                        holdT = 0;
                        current.act();
                        In.Hush();
                    }
                }
                else holdT = 0;
            }
            else if (In.Interact) current.act();
        }
    }
}
