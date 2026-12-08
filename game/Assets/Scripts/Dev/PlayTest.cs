using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.UIElements;

namespace GB
{
    /// `Glitterbug -playtest <folder> [minutes]`: a bot plays a fresh shift in a throwaway save, through the same inputs a
    /// controller gives (stick, look, buttons) and by pressing the same menu cards a player would. It follows M.O.P.'s jobs:
    /// sweeps, packs jars, fires them from cannons, shops at the Supply Locker, builds with the Hex Wrench, repairs stations,
    /// teleports, unties balloons and surveys wrecks. Every half minute it writes a line to `timeline.tsv`; everything that
    /// happens goes to `events.log`; errors, stuck moments and slow frames go to `problems.log`; and every few minutes it saves a
    /// screenshot. Your own save is never touched.
    [DefaultExecutionOrder(-50)]
    public class PlayTest : MonoBehaviour
    {
        string dir;
        float minutes = 60, startT;
        StreamWriter ev, prob, tl;
        readonly Dictionary<string, int> errCount = new Dictionary<string, int>();
        string task = "boot";
        bool done;
        static State S => Game.I.S;
        static Player P => Player.I;
        float T => Time.realtimeSinceStartup - startT;
        string Stamp => $"{(int)(T / 60):00}:{(int)(T % 60):00}";

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Boot()
        {
            int i = Array.IndexOf(Cli.Args, "-playtest");
            if (i < 0 || i + 1 >= Cli.Args.Length) return;
            var d = Path.GetFullPath(Cli.Args[i + 1]);
            Directory.CreateDirectory(d);
            Game.TestDir = Path.Combine(d, "save");
            Application.runInBackground = true;
            AudioListener.volume = 0;  // test runs are silent
            var g = new GameObject("PlayTest");
            DontDestroyOnLoad(g);
            var pt = g.AddComponent<PlayTest>();
            pt.dir = d;
            if (i + 2 < Cli.Args.Length && float.TryParse(Cli.Args[i + 2], System.Globalization.NumberStyles.Float,
                                                          System.Globalization.CultureInfo.InvariantCulture, out var m)) pt.minutes = m;
        }

        // ================= logging =================
        void Ev(string s)
        {
            ev?.WriteLine($"{Stamp}  {s}");
            ev?.Flush();
        }
        void Prob(string s)
        {
            prob?.WriteLine($"{Stamp}  {s}");
            prob?.Flush();
            Ev("PROBLEM " + s);
        }
        void OnLog(string msg, string stack, LogType type)
        {
            if (type == LogType.Log) return;
            if (type == LogType.Warning && !msg.Contains("fail")) return;
            string key = type + ": " + msg.Split('\n')[0];
            errCount.TryGetValue(key, out int n);
            errCount[key] = n + 1;
            if (n < 3) Prob($"{key}\n{stack}");
        }

        IEnumerator Start()
        {
            while (!Ui.I || !Game.I || !Player.I || !Tools.I || !World.I || !Talk.I) yield return null;
            ev = new StreamWriter(Path.Combine(dir, "events.log"));
            prob = new StreamWriter(Path.Combine(dir, "problems.log"));
            tl = new StreamWriter(Path.Combine(dir, "timeline.tsv"));
            tl.WriteLine("time\tmoney\tearned\tpct\tplots_me\tplots_bots\tkg\ttool\tload\track\tjob\ttask\tfps\tworst_ms\tbuildings\tbots\tballoons\twrecks\tstations\tnight");
            Application.logMessageReceived += OnLog;
            yield return Wait(2);
            startT = Time.realtimeSinceStartup;
            Ui.I.StartGame(false);
            yield return Wait(2);
            if (Ui.I.screen != null) Ui.I.Open(null);
            In.Bot = true;
            Game.Tip += (t, s, mood) => Ev($"M.O.P. ({mood}): {t}");
            Game.Toast += (i, t, d) => Ev($"toast: {t}: {d}");
            Game.Banner += (t, d) => Ev($"BANNER: {t}: {d}");
            Game.Unlocked += a => Ev($"medal: {a.name} (+{a.reward})");
            Tools.Switched += s => Ev($"tool -> {Content.Tools[s].id}");
            Glitter.Cleared += (p, who) => { if (who == 0) plotsMine++; };
            Ev($"started a fresh shift, playing for {minutes} minutes");
            StartCoroutine(Monitor());
            StartCoroutine(Brain());
        }
        int plotsMine;

