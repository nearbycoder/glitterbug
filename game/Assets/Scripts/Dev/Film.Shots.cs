using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Random = UnityEngine.Random;

namespace GB
{
    /// The shots of the trailer. Filmed in this order; the edit (art/trailer/edit.py) puts them on the music.
    public partial class Film
    {
        static Vector3 D0 => Planet.Stations[0];
        static Vector3 At(float metres, float bearing, float up = 0)
        {
            var g = World.Offset(D0, metres, bearing);
            return g + g.normalized * up;
        }
        static Vector3 Up(Vector3 p, float h) => p + p.normalized * h;
        static Vector3 Ground(Vector3 p, float h = 0) => Up(Planet.Ground(p.normalized), h);
        const BindingFlags Any = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance;
        readonly List<GameObject> props = new List<GameObject>();
        float farClip;
        int toolSlot;

        IEnumerable<(string, float, Func<IEnumerator>)> Shots()
        {
            yield return ("A_space", 8, Space);
            yield return ("B_descend", 8, Descend);
            yield return ("C_wreck", 4.5f, Wreck);
            yield return ("D_mop", 8, Mop);
            yield return ("E_sign", 4.5f, Sign);
            yield return ("F_tooth", 5, Tooth);
            yield return ("G_sweep", 3, Sweep);
            yield return ("H_pack", 2.8f, Pack);
            yield return ("I_fire", 4.5f, Fire);
            yield return ("J_stripe", 7, Stripe);
            yield return ("K_brush", 3, Brush);
            yield return ("L_mega", 3.2f, Mega);
            yield return ("M_hover", 5.5f, Hover);
            yield return ("N_bunbot", 4, Bunbot);
            yield return ("O_bugs", 5, Bugs);
            yield return ("P_fuser", 4.5f, Fuser);
            yield return ("Q_pad", 3.5f, Pad);
            yield return ("R_balloons", 4.5f, Balloons);
            yield return ("S_wreck_night", 4, WreckNight);
            yield return ("T_card", 4.5f, Card);
            yield return ("U_confetti", 6, Confetti);
            yield return ("V_night_base", 5, NightBase);
            yield return ("W_tag", 6.5f, Tag);
            // these polish the whole planet, so they come last
            yield return ("X_clean", 7, Clean);
            yield return ("Y_party", 9, Party);
            yield return ("Z_title", 14, Title);
        }

        // ---------------- the world, once ----------------
        IEnumerator Prepare()
        {
            var g = Game.I;
            var S = g.S;
            S.money = 5e7;
            for (int i = 0; i < Content.Tools.Count; i++)
                if (!S.Has(Content.Tools[i].id)) g.BuyTool(i);
            foreach (var v in Content.Vehicles)
                if (!S.Has("v:" + v.id)) g.BuyVehicle(v.id);
            for (int i = 0; i < Content.Upgrades.Count; i++)
                if (Content.Upgrades[i].id is "rack" or "bins" or "boots")
                    for (int k = 0; k < 3; k++) g.BuyUpgrade(i);
            for (int i = 1; i < 4; i++)
            {
                S.stations[i] = true;
                if (World.I.stations[i].closedSign) World.I.stations[i].closedSign.SetActive(false);
            }
            if (Net.I.all.Count < 6)
            {
                var near = new List<int>();
                Planet.I.Near(D0, 26, near);
                foreach (var i in near) Glitter.I.Finish(i, 2);
                Build(At(40, -22), 22, "pad", "hutch", "sunflower", "sunflower", "bulb", "sifter", "catcher", "hive", "fuser", "hutch", "sunflower", "hutch", "hive", "bulb");
                Build(At(30, 70), 14, "garage", "hutch", "pad", "hutch");
                Glitter.I.UploadAll();
            }
            foreach (var j in Talk.Jobs)
            {
                if (!S.seen.Contains("start_" + j.id)) S.seen.Add("start_" + j.id);
                if (!S.seen.Contains("job_" + j.id)) S.seen.Add("job_" + j.id);
            }
            S.money = 5e7;
            farClip = cam.farClipPlane;
            // let the robots get to work
            Time.timeScale = 8;
            for (float t = 0; t < 8; t += Time.unscaledDeltaTime) yield return null;
            Time.timeScale = 1;
        }
        static void Build(Vector3 c, float r, params string[] ids)
        {
            var P = Planet.I;
            var near = new List<int>();
            P.Near(c.normalized, r, near);
            near.Sort((a, b) => Vector3.Angle(P.dir[a], c).CompareTo(Vector3.Angle(P.dir[b], c)));
            int k = 0;
            foreach (var i in near)
            {
                if (k >= ids.Length) break;
                if (!Net.I.Free(i)) continue;
                Glitter.I.Finish(i, 2);
                Net.I.Place(ids[k++], i);
            }
        }