        // ================= the monitor =================
        IEnumerator Monitor()
        {
            float nextRow = 0, nextShot = 20, nextHealth = 60;
            int frames = 0;
            float worst = 0, acc = 0;
            double lastEarned = 0;
            float lastEarnT = 0;
            while (!done)
            {
                float dt = Time.unscaledDeltaTime;
                frames++;
                acc += dt;
                if (dt > worst) worst = dt;
                if (dt > .25f && T > 10) Prob($"hitch: a {dt * 1000:0} ms frame while {task}");
                // sanity
                var p = P.transform.position;
                float ground = Planet.Radius(p.normalized);
                if (p.magnitude < ground - 1.5f && !P.Driving) Prob($"player is {ground - p.magnitude:0.0} m under the ground at {p}");
                if (double.IsNaN(S.money) || double.IsInfinity(S.money)) Prob("money is " + S.money);
                if (float.IsNaN(p.x)) Prob("player position is NaN");
                if (S.earned > lastEarned + .5)
                {
                    lastEarned = S.earned;
                    lastEarnT = T;
                }
                else if (T - lastEarnT > 300)
                {
                    Prob($"no money earned for 5 minutes (task {task})");
                    lastEarnT = T;
                }
                if (T >= nextRow)
                {
                    nextRow += 30;
                    var j = Talk.I.Current;
                    tl.WriteLine(string.Join("\t", Stamp, S.money.ToString("0"), S.earned.ToString("0"), (Glitter.I.Fraction * 100).ToString("0.00"),
                                             S.Get("plots_me"), S.Get("plots_bots"), S.Get("kg").ToString("0"), Tools.I.Def.id, Tools.I.Load.ToString("0.0"),
                                             S.rack.Count + "/" + S.Rack, j != null ? j.id : "-", task, (frames / Mathf.Max(acc, .001f)).ToString("0"),
                                             (worst * 1000).ToString("0"), Net.I.all.Count, Bots.I.bots.Count, S.Get("balloons"), S.Get("wrecks"),
                                             S.Get("stations"), Sky.I ? Sky.I.Night.ToString("0.0") : "-"));
                    tl.Flush();
                    frames = 0;
                    acc = 0;
                    worst = 0;
                }
                if (T >= nextHealth)
                {
                    // how long an autosave takes, and how busy the garbage collector is (hunting the long frames)
                    nextHealth += 300;
                    var sw = System.Diagnostics.Stopwatch.StartNew();
                    Game.I.Save();
                    Ev($"health: a save took {sw.ElapsedMilliseconds} ms; {GC.CollectionCount(GC.MaxGeneration)} full GCs so far; " +
                       $"heap {GC.GetTotalMemory(false) / 1048576} MB; {UnityEngine.Profiling.Profiler.GetTotalAllocatedMemoryLong() / 1048576} MB allocated");
                }
                if (T >= nextShot)
                {
                    nextShot += 180;
                    yield return Shot($"shot_{(int)(T / 60):00}m");
                }
                if (T > minutes * 60) break;
                yield return null;
            }
            done = true;
            Ev("time's up");
            In.Bot = false;
            Game.I.Save();
            yield return Shot("shot_end");
            var sb = new StringBuilder();
            sb.AppendLine($"played {T / 60:0.0} min, earned {S.earned:0}, money {S.money:0}, clean {Glitter.I.Fraction * 100:0.00}%");
            sb.AppendLine($"plots me {S.Get("plots_me")}, bots {S.Get("plots_bots")}, kg {S.Get("kg"):0}, shots {S.Get("shots")}, upgrades {S.Get("upgrades")}");
            sb.AppendLine($"buildings {Net.I.all.Count}, robots {Bots.I.bots.Count}, balloons {S.Get("balloons")}, wrecks {S.Get("wrecks")}, stations {S.Get("stations")}");
            sb.AppendLine($"medals {S.done.Count}/{Content.Achievements.Count}, job {Talk.I.Current?.id ?? "-"}");
            sb.AppendLine("owned: " + string.Join(", ", S.owned));
            var ups = new List<string>();
            for (int i = 0; i < Content.Upgrades.Count; i++)
                if (S.up[i] > 0) ups.Add(Content.Upgrades[i].id + " " + S.up[i]);
            sb.AppendLine("upgrades: " + string.Join(", ", ups));
            sb.AppendLine("stuck: " + stuckCount + ", abandoned targets: " + abandoned);
            sb.AppendLine("errors:");
            foreach (var kv in errCount) sb.AppendLine($"  {kv.Value}x {kv.Key}");
            File.WriteAllText(Path.Combine(dir, "summary.txt"), sb.ToString());
            ev.Flush();
            prob.Flush();
            tl.Flush();
            yield return Wait(1);
            Application.Quit();
        }
        IEnumerator Shot(string name)
        {
            yield return new WaitForEndOfFrame();
            var tex = ScreenCapture.CaptureScreenshotAsTexture();
            File.WriteAllBytes(Path.Combine(dir, name + ".png"), tex.EncodeToPNG());
            Destroy(tex);
        }

        // ================= inputs =================
        Vector2 move;
        bool fire, sprint;
        float wantPitch = 20;
        void Update()
        {
            if (!In.Bot) return;
            In.bMove = move;
            In.bFire = fire;
            In.bSprint = sprint;
            // look: turn toward the wanted pitch
            float dp = P.pitch - wantPitch;
            var l = In.bLook;
            l.y = Mathf.Clamp(dp, -200 * Time.deltaTime, 200 * Time.deltaTime);
            In.bLook = l;
        }
        void Turn(Vector3 target)
        {
            var up = P.Up;
            var d = Vector3.ProjectOnPlane(target - P.transform.position, up);
            if (d.sqrMagnitude < 1e-4f) return;
            float a = Vector3.SignedAngle(P.fwd, d, up);
            var l = In.bLook;
            l.x = Mathf.Clamp(a, -300 * Time.deltaTime, 300 * Time.deltaTime);
            In.bLook = l;
        }
        float Facing(Vector3 target)
        {
            var up = P.Up;
            var d = Vector3.ProjectOnPlane(target - P.transform.position, up);
            return Mathf.Abs(Vector3.SignedAngle(P.fwd, d, up));
        }
        IEnumerator Pulse(Action<bool> set, int frames = 1)
        {
            set(true);
            for (int i = 0; i < frames; i++) yield return null;
            set(false);
            yield return null;
        }
        void Stop()
        {
            move = Vector2.zero;
            fire = sprint = false;
        }
        static IEnumerator Wait(float s)
        {
            float t = Time.realtimeSinceStartup + s;
            while (Time.realtimeSinceStartup < t) yield return null;
        }
        static float Dist(Vector3 a, Vector3 b) => Planet.Arc(a, b);

        // ================= walking =================
        int stuckCount, abandoned;
        bool arrived;
        /// Walks (or drives) to a point. Sets `arrived`. Sweeps on the way when asked. Gets round obstacles by jumping and
        /// side-stepping; gives up after a while.
        IEnumerator Walk(Func<Vector3> target, float near, float timeout, bool sweep = false)
        {
            arrived = false;
            float t = 0, checkT = 0, unstuckT = 0;
            int stucks = 0;
            Vector3 last = P.transform.position;
            float side = 1;
            while (!done && t < timeout)
            {
                if (In.Blocked) { Stop(); yield return null; continue; }
                var tg = target();
                float d = Dist(P.transform.position, tg);
                if (d <= near)
                {
                    arrived = true;
                    break;
                }
                Turn(tg);
                float face = Facing(tg);
                wantPitch = sweep ? 22 : 8;
                if (unstuckT > 0)
                {
                    unstuckT -= Time.deltaTime;
                    move = new Vector2(side, .6f);
                }
                else move = new Vector2(0, face < 70 ? 1 : .15f);
                sprint = !sweep && d > 12 && face < 30;
                fire = sweep && !Tools.I.Full && !Tools.I.Def.build;
                checkT += Time.deltaTime;
                if (checkT > 2.5f)
                {
                    float moved = (P.transform.position - last).magnitude;
                    if (moved < .6f)
                    {
                        stucks++;
                        stuckCount++;
                        if (stucks <= 2 || stucks % 5 == 0) Ev($"stuck ({task}) at {P.transform.position}, {d:0} m from the target");
                        if (stucks == 6) Prob($"stuck for 15 s while {task} at {P.transform.position}, {d:0} m from {tg}");
                        side = UnityEngine.Random.value < .5f ? -1 : 1;
                        unstuckT = 1.2f;
                        StartCoroutine(Pulse(b => In.bJump = b, 8));
                        if (stucks > 10) break;
                    }
                    else if (stucks > 0 && moved > 2) stucks = 0;
                    last = P.transform.position;
                    checkT = 0;
                }
                t += Time.deltaTime;
                yield return null;
            }
            Stop();
        }

        // ================= the brain =================
        IEnumerator Brain()
        {
            while (!done)
            {
                // a stray menu (the pause screen, a garage left open) gets closed, as a player would
                if (Ui.I.screen != null && !inMenu)
                {
                    Ev("closing a stray menu: " + Ui.I.screen);
                    Ui.I.Open(null);
                    yield return Wait(.3f);
                }
                if (S.ended)
                {
                    task = "watching the ending";
                    Stop();
                    yield return Wait(1);
                    continue;
                }
                if (P.Driving) { yield return Drive(); continue; }
                if (Tools.I.Def.build) { Equip(BestBroom()); yield return Wait(.4f); }
                IEnumerator next = null;
                string key = null;
                if (ShouldDeliver() && Ready("deliver")) { next = Deliver(); key = "deliver"; }
                else if (Ready("shop") && WantShop(out _)) { next = Shop(); key = "shop"; }
                else if (Ready("move") && WantMove(out var dry)) { next = MoveHutch(dry); key = "move"; }
                else if (Ready("build") && WantBuild(out var b, out var bp)) { next = BuildOne(b, bp); key = "build"; }
                else if (Ready("repair") && WantRepair(out int st)) { next = Repair(st); key = "repair"; }
                else if (Ready("scooter") && WantScooter()) { next = GetScooter(); key = "scooter"; }
                else if (Ready("board") && Vehicles.I.car != null && Dist(Vehicles.I.car.pos, P.transform.position) < 80) { next = Board(); key = "board"; }
                else if (NearCollectible(out var c)) next = Gather(c);
                else next = Sweep(12);
                // a task that changes nothing (couldn't reach, couldn't press) rests for a while instead of looping
                string before = Fingerprint();
                yield return next;
                if (key != null && Fingerprint() == before)
                {
                    rest[key] = T + 90;
                    Ev($"{key} achieved nothing; resting it for 90 s");
                }
                yield return null;
            }
            Stop();
        }
        bool inMenu;
        readonly Dictionary<string, float> rest = new Dictionary<string, float>();
        bool Ready(string k) => !rest.TryGetValue(k, out var t) || t < T;
        string Fingerprint() => $"{S.money:0}|{Tools.I.Held:0.0}|{Net.I.all.Count}|{S.Get("stations")}|{S.owned.Count}|{S.Get("upgrades")}|{P.Driving}";

        // ---------------- tools ----------------
        void Equip(int t)
        {
            if (t >= 0 && t != Tools.I.slot) In.bSlot = t;
        }
        int BestBroom()
        {
            for (int t = Content.Tools.Count - 1; t >= 0; t--)
                if (!Content.Tools[t].build && S.Has(Content.Tools[t].id) && S.load[t] < S.ToolCap(t) - .05f) return t;
            for (int t = Content.Tools.Count - 1; t >= 0; t--)
                if (!Content.Tools[t].build && S.Has(Content.Tools[t].id)) return t;
            return 0;
        }
        bool AllFull()
        {
            for (int t = 0; t < Content.Tools.Count; t++)
                if (!Content.Tools[t].build && S.Has(Content.Tools[t].id) && S.load[t] < S.ToolCap(t) - .05f) return false;
            return true;
        }