        // ---------------- between shots ----------------
        void Reset()
        {
            foreach (var o in props)
                if (o) Destroy(o);
            props.Clear();
            keys.Clear();
            follow = null;
            hand = .1f;
            shake = 0;
            hud = false;
            In.bFire = In.bAlt = In.bJump = In.bSprint = In.bInteract = In.bInteractHeld = In.bThrow = false;
            In.bMove = In.bLook = Vector2.zero;
            if (Vehicles.I.car != null) Vehicles.I.Park();
            Hush();
            Ui.I.Open(null);
            Ui.I.Quiet();
            var S = Game.I.S;
            for (int i = 0; i < S.load.Length; i++) S.load[i] = 0;
            S.rack.Clear();
            Planet.ForceAll = false;
            cam.farClipPlane = farClip;
            Home();
        }
        /// No chatter from M.O.P. unless a shot asks for it.
        void Hush()
        {
            if (typeof(Talk).GetField("q", Any)?.GetValue(Talk.I) is Queue<(string, string)> q) q.Clear();
            typeof(Talk).GetField("wait", Any)?.SetValue(Talk.I, 0f);
        }
        void Home()
        {
            free = false;
            if (cam.transform.parent != camHome) cam.transform.SetParent(camHome, false);
            cam.transform.localPosition = Vector3.zero;
            cam.transform.localRotation = Quaternion.identity;
            cam.fieldOfView = Settings.Fov;
        }
        /// The camera is on its own: no player, no arms.
        void Free(bool far = false)
        {
            free = true;
            Player.I.enabled = false;
            Tools.I.enabled = false;
            ViewModel.I.gameObject.SetActive(false);
            cam.transform.SetParent(null, true);
            if (far)
            {
                Planet.ForceAll = true;
                cam.farClipPlane = 4000;
            }
        }
        /// Through the player's eyes, holding a tool.
        void Eyes(Vector3 stand, Vector3 look, float pitch, int tool)
        {
            Home();
            Player.I.enabled = Tools.I.enabled = true;
            ViewModel.I.gameObject.SetActive(true);
            Player.I.Teleport(Ground(stand, .05f), 0);
            Player.I.LookAt(look);
            Player.I.pitch = pitch;
            if (Tools.I.slot != tool) Tools.I.Equip(tool);
            toolSlot = tool;
        }
        static int Tool(string id) => Content.Tools.FindIndex(t => t.id == id);
        void Day(Vector3 at, float t)
        {
            Sky.I.SetLocal(at, t);
            Sky.Freeze = Sky.I.time;
        }
        void K(float t, Vector3 p, Vector3 at, float fov = 45, float roll = 0, Vector3 up = default) =>
            keys.Add(new Key { t = t, p = p, at = at, fov = fov, roll = roll, up = up });
        /// Look round by this many degrees a second this frame (the bot's look is a per-frame nudge).
        static void Turn(float x, float y = 0) => In.bLook = new Vector2(x, y) * Time.deltaTime;
        IEnumerator Until(float t)
        {
            while (clock < t) yield return null;
        }
        Collect.Item NearestItem(Vector3 to, bool wreck, Func<Collect.Item, bool> ok = null)
        {
            var list = wreck ? Collect.I.wrecks : Collect.I.balloons;
            return list.Where(i => ok == null || ok(i)).OrderBy(i => Vector3.Angle(i.pos, to)).FirstOrDefault();
        }