        // ---------------- sweeping ----------------
        int plot = -1;
        float plotT, plotRem = 2;
        readonly Dictionary<int, float> skip = new Dictionary<int, float>();
        int NearestDirty(Vector3 from, float maxArc = 1e9f)
        {
            var g = Glitter.I;
            var up = from.normalized;
            int best = -1;
            float bd = -2;
            var pl = Planet.I;
            for (int i = 0; i < pl.Count; i++)
            {
                if (g.clean[i]) continue;
                float dot = Vector3.Dot(pl.dir[i], up);
                if (dot <= bd) continue;
                if (skip.TryGetValue(i, out var until) && until > T) continue;
                if (World.I.reserved.Contains(i)) continue;
                bd = dot;
                best = i;
            }
            if (best >= 0 && Mathf.Acos(Mathf.Clamp(bd, -1, 1)) * Planet.R > maxArc) return -1;
            return best;
        }
        /// The nearest bit of glitter left on a plot, in world space.
        bool Spot(int i, out Vector3 at)
        {
            at = default;
            var g = Glitter.I;
            var pl = Planet.I;
            var me = P.transform.position;
            var lp = pl.Local(i, me.normalized);
            float s = pl.scale[i];
            const int T = 32;
            float bd = float.MaxValue;
            bool any = false;
            for (int y = 0; y < T; y++)
                for (int x = 0; x < T; x++)
                {
                    // faint leftovers count too: a plot only blooms once 99% of it is gone
                    if (g.mask[i * T * T + y * T + x] < 8) continue;
                    var loc = new Vector2((x / (float)(T - 1) - .5f) * 2 * s, (y / (float)(T - 1) - .5f) * 2 * s);
                    if (!pl.Inside(i, loc)) continue;
                    float d = (loc - lp).sqrMagnitude;
                    if (d < bd)
                    {
                        bd = d;
                        at = Planet.Ground(pl.FromLocal(i, loc));
                        any = true;
                    }
                }
            return any;
        }
        IEnumerator Sweep(float seconds)
        {
            task = "sweeping";
            float t = 0;
            while (!done && t < seconds)
            {
                if (In.Blocked) { Stop(); yield return null; continue; }
                if (Tools.I.Full)
                {
                    fire = false;
                    if (!Tools.I.RackFull) { yield return Pulse(b => In.bAlt = b); Ev($"packed a jar ({S.rack.Count}/{S.Rack})"); }
                    else if (!AllFull()) { Equip(BestBroom()); yield return Wait(.5f); }
                    else break;
                    continue;
                }
                // a plot that stops getting cleaner (glitter tucked against a rock, say) is left for later
                if (plot >= 0 && !Glitter.I.clean[plot])
                {
                    float rem = Glitter.I.Remaining(plot);
                    if (rem < plotRem - .002f) { plotRem = rem; plotT = T; }
                    else if (T - plotT > 15)
                    {
                        string what = "nothing solid near";
                        if (Spot(plot, out var left))
                            foreach (var so in World.I.solids)
                                if (Dist(so.pos, left) < so.r + .6f)
                                {
                                    what = $"glitter {Dist(so.pos, left):0.0} m from the middle of a {so.r:0.0} m {so.owner?.GetType().Name ?? "rock"}";
                                    break;
                                }
                        Ev($"gave up on plot {plot} ({rem * 100:0}% left, no progress for 15 s, {Dist(P.transform.position, Planet.I.dir[plot] * Planet.R):0} m away; {what})");
                        skip[plot] = T + 300;
                        abandoned++;
                        plot = -1;
                    }
                }
                if (plot < 0 || Glitter.I.clean[plot])
                {
                    plot = NearestDirty(P.transform.position);
                    plotT = T;
                    plotRem = 2;
                    if (plot < 0) { Ev("no dirty plots left?"); yield return Wait(1); break; }
                    float far = Dist(P.transform.position, Planet.I.dir[plot] * Planet.R);
                    if (far > 150) { yield return Travel(Planet.Ground(Planet.I.dir[plot])); continue; }
                }
                if (!Spot(plot, out var at)) { Glitter.I.Remaining(plot); skip[plot] = T + 60; plot = -1; continue; }
                float d = Dist(P.transform.position, at);
                var def = Tools.I.Def;
                float reach = def.reach + def.halfD;
                Turn(at);
                wantPitch = 25;
                float face = Facing(at);
                // put the brush's footprint (which sits `reach` ahead) on the spot: closer backs off, further walks on
                float err = d - reach;
                move = new Vector2(0, face < 40 ? Mathf.Clamp(err * 1.5f, -.8f, 1) : face < 90 && err > 1 ? .2f : 0);
                sprint = d > 10 && face < 25;
                fire = d < reach + 3;
                t += Time.deltaTime;
                yield return null;
            }
            Stop();
        }

        // ---------------- delivering ----------------
        bool ShouldDeliver()
        {
            float held = Tools.I.Held;
            if (held < .5f) return false;
            if (Tools.I.Full && Tools.I.RackFull && AllFull()) return true;
            var st = World.I.NearestStation(P.transform.position);
            if (st == null || Dist(st.cannon.position, P.transform.position) > 25) return false;
            // passing a cannon: worth emptying when you're carrying a good load
            float cap = S.Rack * Tools.I.Cap;
            return held > cap * .5f;
        }
        IEnumerator Deliver()
        {
            var st = World.I.NearestStation(P.transform.position);
            task = "delivering to " + Planet.StationNames[st.index];
            float kg = Tools.I.Held;
            yield return Travel(st.Mouth);
            yield return Walk(() => st.Mouth, 2.2f, 90);
            if (!arrived) { Prob($"couldn't reach the {Planet.StationNames[st.index]} cannon"); yield break; }
            for (int k = 0; k < 20 && !Prompt("[USE] Fire"); k++)
            {
                Turn(st.Mouth);
                yield return null;
            }
            if (!Prompt("[USE] Fire")) { Prob($"no fire prompt at the cannon (prompt: {World.I.prompt ?? "none"})"); yield break; }
            double before = S.money;
            yield return Pulse(b => In.bInteract = b);
            yield return Wait(.6f);
            Ev($"fired {kg:0.0} kg from {Planet.StationNames[st.index]} for {S.money - before:0}");
            if (Tools.I.Held > .5f) Prob($"still holding {Tools.I.Held:0.0} kg after firing");
        }
        bool Prompt(string start) => World.I.prompt != null && World.I.prompt.StartsWith(start);

        /// Goes somewhere far: teleports to the open station nearest it first, when that saves a long walk.
        IEnumerator Travel(Vector3 to)
        {
            float direct = Dist(P.transform.position, to);
            if (direct < 120) yield break;
            World.Station best = null;
            float bd = direct - 60;
            foreach (var s in World.I.stations)
                if (s.Open && Dist(s.cannon.position, to) < bd)
                {
                    bd = Dist(s.cannon.position, to);
                    best = s;
                }
            var here = World.I.NearestStation(P.transform.position);
            if (best == null || best == here || Dist(here.tele.position, P.transform.position) > 80) yield break;
            string was = task;
            task = $"teleporting {Planet.StationNames[here.index]} -> {Planet.StationNames[best.index]}";
            yield return Walk(() => here.tele.position, 1.2f, 60);
            for (int k = 0; k < 30 && !Prompt("[USE] Teleport"); k++) yield return null;
            if (!Prompt("[USE] Teleport")) { Prob("no teleport prompt on the pad (" + (World.I.prompt ?? "none") + ")"); yield break; }
            yield return Pulse(b => In.bInteract = b);
            yield return Wait(.5f);
            if (Ui.I.screen != "teleport") { Prob("the teleporter menu didn't open"); yield break; }
            inMenu = true;
            bool went = false;
            Ui.I.doc.rootVisualElement.Query(className: "trow").ForEach(e =>
            {
                if (went) return;
                var lbl = e.Q<Label>(className: "tn");
                if (lbl != null && lbl.text.StartsWith(Planet.StationNames[best.index]) && e.userData is Nav n && n.act != null)
                {
                    n.act();
                    went = true;
                }
            });
            inMenu = false;
            if (!went) { Prob("couldn't find " + Planet.StationNames[best.index] + " in the teleporter menu"); Ui.I.Open(null); }
            else Ev("teleported to " + Planet.StationNames[best.index]);
            yield return Wait(1);
            task = was;
        }

        // ---------------- shopping ----------------
        static int Up(string id) => Content.Upgrades.FindIndex(u => u.id == id);
        double UpCost(string id)
        {
            int i = Up(id);
            var u = Content.Upgrades[i];
            return S.up[i] >= u.max || !S.Met(u.needs) ? -1 : u.Cost(S.up[i]);
        }
        /// What the current job is saving up for (so small things don't eat it).
        double Saving()
        {
            var j = Talk.I.Current;
            if (j == null) return 0;
            switch (j.id)
            {
                case "scrubber": return S.Has("scrubber") ? 0 : Content.Tool("scrubber").cost;
                case "rack": return S.Lvl("rack") > 0 ? 0 : UpCost("rack");
                case "wrench": return S.Has("wrench") ? 0 : Content.Tool("wrench").cost;
                case "hutch": return Content.Building("hutch").cost;
                case "pad": return Content.Building("pad").cost;
                case "station": return Content.StationCost[1];
                case "garage": return Net.I.Count("garage") > 0 ? Content.Vehicle("scooter").cost : Content.Building("garage").cost;
                case "sifter": return Content.Building(Net.I.Count("sunflower") > 0 ? "sifter" : "sunflower").cost;
                case "hive": return Content.Building(Net.I.Count("catcher") > 0 ? "hive" : "catcher").cost;
                case "fuser": return Content.Building("fuser").cost;
            }
            return 0;
        }
        readonly string[] upOrder = { "rack", "bins", "width", "autopack", "boots", "market", "bounty", "spring", "magnet", "arm", "radar",
                                      "jet", "fuel", "bunturbo", "bugwings", "bugbrood", "refine", "petals" };
        /// The best thing to buy right now, if any: (card name, tab, cost).
        bool WantBuy(out string card, out string tab, out double cost)
        {
            card = tab = null;
            cost = 0;
            double save = Saving(), m = S.money;
            var j = Talk.I.Current;
            // the job's own tool first (the Hex Wrench comes after every broom in the list)
            if (j != null && Content.Tool(j.id) is ToolDef jt && !S.Has(jt.id) && m >= jt.cost)
            {
                card = "t-" + jt.id;
                tab = "tools";
                cost = jt.cost;
                return true;
            }
            // the next tool is always worth it
            for (int t = 0; t < Content.Tools.Count; t++)
            {
                var d = Content.Tools[t];
                if (S.Has(d.id) || d.cost <= 0) continue;
                bool job = j != null && j.id == d.id;
                if (d.build && !job && S.earned < 3000) continue;
                if (m >= d.cost && (job || m - d.cost >= save * .5f || d.cost >= save))
                {
                    card = "t-" + d.id;
                    tab = "tools";
                    cost = d.cost;
                    return true;
                }
                if (!d.build) break; // save up for the next broom before anything else
            }
            foreach (var id in upOrder)
            {
                int i = Up(id);
                var u = Content.Upgrades[i];
                double c = UpCost(id);
                if (c < 0) continue;
                bool job = j != null && j.id == id;
                if (u.cat == "robots" && Bots.I.bots.Count == 0) continue;
                if (m >= c && (job || m - c >= save))
                {
                    card = "u-" + id;
                    tab = u.cat;
                    cost = c;
                    return true;
                }
            }
            return false;
        }
        bool WantShop(out string why)
        {
            why = null;
            if (!WantBuy(out var card, out _, out _)) return false;
            why = card;
            var bs = World.I.stations[0];
            float d = Dist(bs.locker.position, P.transform.position);
            // worth the trip when close, or when it's something big
            return d < 60 || S.money > 400 && d < 400;
        }
        IEnumerator Shop()
        {
            task = "shopping";
            var locker = World.I.stations[0].locker;
            yield return Travel(locker.position);
            yield return Walk(() => locker.position, 2.4f, 90);
            for (int k = 0; k < 30 && !Prompt("[USE] Supply Locker"); k++)
            {
                Turn(locker.position);
                yield return null;
            }
            if (!Prompt("[USE] Supply Locker")) { Prob("no locker prompt (" + (World.I.prompt ?? "none") + ")"); yield break; }
            yield return Pulse(b => In.bInteract = b);
            yield return Wait(.6f);
            if (Ui.I.screen != "locker") { Prob("the locker didn't open"); yield break; }
            inMenu = true;
            for (int n = 0; n < 12 && WantBuy(out var card, out var tab, out var cost); n++)
            {
                var root = Ui.I.doc.rootVisualElement;
                if (root.Q(card) == null)
                {
                    var tb = root.Q("tab-" + tab);
                    if (tb?.userData is Nav tn) tn.act?.Invoke();
                    yield return Wait(.5f);
                    root = Ui.I.doc.rootVisualElement;
                }
                var e = root.Q(card);
                if (e?.userData is Nav nav && nav.act != null)
                {
                    double before = S.money;
                    nav.act();
                    yield return Wait(.6f);
                    if (S.money < before) Ev($"bought {card} for {before - S.money:0} (left {S.money:0})");
                    else { Prob($"pressing {card} (cost {cost:0}, money {S.money:0}) bought nothing"); break; }
                }
                else { Prob($"no {card} card on the {tab} tab"); break; }
            }
            inMenu = false;
            Ui.I.Close();
            yield return Wait(.5f);
            if (Ui.I.screen != null) { Prob("the locker didn't close: " + Ui.I.screen); Ui.I.Open(null); }
            Equip(BestBroom());
        }