        // ---------------- act 1: wonder ----------------
        IEnumerator Space()
        {
            Free(true);
            var v0 = Quaternion.AngleAxis(28, Vector3.up) * -Sky.PartyDir;
            Day(v0 * Planet.R, .16f);
            var side = Vector3.Cross(Vector3.up, v0).normalized;
            K(0, v0 * 560 + side * 40, side * 60, 34, 0, Vector3.up);
            K(8, Quaternion.AngleAxis(-9, Vector3.up) * v0 * 430 + side * 30, side * 45, 34, 0, Vector3.up);
            hand = .02f;
            yield break;
        }
        IEnumerator Descend()
        {
            Free();
            var b = NearestItem(At(95, 200), false, i => !Game.I.S.balloons[i.index]);
            var target = b != null ? b.balloons ? b.balloons.position : Up(b.pos, 6) : At(80, 200, 6);
            var start = At(165, 204, 38);
            var end = At(112, 201, 2.8f);
            Day(end, .21f);
            K(0, start, Up(At(120, 200), 4), 52);
            K(4.5f, Vector3.Lerp(start, end, .7f) + end.normalized * 4, target, 50);
            K(8, end, target, 46);
            yield break;
        }
        IEnumerator Wreck()
        {
            Free();
            var w = NearestItem(At(90, 140), true);
            var up = w.up;
            var side = Vector3.Cross(up, Vector3.forward).normalized;
            var fwd = Vector3.Cross(side, up);
            Day(w.pos, .08f);
            K(0, Ground(w.pos - side * 10 + fwd * 3, 2.2f), Up(w.pos, 1), 42);
            K(4.5f, Ground(w.pos - side * 8.2f + fwd * 2.4f, 1.9f), Up(w.pos, 1), 42);
            hand = .05f;
            yield break;
        }