        // ---------------- building ----------------
        bool WantBuild(out string id, out int at)
        {
            id = null;
            at = -1;
            if (!S.Has("wrench")) return false;
            double m = S.money;
            // a hutch out on its own gets a Launch Pad beside it, so its Bunbot's glitter sells itself
            foreach (var b in Net.I.all)
                if (b.def.id == "hutch" && b.net >= 0 && !Net.I.nets[b.net].HasPad)
                {
                    if (m < Content.Building("pad").cost) return false;
                    at = Beside(b.p.plot);
                    if (at < 0) continue;
                    id = "pad";
                    return true;
                }
            int hutches = Net.I.Count("hutch");
            string pick = null;
            if (hutches == 0) pick = "hutch";
            else if (Net.I.Count("garage") == 0 && m > 2600) pick = "garage";
            else if (Net.I.Count("sunflower") == 0 && m > 900) pick = "sunflower";
            else if (Net.I.Count("sifter") == 0 && S.Met("b:sunflower") && m > 3500) pick = "sifter";
            else if (Net.I.Count("catcher") == 0 && m > 3000) pick = "catcher";
            else if (hutches < 2 + (int)(S.earned / 4000) && m > 750) pick = "hutch";
            else if (Net.I.Count("sunflower") < Net.I.Count("sifter") * 2 && m > 1500) pick = "sunflower";
            else if (Net.I.Count("hive") == 0 && S.Met("b:catcher") && m > 26000) pick = "hive";
            else if (Net.I.Count("fuser") == 0 && S.Met("b:sifter") && m > 17000) pick = "fuser";
            if (pick == null) return false;
            var def = Content.Building(pick);
            if (m < def.cost + 50 || !S.Met(def.needs)) return false;
            at = pick == "hutch" ? HutchSite() : Site(pick == "garage");
            if (at < 0) return false;
            id = pick;
            return true;
        }
        /// A clean, free plot next to this one.
        int Beside(int plot)
        {
            foreach (var n in Planet.I.nb[plot])
                if (Glitter.I.clean[n] && Net.I.Free(n) && !(skip.TryGetValue(n, out var u) && u > T)) return n;
            return -1;
        }
        /// Where a player reading the wrench's "dirty plots in reach" would put a hutch: a clean plot near you with plenty of
        /// glitter round it and room beside it for a pad.
        int HutchSite()
        {
            var pl = Planet.I;
            var me = P.transform.position;
            int best = -1;
            float bs = float.MinValue;
            for (int i = 0; i < pl.Count; i++)
            {
                if (!Glitter.I.clean[i] || !Net.I.Free(i) || skip.TryGetValue(i, out var u) && u > T) continue;
                float d = Dist(pl.dir[i] * Planet.R, me);
                if (d > 150) continue;
                int n = Bots.DirtyInReach(i);
                if (n < 6 || Beside(i) < 0) continue;
                float score = n - d / 8;
                if (score > bs)
                {
                    bs = score;
                    best = i;
                }
            }
            return best;
        }
        /// A hutch whose Bunbot has nothing left to clean: pack it up (full refund) and build again by the glitter.
        bool WantMove(out Net.Bld hutch)
        {
            hutch = null;
            if (!S.Has("wrench")) return false;
            foreach (var b in Net.I.all)
                if (b.def.id == "hutch" && Bots.DirtyInReach(b.p.plot) == 0 && HutchSite() >= 0)
                {
                    hutch = b;
                    return true;
                }
            return false;
        }
        IEnumerator MoveHutch(Net.Bld h)
        {
            task = "packing up a dry hutch";
            var at = h.pos;
            yield return Travel(at);
            yield return Walk(() => at, 3, 90);
            Equip(Content.Tools.FindIndex(t => t.build));
            yield return Wait(.6f);
            for (int k = 0; k < 40 && !Prompt("[USE] Pack up the Bunbot Hutch"); k++) { Turn(at); yield return null; }
            if (!Prompt("[USE] Pack up the Bunbot Hutch")) { Prob("no pack-up prompt at a hutch (" + (World.I.prompt ?? "none") + ")"); Equip(BestBroom()); yield break; }
            double before = S.money;
            yield return Pulse(b => In.bInteract = b);
            yield return Wait(.6f);
            if (S.money > before) Ev($"packed up a dry hutch for {S.money - before:0}");
            else Prob("pressing pack up on a hutch did nothing");
            Equip(BestBroom());
        }
        /// A clean, free plot next to the base network (or near base for the first one, or anywhere near for a garage).
        int Site(bool alone)
        {
            var pl = Planet.I;
            var me = P.transform.position;
            var basePos = World.I.stations[0].cannon.position;
            int best = -1;
            float bd = float.MaxValue;
            bool hasNet = Net.I.all.Count > 0;
            for (int i = 0; i < pl.Count; i++)
            {
                if (!Glitter.I.clean[i] || !Net.I.Free(i)) continue;
                var c = pl.dir[i] * Planet.R;
                float fromBase = Dist(c, basePos);
                if (fromBase > 120) continue;
                bool touches = false;
                foreach (var n in pl.nb[i])
                    if (Net.I.At(n) != null && Net.I.At(n).def.id != "garage") touches = true;
                if (!alone && hasNet && !touches) continue;
                if (alone && touches) continue;
                // the first building wants a free neighbour for the pad
                if (!hasNet)
                {
                    bool room = false;
                    foreach (var n in pl.nb[i])
                        if (Glitter.I.clean[n] && Net.I.Free(n)) room = true;
                    if (!room) continue;
                }
                float score = Dist(c, me) + fromBase * .5f;
                if (score < bd)
                {
                    bd = score;
                    best = i;
                }
            }
            return best;
        }
        IEnumerator BuildOne(string id, int at)
        {
            task = "building a " + id;
            var pl = Planet.I;
            var spot = Planet.Ground(pl.dir[at]);
            yield return Travel(spot);
            yield return Walk(() => spot, 6, 90);
            if (!arrived) { Prob("couldn't walk to the plot for a " + id); yield break; }
            int w = Content.Tools.FindIndex(t => t.build);
            Equip(w);
            yield return Wait(.6f);
            if (!Tools.I.Def.build) { Prob("couldn't equip the Hex Wrench"); yield break; }
            yield return Pulse(b => In.bAlt = b);
            yield return Wait(.5f);
            if (Ui.I.screen != "build") { Prob("the build menu didn't open"); yield break; }
            inMenu = true;
            var e = Ui.I.doc.rootVisualElement.Q("b-" + id);
            if (e?.userData is Nav n && n.act != null) n.act();
            else Prob("no b-" + id + " card in the build menu");
            inMenu = false;
            yield return Wait(.4f);
            if (Ui.I.screen != null) Ui.I.Open(null);
            if (Build.I.Def.id != id) { Prob($"chose {id} but the wrench has {Build.I.Def.id}"); yield break; }
            // aim at the plot: stand back a little and look down at it
            float t = 0;
            while (t < 6 && Build.I.aimPlot != at)
            {
                var me = P.transform.position;
                float d = Dist(me, spot);
                Turn(spot);
                if (d < 2.5f) move = new Vector2(0, -.8f);
                else if (d > 9) move = new Vector2(0, .8f);
                else move = Vector2.zero;
                wantPitch = Mathf.Atan2(1.62f, Mathf.Max(d, .5f)) * Mathf.Rad2Deg;
                t += Time.deltaTime;
                yield return null;
            }
            Stop();
            if (Build.I.aimPlot != at) { Prob($"couldn't aim the wrench at plot {at} (aiming at {Build.I.aimPlot}, why {Build.I.why})"); skip[at] = T + 600; yield break; }
            yield return Wait(.3f);
            int before = Net.I.all.Count;
            string why = Build.I.why;
            yield return Pulse(b => fire = b);
            yield return Wait(.5f);
            if (Net.I.all.Count > before) Ev($"built a {id} on plot {at} (money {S.money:0})");
            else Prob($"firing the wrench at plot {at} built nothing (why: {why ?? "ok"})");
            Equip(BestBroom());
            yield return Wait(.5f);
        }