        // ---------------- act 2: the job ----------------
        IEnumerator Mop()
        {
            Free();
            var m = Talk.I.mop;
            var up = m.position.normalized;
            var face = Vector3.ProjectOnPlane(m.forward, up).normalized;
            var side = Vector3.Cross(up, face);
            Day(m.position, .06f);
            var head = m.position + up * .2f;
            K(0, head + face * 2.9f + side * .8f + up * .25f, head, 36);
            K(8, head + face * 1.9f + side * .4f + up * .15f, head, 36);
            yield return Until(.3f);
            Game.Say("Welcome to Pompom, Technician! The universe had its birthday party here... and now look at it.", 7, "excited");
        }
        IEnumerator Sign()
        {
            Free();
            var st = World.I.stations[0];
            var root = st.root.position;
            var up = root.normalized;
            var outward = Vector3.ProjectOnPlane(World.I.spawn - root, up).normalized;
            var side = Vector3.Cross(up, outward);
            Day(root, .05f);
            K(0, root + outward * 17 + side * 5 + up * 13, root + up * 5, 40);
            K(4.5f, root + outward * 12 + side * 2 + up * 3, root + up * 5.5f, 44);
            yield break;
        }
        IEnumerator Tooth()
        {
            Eyes(At(112, 205), At(150, 207), 6, 0);
            Day(At(112, 205), .1f);
            hud = true;
            while (true)
            {
                Turn(Mathf.Sin(clock * .8f) * 3);
                yield return null;
            }
        }
        IEnumerator Sweep()
        {
            Eyes(At(100, 190), At(120, 186), 36, Tool("scrubber"));
            Day(At(100, 190), .1f);
            hud = true;
            In.bFire = true;
            In.bMove = new Vector2(0, .5f);
            while (true)
            {
                Turn(Mathf.Sin(clock * 3.4f) * 70);
                yield return null;
            }
        }
        IEnumerator Pack()
        {
            Eyes(At(104, 182), At(120, 180), 30, Tool("pushbroom"));
            Day(At(104, 182), .1f);
            hud = true;
            Game.I.S.load[toolSlot] = Tools.I.Cap * .93f;
            In.bFire = true;
            In.bMove = new Vector2(0, .4f);
            while (clock < .7f)
            {
                Turn(Mathf.Sin(clock * 3) * 50);
                yield return null;
            }
            In.bFire = false;
            In.bMove = Vector2.zero;
            Tools.I.Pack(true);
            yield return Until(1.6f);
            Game.I.S.load[toolSlot] = Tools.I.Cap * .6f;
            Tools.I.Pack(true);
        }
        IEnumerator Fire()
        {
            Free();
            var st = World.I.stations[0];
            var muzzle = st.Muzzle;
            var cp = st.cannon.position;
            var up = cp.normalized;
            var aim = (st.Muzzle - st.Mouth).normalized;
            var away = Vector3.ProjectOnPlane(cp - st.root.position, up).normalized;
            var side = Vector3.Cross(up, away);
            var eye = Ground(cp + away * 8.5f + side * 3.5f, 1.3f);
            Day(muzzle, .12f);
            K(0, eye, Up(cp, 2.2f), 46);
            K(.8f, eye, Up(cp, 2.6f), 46);
            K(4.5f, eye - away * 1.2f + up * .3f, muzzle + aim * 7, 50);
            yield return Until(.55f);
            World.I.Shoot(st, 60);
            Vfx.Firework(muzzle + aim * 2, .8f);
            shake = .6f;
        }
        Vehicles.Car Drive(string id, Vector3 at, Vector3 toward)
        {
            Home();
            var p = Ground(at, .1f);
            Vehicles.I.Summon(id, p, 0);
            var car = Vehicles.I.car;
            car.fwd = Vector3.ProjectOnPlane(toward - p, p.normalized).normalized;
            Player.I.enabled = Tools.I.enabled = true;
            typeof(Vehicles).GetMethod("GetIn", Any).Invoke(Vehicles.I, new object[] { car });
            Hush();
            return car;
        }
        IEnumerator Stripe()
        {
            var car = Drive("scooter", At(96, 160), At(140, 160));
            Free();
            ViewModel.I.gameObject.SetActive(false);
            Day(At(110, 160), .13f);
            In.bMove = new Vector2(0, 1);
            In.bFire = true;
            follow = () =>
            {
                var up = car.pos.normalized;
                float k = Mathf.SmoothStep(0, 1, Mathf.Clamp01((clock + .6f) / 7.6f));
                var side = Vector3.Cross(up, car.fwd);
                var p = car.pos - car.fwd * Mathf.Lerp(4, 9, k) + side * 1.5f + up * Mathf.Lerp(5, 12, k);
                return (p, car.pos + car.fwd * Mathf.Lerp(3, 4, k), 46f);
            };
            yield break;
        }
        IEnumerator Brush()
        {
            Eyes(At(108, 214), At(120, 216), 48, 0);
            Day(At(108, 214), .1f);
            hud = true;
            In.bFire = true;
            In.bMove = new Vector2(0, .25f);
            while (true)
            {
                Turn(Mathf.Sin(clock * 4.2f) * 55);
                yield return null;
            }
        }
        IEnumerator Mega()
        {
            Eyes(At(118, 176), At(140, 172), 30, Tool("megabroom"));
            Day(At(118, 176), .14f);
            hud = true;
            In.bFire = true;
            In.bMove = new Vector2(0, .7f);
            while (true)
            {
                Turn(Mathf.Sin(clock * 1.6f) * 40);
                yield return null;
            }
        }
        IEnumerator Hover()
        {
            var car = Drive("hoover", At(88, 232), At(120, 240));
            Free();
            ViewModel.I.gameObject.SetActive(false);
            Day(At(100, 236), .17f);
            hand = .15f;
            In.bFire = true;
            follow = () =>
            {
                var up = car.pos.normalized;
                var side = Vector3.Cross(up, car.fwd);
                float k = Mathf.Clamp01((clock + .6f) / 6f);
                var p = car.pos - car.fwd * Mathf.Lerp(7.5f, 5.5f, k) + side * Mathf.Lerp(-3, 2.5f, k) + up * 2.4f;
                return (p, car.pos + car.fwd * 4 + up * .6f, 54f);
            };
            while (true)
            {
                In.bMove = new Vector2(Mathf.Sin(clock * .9f) * .45f, 1);
                yield return null;
            }
        }