        // ---------------- stations ----------------
        bool WantRepair(out int st)
        {
            st = -1;
            for (int i = 1; i < 4; i++)
                if (!S.stations[i])
                {
                    double c = Content.StationCost[i];
                    var j = Talk.I.Current;
                    bool job = j != null && j.id == "station";
                    if (S.money >= c && (job || S.money >= c * 1.3f || NearestDirty(P.transform.position, 70) < 0))
                    {
                        st = i;
                        return true;
                    }
                    return false; // repair them in order
                }
            return false;
        }
        IEnumerator Repair(int i)
        {
            var st = World.I.stations[i];
            task = "repairing " + Planet.StationNames[i];
            yield return Walk(() => st.Mouth, 2.5f, 240, true);
            if (!arrived) { Prob("couldn't reach the " + Planet.StationNames[i] + " cannon to repair it"); yield break; }
            for (int k = 0; k < 30 && !Prompt("[USE] Repair"); k++) { Turn(st.Mouth); yield return null; }
            if (!Prompt("[USE] Repair")) { Prob("no repair prompt (" + (World.I.prompt ?? "none") + ")"); yield break; }
            yield return Pulse(b => In.bInteract = b);
            yield return Wait(1);
            if (S.stations[i]) Ev("repaired " + Planet.StationNames[i]);
            else Prob("pressing repair didn't open " + Planet.StationNames[i]);
        }