        // ---------------- act 3: robots ----------------
        Bots.Bot FindBot(Bots.Kind kind)
        {
            Bots.Bot best = null;
            foreach (var b in Bots.I.bots)
                if (b.kind == kind && (b.state == Bots.Do.Mow || b.state == Bots.Do.Go))
                {
                    best = b;
                    if (b.state == Bots.Do.Mow) break;
                }
            return best ?? Bots.I.bots.FirstOrDefault(b => b.kind == kind);
        }
        IEnumerator Bunbot()
        {
            Free();
            var b = Bots.I.bots.Where(x => x.kind == Bots.Kind.Bun && x.state == Bots.Do.Mow).OrderByDescending(x => Vector3.Angle(x.pos, x.home.pos)).FirstOrDefault() ?? FindBot(Bots.Kind.Bun);
            Day(b.pos, .1f);
            var side0 = Vector3.Cross(b.pos.normalized, b.fwd).normalized;
            follow = () =>
            {
                var up = b.pos.normalized;
                var p = Ground(b.pos + side0 * 2.2f - b.fwd * 1.2f, .8f);
                return (p, b.pos + up * .35f, 40f);
            };
            yield break;
        }
        IEnumerator Bugs()
        {
            Free();
            var site = At(40, -22);
            var hive = Find("hive", site);
            var c = hive != null ? hive.pos : site;
            Day(site, .2f);
            var back = Vector3.ProjectOnPlane(site - D0, site.normalized).normalized;
            var side = Vector3.Cross(site.normalized, back);
            K(0, Ground(c + back * 7 + side * 3, 1.6f), Up(c, 2.2f), 46);
            K(5, Up(site, 24) + back * 28, Up(site, 1), 52);
            yield break;
        }
        Net.Bld Find(string id, Vector3 near) => Net.I.all.Where(b => b.def.id == id).OrderBy(b => Vector3.Angle(b.pos, near)).FirstOrDefault();
        IEnumerator Fuser()
        {
            Free();
            var b = Find("fuser", At(40, -22)) ?? Net.I.all[0];
            var up = b.up;
            var x = Vector3.Cross(up, Vector3.forward).normalized;
            var z = Vector3.Cross(x, up);
            Day(b.pos, .27f);
            for (int i = 0; i <= 4; i++)
            {
                float a = (20 + i * 9) * Mathf.Deg2Rad;
                K(i * 4.5f / 4, Ground(b.pos + (x * Mathf.Cos(a) + z * Mathf.Sin(a)) * 6.5f, 2.2f), Up(b.pos, 1.4f), 42);
            }
            if (b.net >= 0) Net.I.nets[b.net].glitter += 200;
            yield break;
        }
        IEnumerator Pad()
        {
            Free();
            var b = Find("pad", At(40, -22)) ?? Net.I.all[0];
            var up = b.up;
            var x = Vector3.Cross(up, Vector3.forward).normalized;
            Day(b.pos, .22f);
            var eye = Ground(b.pos + x * 10, 1.5f);
            K(0, eye, Up(b.pos, 2.5f), 46);
            K(3.5f, eye - Vector3.Cross(up, x) * 1.5f + up * .4f, Up(b.pos, 4), 48);
            yield return Until(.5f);
            if (b.net >= 0)
            {
                var n = Net.I.nets[b.net];
                n.glitter = Mathf.Max(n.glitter, 160);
                typeof(Net).GetMethod("Launch", Any).Invoke(Net.I, new object[] { n });
                shake = .3f;
            }
        }