        // ---------------- the scooter ----------------
        bool WantScooter() => Net.I.Count("garage") > 0 && !S.Has("v:scooter") && S.money >= Content.Vehicle("scooter").cost + 200;
        IEnumerator GetScooter()
        {
            task = "buying the scooter";
            Net.Bld g = null;
            foreach (var b in Net.I.all)
                if (b.def.id == "garage") g = b;
            yield return Travel(g.pos);
            yield return Walk(() => g.pos, 3.5f, 120);
            for (int k = 0; k < 40 && !Prompt("[USE] Garage"); k++) { Turn(g.pos); yield return null; }
            if (!Prompt("[USE] Garage")) { Prob("no garage prompt (" + (World.I.prompt ?? "none") + ")"); yield break; }
            yield return Pulse(b => In.bInteract = b);
            yield return Wait(.6f);
            if (Ui.I.screen != "garage") { Prob("the garage menu didn't open"); yield break; }
            inMenu = true;
            var e = Ui.I.doc.rootVisualElement.Q("v-scooter");
            if (e?.userData is Nav n && n.act != null) n.act();
            inMenu = false;
            yield return Wait(.6f);
            if (Ui.I.screen != null) Ui.I.Open(null);
            if (S.Has("v:scooter")) Ev("bought the Puff Scooter");
            else Prob("pressing the scooter card didn't buy it");
        }
        IEnumerator Board()
        {
            task = "getting in the scooter";
            var car = Vehicles.I.car;
            yield return Walk(() => car.pos, 2.5f, 60);
            for (int k = 0; k < 30 && !Prompt("[USE] Drive"); k++) { Turn(car.pos); yield return null; }
            if (!Prompt("[USE] Drive")) { Prob("no drive prompt (" + (World.I.prompt ?? "none") + ")"); yield return Wait(5); yield break; }
            yield return Pulse(b => In.bInteract = b);
            yield return Wait(.5f);
            if (P.Driving) Ev("got in the " + car.def.name);
            else Prob("pressing drive didn't get in");
        }
        /// Drives round sweeping until the hopper is full, then empties it at the nearest cannon.
        IEnumerator Drive()
        {
            var car = Vehicles.I.driving;
            float cap = car.def.cap * S.CapMult;
            task = "driving";
            float t = 0, checkT = 0;
            Vector3 last = car.pos;
            int stucks = 0;
            while (!done && P.Driving)
            {
                if (In.Blocked) { Stop(); yield return null; continue; }
                Vector3 goal;
                bool full = car.load >= cap - .1f;
                var st = World.I.NearestStation(car.pos);
                if (full || car.load > cap * .4f && Dist(st.cannon.position, car.pos) < 20)
                {
                    goal = st.Mouth;
                    if (Dist(car.pos, goal) < 5)
                    {
                        move = Vector2.zero;
                        fire = false;
                        yield return Wait(.6f);
                        if (Prompt("[USE] Fire"))
                        {
                            double before = S.money;
                            yield return Pulse(b => In.bInteract = b);
                            yield return Wait(.6f);
                            Ev($"emptied the scooter ({car.load:0} kg left) for {S.money - before:0}");
                        }
                        else Prob("no fire prompt beside the cannon in the scooter (" + (World.I.prompt ?? "none") + ")");
                        // hop out to shop / build now and then
                        if (WantShop(out _) || WantBuild(out _, out _) || WantRepair(out _))
                        {
                            yield return Pulse(b => In.bInteract = b);
                            yield return Wait(.6f);
                            Ev("got out of the scooter");
                            break;
                        }
                        continue;
                    }
                }
                else
                {
                    if (plot < 0 || Glitter.I.clean[plot]) plot = NearestDirty(car.pos);
                    if (plot < 0) break;
                    goal = Planet.Ground(Planet.I.dir[plot]);
                }
                var up = car.pos.normalized;
                var to = Vector3.ProjectOnPlane(goal - car.pos, up);
                float a = Vector3.SignedAngle(car.fwd, to, up);
                float d = Dist(car.pos, goal);
                move = new Vector2(Mathf.Clamp(a / 30, -1, 1), Mathf.Abs(a) > 100 && d < 8 ? -.6f : Mathf.Abs(a) > 60 ? .3f : 1);
                fire = !full;
                checkT += Time.deltaTime;
                if (checkT > 3)
                {
                    if ((car.pos - last).magnitude < .8f)
                    {
                        stucks++;
                        stuckCount++;
                        Ev($"scooter stuck at {car.pos}");
                        if (stucks == 4) Prob("scooter stuck for 12 s at " + car.pos);
                        move = new Vector2(1, -1);
                        yield return Wait(1);
                        if (stucks > 8) { plot = -1; skip[NearestDirty(car.pos)] = T + 300; stucks = 0; }
                    }
                    else stucks = 0;
                    last = car.pos;
                    checkT = 0;
                }
                t += Time.deltaTime;
                if (t > 600) break; // stretch the legs now and then
                yield return null;
            }
            Stop();
            if (P.Driving && t > 600)
            {
                yield return Pulse(b => In.bInteract = b);
                yield return Wait(.5f);
            }
        }

        // ---------------- balloons and wrecks ----------------
        bool NearCollectible(out Collect.Item item)
        {
            item = null;
            var me = P.transform.position;
            float bd = float.MaxValue;
            foreach (var b in GB.Collect.I.balloons)
                if (!S.balloons[b.index] && b.fly < 0 && Dist(b.pos, me) < 35 && Dist(b.pos, me) < bd && !(skip.TryGetValue(-1 - b.index, out var u) && u > T))
                {
                    bd = Dist(b.pos, me);
                    item = b;
                }
            foreach (var w in GB.Collect.I.wrecks)
                if (!S.wrecks[w.index] && Dist(w.pos, me) < 45 && Dist(w.pos, me) < bd && !(skip.TryGetValue(-1000 - w.index, out var u) && u > T))
                {
                    bd = Dist(w.pos, me);
                    item = w;
                }
            return item != null;
        }
        IEnumerator Gather(Collect.Item it)
        {
            task = it.wreck ? "surveying a wreck" : "untying a balloon";
            var at = it.wreck && it.beacon ? it.beacon.position : it.pos;
            yield return Walk(() => at, it.wreck ? 2.2f : 1.2f, 60, true);
            string want = it.wreck ? "Hold [USE] to survey" : "Hold [USE] to untie";
            for (int k = 0; k < 30 && !Prompt(want); k++) { Turn(at); move = new Vector2(0, .3f); yield return null; }
            Stop();
            if (!Prompt(want))
            {
                Prob($"no prompt at a {(it.wreck ? "wreck" : "balloon")} {Dist(at, P.transform.position):0.0} m away (prompt: {World.I.prompt ?? "none"})");
                skip[it.wreck ? -1000 - it.index : -1 - it.index] = T + 600;
                yield break;
            }
            double before = S.money;
            In.bInteractHeld = true;
            yield return Wait(it.wreck ? 3 : 1.3f);
            In.bInteractHeld = false;
            yield return Wait(.5f);
            bool got = it.wreck ? S.wrecks[it.index] : S.balloons[it.index];
            if (got) Ev($"{(it.wreck ? "surveyed wreck" : "untied balloon")} {it.index} for {S.money - before:0}");
            else
            {
                Prob($"holding use at a {(it.wreck ? "wreck" : "balloon")} did nothing");
                skip[it.wreck ? -1000 - it.index : -1 - it.index] = T + 600;
            }
        }
    }
}