        // ---------------- act 4: night ----------------
        IEnumerator Balloons()
        {
            Free();
            var b = NearestItem(At(60, 120), false, i => !Game.I.S.balloons[i.index] && i.balloons);
            var top = b.balloons.position;
            var up = b.pos.normalized;
            var side = Vector3.Cross(up, Vector3.forward).normalized;
            Day(b.pos, .47f);
            var eye = Ground(b.pos + side * 7, 1.2f);
            K(0, eye, Up(b.pos, 1.5f), 50);
            K(4.5f, eye - side * 1.5f, top + up * 4, 56);
            yield break;
        }
        IEnumerator WreckNight()
        {
            Free();
            var w = NearestItem(At(80, 40), true);
            var up = w.up;
            var side = Vector3.Cross(up, Vector3.right).normalized;
            Day(w.pos, .5f);
            K(0, Ground(w.pos + side * 11, 1.6f), Up(w.pos, 1.5f), 44);
            K(4, Ground(w.pos + side * 8 + Vector3.Cross(up, side) * 2, 1.4f), Up(w.pos, 1.6f), 42);
            yield break;
        }
        IEnumerator Card()
        {
            var b = NearestItem(At(70, 100), false, i => !Game.I.S.balloons[i.index]);
            var up = b.pos.normalized;
            var side = Vector3.Cross(up, Vector3.forward).normalized;
            Eyes(b.pos + side * 2.4f, b.pos, 22, Tool("megabroom"));
            Day(b.pos, .12f);
            hud = true;
            yield return Until(.5f);
            typeof(Collect).GetMethod("Untie", Any).Invoke(Collect.I, new object[] { b });
            while (true)
            {
                Turn(0, -6);
                yield return null;
            }
        }
        IEnumerator Confetti()
        {
            Eyes(At(16, 175), At(40, -22), -16, Tool("megabroom"));
            Day(At(16, 175), .5f);
            var up = At(16, 175).normalized;
            float next = 0;
            int n = 0;
            while (true)
            {
                Turn(Mathf.Sin(clock * .5f) * 6);
                if (clock >= next)
                {
                    var c = Player.I.cam.transform;
                    var at = c.position + c.forward * (30 + n % 3 * 10) + c.right * (n % 2 == 0 ? -1 : 1) * (4 + n * 7 % 15) + up * (8 + n % 4 * 4);
                    Vfx.Firework(at, 2f + n % 2 * .6f);
                    Sfx.Play("firework", .7f, .2f);
                    next += .45f + n % 3 * .15f;
                    n++;
                }
                yield return null;
            }
        }
        IEnumerator NightBase()
        {
            Free();
            var site = At(40, -22);
            Day(site, .52f);
            K(0, At(20, -40, 3.5f), Up(site, 1.5f), 46);
            K(5, At(26, -2, 5.5f), Up(site, 1), 46);
            yield break;
        }
        IEnumerator Tag()
        {
            Eyes(At(110, 222), At(130, 225), 30, 0);
            Day(At(110, 222), .09f);
            hud = true;
            Game.I.S.load[0] = Tools.I.Cap * .97f;
            yield return Until(.8f);
            Game.Say("Technician? Your toothbrush is not a bucket.", 6, "stern");
            while (true)
            {
                Turn(Mathf.Sin(clock * 4) * 30);
                yield return null;
            }
        }

        // ---------------- act 5: the party ----------------
        IEnumerator Clean()
        {
            Free(true);
            var v = Quaternion.AngleAxis(-40, Vector3.up) * -Sky.PartyDir;
            Day(v * Planet.R, .1f);
            K(0, v * 470, Vector3.zero, 36, 0, Vector3.up);
            K(7, Quaternion.AngleAxis(10, Vector3.up) * v * 430, Vector3.zero, 36, 0, Vector3.up);
            hand = .02f;
            Sky.I.mirror = 0;
            // a wave of clean sweeps round the planet, then it polishes itself into a mirror ball
            var P = Planet.I;
            var from = Quaternion.AngleAxis(75, Vector3.up) * v;
            var order = Enumerable.Range(0, P.Count).OrderBy(i => Vector3.Angle(P.dir[i], from)).ToArray();
            int done = 0;
            while (true)
            {
                int want = (int)(order.Length * Mathf.SmoothStep(0, 1, Mathf.Clamp01((clock + .2f) / 4.2f)));
                for (; done < want; done++) Glitter.I.Finish(order[done], 2);
                Glitter.I.UploadAll();
                Sky.I.mirror = Mathf.SmoothStep(0, 1, Mathf.Clamp01((clock - 4f) / 2.6f));
                yield return null;
            }
        }
        readonly List<Transform> ships = new List<Transform>();
        void Ships(float tt)
        {
            if (ships.Count == 0 || !ships[0])
            {
                ships.Clear();
                for (int i = 0; i < 24; i++)
                {
                    var g = Art.Spawn("PartyShip_" + (i % 3 + 1));
                    var mpb = new MaterialPropertyBlock();
                    mpb.SetVector("_Glow", new Vector4(.13f, .11f, .15f, 0));
                    foreach (var r in g.GetComponentsInChildren<Renderer>()) r.SetPropertyBlock(mpb);
                    ships.Add(g.transform);
                    props.Add(g);
                }
            }
            for (int i = 0; i < ships.Count; i++)
            {
                float k = Mathf.Clamp01((tt - i * .25f) / 6);
                var orbitAxis = Quaternion.AngleAxis(i * 47, Vector3.up) * Vector3.right;
                var start = Sky.PartyDir * 1200 + new Vector3(Mathf.Sin(i * 3.1f), Mathf.Sin(i * 1.7f), Mathf.Sin(i * 2.3f)) * 5;
                var ring = Quaternion.AngleAxis(tt * 9 + i * 15, orbitAxis) * Vector3.Cross(orbitAxis, Vector3.up + Vector3.forward * .3f).normalized * (190 + i % 5 * 18);
                var p = Vector3.Lerp(start, ring, Mathf.SmoothStep(0, 1, k));
                var prev = ships[i].position;
                ships[i].position = p;
                if ((p - prev).sqrMagnitude > 1e-4f) ships[i].rotation = Quaternion.LookRotation(p - prev, p.normalized);
                ships[i].localScale = Vector3.one * 3.4f;
            }
        }
        float nextBoom;
        void Fireworks(float rate)
        {
            if (clock < nextBoom) return;
            nextBoom = clock + rate * (.6f + Random.value * .8f);
            var at = Random.onUnitSphere * (Planet.R + 40 + Random.value * 60);
            if (Vector3.Dot(at, cam.transform.position) < 0) at = -at;
            Vfx.Firework(at, 5);
            Sfx.Play("firework", .5f, .2f);
        }
        IEnumerator Party()
        {
            Free(true);
            var v = Quaternion.AngleAxis(-25, Vector3.up) * -Sky.PartyDir;
            Day(v * Planet.R, .1f);
            Sky.I.mirror = 1;
            var side = Vector3.Cross(Vector3.up, v).normalized;
            K(0, v * 520 + Vector3.up * 60, Sky.PartyDir * 200, 44, 0, Vector3.up);
            K(9, Quaternion.AngleAxis(14, Vector3.up) * v * 470 + Vector3.up * 30, side * 30, 40, 0, Vector3.up);
            hand = .03f;
            nextBoom = 0;
            while (true)
            {
                Sky.I.partyGlow = Mathf.Clamp01((clock + .6f) / 3);
                Ships(clock + 2);
                Fireworks(.18f);
                yield return null;
            }
        }
        IEnumerator Title()
        {
            Free(true);
            var v = Quaternion.AngleAxis(20, Vector3.up) * -Sky.PartyDir;
            Day(v * Planet.R, .12f);
            Sky.I.mirror = 1;
            Sky.I.partyGlow = 1;
            K(0, v * 600 + Vector3.up * 40, Vector3.zero, 38, 0, Vector3.up);
            K(14, Quaternion.AngleAxis(-16, Vector3.up) * v * 520 + Vector3.up * 20, Vector3.zero, 38, 0, Vector3.up);
            hand = .02f;
            nextBoom = 0;
            while (true)
            {
                Ships(clock + 14);
                Fireworks(.25f);
                yield return null;
            }
        }
    }
}
