using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace GB
{
    /// Every screen: title, pause, settings, the Supply Locker, the build menu, the Garage, teleporters, the Journal, the map
    /// and the credits. Mouse, touch and controller all work: the controller moves a highlight between ".nav" elements.
    public partial class Ui
    {
        public string screen;
        string lockerTab = "tools", journalTab = "jobs";
        VisualElement sel;
        static readonly HashSet<string> Pausing = new HashSet<string> { "pause", "settings", "journal", "locker", "build", "garage", "teleport", "map" };

        public void Open(string s)
        {
            if (s == "map" && Map.I)
            {
                Map.I.Cinematic = false;
                Map.I.Open();
            }
            if (screen == "map" && s != "map") Map.I.Close();
            screen = s;
            In.Menu = s != null && s != "credits" || s == "credits";
            Time.timeScale = s != null && Pausing.Contains(s) && s != "map" ? 0 : 1;
            layer.Clear();
            sel = null;
            if (s == null)
            {
                In.Menu = false;
                In.Hush();
                return;
            }
            if (!quiet) Sfx.Play("open", .5f);
            switch (s)
            {
                case "title": Title(); break;
                case "pause": Pause(); break;
                case "settings": SettingsScreen(); break;
                case "locker": Locker(); break;
                case "build": BuildMenu(); break;
                case "garage": Garage(); break;
                case "teleport": Teleport(); break;
                case "journal": Journal(); break;
                case "map": MapScreen(); break;
                case "credits": Credits(); break;
            }
            Focus();
        }
        bool quiet;
        /// Redraws the open screen in place, after a purchase or a tab change: the panel doesn't pop in again or fade, there's no
        /// sound, and the list stays where it was scrolled, so only the things that changed look different.
        void Redraw(string keep = null, bool keepScroll = true)
        {
            var off = layer.Q<ScrollView>()?.scrollOffset ?? Vector2.zero;
            quiet = true;
            try { Open(screen); }
            finally { quiet = false; }
            if (keepScroll && layer.Q<ScrollView>() is ScrollView sv)
            {
                sv.scrollOffset = off;
                // once the new list has been laid out, put it back again (the first set can be clamped to an empty list)
                sv.schedule.Execute(() => sv.scrollOffset = off).StartingIn(0);
            }
            if (keep != null && layer.Q(keep) is VisualElement e)
            {
                if (keepScroll) { sel?.RemoveFromClassList("sel"); sel = e; sel.AddToClassList("sel"); (sel.userData as Nav)?.hover?.Invoke(); }
                else Select(e);
            }
        }
        public void Close()
        {
            string was = screen;
            Sfx.Play("close", .5f);
            Open(was == "settings" && !Game.I.playing ? "title" : was == "settings" ? "pause" : null);
        }
        VisualElement Panel(string title, string icon, string cls = "")
        {
            var dim = layer.E(quiet ? "fill dim" : "fill dim fadein");
            var p = layer.E((quiet ? "panel " : "panel pop ") + cls);
            // ease in on the next frame so the transition runs
            if (!quiet) p.schedule.Execute(() => { p.RemoveFromClassList("pop"); dim.RemoveFromClassList("fadein"); }).StartingIn(16);
            Sparkles(dim, 16);
            var h = p.E("phead");
            if (icon != null) h.Ic(icon, "pic");
            h.L(title, "ptitle h");
            h.E("grow");
            if (screen != "title" && screen != "credits")
            {
                var x = h.B("", Close, "xbtn", "x");
                x.name = "close";
            }
            if (Quips.TryGetValue(title, out var q))
            {
                var m = p.E("mopbar");
                m.Pic("Portraits/" + q.face, "mopface");
                var bub = m.E("mopbub");
                bub.L("M.O.P.", "mopname h");
                bub.L(q.line, "mopline");
                m.schedule.Execute(() => m.BringToFront()).StartingIn(0);
            }
            return p;
        }

        static readonly System.Collections.Generic.Dictionary<string, (string face, string line)> Quips = new()
        {
            ["PAUSED"] = ("mop_neutral", "Taking a break? The glitter will wait. It always waits."),
            ["SETTINGS"] = ("mop_stern", "Adjust whatever you like. I'll pretend not to notice."),
            ["SUPPLY LOCKER"] = ("mop_excited", "Spend it all. TidyCorp believes in retail therapy."),
            ["HEX WRENCH"] = ("mop_happy", "Every machine is a little friend. Mostly."),
            ["GARAGE"] = ("mop_shocked", "Please drive responsibly. Or at least sweepingly."),
            ["TELEPORTER"] = ("mop_neutral", "Mind the gap between atoms."),
            ["JOURNAL"] = ("mop_happy", "Your permanent record. Don't worry, it's mostly glitter."),
        };

        // twinkling pastel stars scattered over a backdrop
        static readonly Color[] Twinkle = { new(1f, .56f, .78f), new(.71f, .63f, 1f), new(.55f, .88f, .78f), new(1f, .84f, .43f), new(1f, .97f, .93f) };
        public static void Sparkles(VisualElement on, int n)
        {
            var rnd = new System.Random(n * 7919);  // the same every time, so a redrawn screen's sparkles stay put
            for (int i = 0; i < n; i++)
            {
                var s = on.E("spark");
                float sz = 14 + (float)rnd.NextDouble() * 26;
                s.style.left = Length.Percent((float)rnd.NextDouble() * 100);
                s.style.top = Length.Percent((float)rnd.NextDouble() * 100);
                s.style.width = sz; s.style.height = sz;
                s.style.unityBackgroundImageTintColor = Twinkle[rnd.Next(Twinkle.Length)];
                int period = 900 + rnd.Next(1400);
                s.schedule.Execute(() => s.ToggleInClassList("tw")).StartingIn(rnd.Next(period)).Every(period);
            }
        }
        void Hint(VisualElement p, string t) => Token(p.E("foot pados"), t, "pic");   // controller help; mouse users just click

        // ================= title =================
        void Title()
        {
            var t = layer.E("fill title");
            Sparkles(t.E("fill"), 22);
            var logo = t.E("logo");
            logo.L("GLITTER", "l1 h");
            logo.L("BUG", "l2 h");
            t.L("A tiny planet. A big party. A lot of glitter.", "tag");
            var col = t.E("tbtns");
            if (Game.HasSave) col.B("Continue shift", () => StartGame(true), "big", "play");
            col.B(Game.HasSave ? "New shift" : "Start your shift", () =>
            {
                if (Game.HasSave) Confirm("Start over? Your current shift will be lost.", () => StartGame(false));
                else StartGame(false);
            }, Game.HasSave ? "" : "big", "broom");
            col.B("Settings", () => Open("settings"), "", "gear-six");
            if (Application.platform != RuntimePlatform.WebGLPlayer && !Application.isMobilePlatform) col.B("Quit", Application.Quit, "", "sign-out");
            t.L("TidyCorp Galactic Janitorial is an equal-opportunity employer of disposable technicians.", "fine");
        }
        void Confirm(string q, Action yes)
        {
            layer.Clear();
            var p = Panel("ARE YOU SURE?", "warning", "small");
            p.L(q, "body");
            var r = p.E("row gap");
            r.B("Yes", yes, "warn", "check");
            r.B("No", () => Open(Game.I.playing ? "pause" : "title"), "", "x");
            Focus();
        }
        public void StartGame(bool load)
        {
            var g = Game.I;
            if (load && g.LoadGame()) { }
            else
            {
                Game.WipeSave();
                g.S = new State();
                g.Restore();
            }
            Flora.I.Restore();
            Bots.I.Restore();
            Collect.I.Restore();
            g.playing = true;
            Sfx.Music = "game";
            Player.Frozen = false;
            TitleCam(false);
            Open(null);
            if (!load) Game.Big("POMPOM", "Shift 1. Population: you. Glitter: all of it.");
            g.Save();
        }
        // the title shows the base from a slow drifting camera
        bool titleCam;
        float titleT;
        void TitleCam(bool on)
        {
            titleCam = on;
            var cam = Player.I.cam.transform;
            if (!on)
            {
                cam.SetParent(Player.I.head, false);
                cam.localPosition = Vector3.zero;
                cam.localRotation = Quaternion.identity;
                Player.Cut(Player.I.cam);
            }
            else cam.SetParent(null, true);
        }
        void LateUpdate()
        {
            if (screen == "title" && !titleCam && Player.I) TitleCam(true);
            if (!titleCam) return;
            titleT += Time.unscaledDeltaTime;
            var b = World.I.stations[0];
            var c = b.cannon.position;
            var up = c.normalized;
            var n = Vector3.ProjectOnPlane(Vector3.forward, up).normalized;
            var off = Quaternion.AngleAxis(titleT * 4 + 150, up) * n * 26 + up * 7;
            var cam = Player.I.cam.transform;
            cam.position = c + off;
            cam.rotation = Quaternion.LookRotation(c + up * 2 - cam.position, up);
        }

        // ================= pause and settings =================
        void Pause()
        {
            var p = Panel("PAUSED", "pause", "small");
            var S = Game.I.S;
            p.L($"{Num.Pct(Glitter.I.Fraction)} of Pompom sparkly  ·  {Num.Time(S.played)} on shift", "body center");
            var col = p.E("col");
            col.B("Resume", () => Open(null), "big", "play");
            col.B("Journal", () => Open("journal"), "", "book-open");
            col.B("Settings", () => Open("settings"), "", "gear-six");
            col.B("Save and quit to title", () =>
            {
                Game.I.Save();
                Game.I.playing = false;
                Sfx.Music = "menu";
                Open("title");
            }, "", "sign-out");
        }
        void SettingsScreen()
        {
            var p = Panel("SETTINGS", "gear-six");
            var sv = new ScrollView();
            sv.AddToClassList("scroll");
            p.Add(sv);
            void Slider(string name, float min, float max, Func<float> get, Action<float> set, Func<float, string> show)
            {
                var r = sv.E("srow");
                r.L(name, "sname");
                var bar = r.E("sbar grow");
                var f = bar.E("sf");
                var v = r.L("", "sval");
                void Draw()
                {
                    float x = Mathf.InverseLerp(min, max, get());
                    f.style.width = Length.Percent(x * 100);
                    v.Set(show(get()));
                }
                void Step(int d)
                {
                    set(Mathf.Clamp(get() + (max - min) / 20 * d, min, max));
                    Draw();
                    Sfx.Play("tick", .4f);
                }
                bar.pickingMode = PickingMode.Position;
                bar.RegisterCallback<PointerDownEvent>(e =>
                {
                    set(Mathf.Lerp(min, max, Mathf.Clamp01(e.localPosition.x / bar.resolvedStyle.width)));
                    Draw();
                });
                bar.RegisterCallback<PointerMoveEvent>(e =>
                {
                    if ((e.pressedButtons & 1) == 0) return;
                    set(Mathf.Lerp(min, max, Mathf.Clamp01(e.localPosition.x / bar.resolvedStyle.width)));
                    Draw();
                });
                r.Go(() => Step(1), adjust: Step);
                Draw();
            }
            void Toggle(string name, Func<bool> get, Action<bool> set)
            {
                var r = sv.E("srow");
                r.L(name, "sname");
                r.E("grow");
                var v = r.L("", "sval tog");
                void Draw() => v.Set(get() ? "ON" : "OFF");
                r.Go(() =>
                {
                    set(!get());
                    Draw();
                    Sfx.Play("tick", .4f);
                }, adjust: d =>
                {
                    set(d > 0);
                    Draw();
                });
                Draw();
            }
            string P(float v) => Mathf.RoundToInt(v * 100) + "%";
            Slider("Look sensitivity", .2f, 3, () => Settings.Sens, v => Settings.Sens = v, v => v.ToString("0.0"));
            Slider("Field of view", 60, 100, () => Settings.Fov, v => Settings.Fov = v, v => v.ToString("0") + "°");
            Slider("Sound effects", 0, 1, () => Settings.Sfx, v => Settings.Sfx = v, P);
            Slider("Music", 0, 1, () => Settings.Music, v => Settings.Music = v, P);
            Slider("M.O.P.'s voice", 0, 1, () => Settings.Voice, v => Settings.Voice = v, P);
            Slider("Text size", .8f, 1.3f, () => Settings.Ui, v => Settings.Ui = v, P);
            Slider("Screen shake", 0, 1, () => Settings.Shake, v => Settings.Shake = v, P);
            Toggle("Head bob", () => Settings.Bob, v => Settings.Bob = v);
            Toggle("Invert look", () => Settings.InvertY, v => Settings.InvertY = v);
            Toggle("Controller rumble", () => Settings.Rumble, v => Settings.Rumble = v);
            Hint(p, "[ADJUST] Change   [BACK] Back");
        }

        // ================= the Supply Locker =================
        void Locker()
        {
            var S = Game.I.S;
            var p = Panel("SUPPLY LOCKER", "shopping-bag", "wide");
            var tabs = p.E("tabs");
            foreach (var (id, name) in new[] { ("tools", "Tools"), ("body", "You"), ("market", "Market"), ("robots", "Robots") })
            {
                var t = tabs.B(name, () =>
                {
                    lockerTab = id;
                    Sfx.Play("tick", .5f);
                    Redraw("tab-" + id, false);
                }, lockerTab == id ? "tab on" : "tab");
                t.name = "tab-" + id;
            }
            p.L(Num.Money(S.money), "wallet2 h");
            var sv = new ScrollView();
            sv.AddToClassList("scroll");
            p.Add(sv);
            var grid = sv.E("grid");
            if (lockerTab == "tools")
                for (int i = 0; i < Content.Tools.Count; i++)
                {
                    var d = Content.Tools[i];
                    if (d.cost <= 0) continue;
                    int ti = i;
                    bool own = S.Has(d.id);
                    string stat = d.build ? "Build tool" : $"{d.halfW * 2:0.0#} m wide · holds {Num.Kg(S.ToolCap(i))}";
                    ItemCard(grid, "t-" + d.id, d.icon, d.name, d.desc, stat, own ? -1 : d.cost, own ? "Owned" : null, null, () => Game.I.BuyTool(ti));
                }
            for (int i = 0; i < Content.Upgrades.Count; i++)
            {
                var u = Content.Upgrades[i];
                if (u.cat != lockerTab) continue;
                int ui = i, lvl = S.up[i];
                bool max = lvl >= u.max, locked = !S.Met(u.needs);
                string stat = u.max == 1 ? (lvl > 0 ? "Installed" : "One-time upgrade") : (lvl > 0 ? u.effect(lvl) + "  »  " : "") + (max ? "MAX" : u.effect(lvl + 1));
                ItemCard(grid, "u-" + u.id, u.icon, u.name, u.desc, stat, max ? -1 : u.Cost(lvl), max ? (u.max == 1 ? "Owned" : "Maxed") : null,
                         locked ? "Needs " + Build.LockName(u.needs) : null, () => Game.I.BuyUpgrade(ui), u.max > 1 ? (lvl, u.max) : ((int, int)?)null);
            }
            Hint(p, "[OK] Buy   [PAGE] Tabs   [BACK] Close");
        }
        void ItemCard(VisualElement grid, string name, string icon, string title, string desc, string stat, double cost, string done, string locked,
                      Func<bool> buy, (int lvl, int max)? pips = null)
        {
            var c = grid.E("item");
            c.name = name;
            var top = c.E("row");
            top.Ic(icon, "iic");
            var tt = top.E("grow");
            tt.L(title, "iname h");
            if (pips != null)
            {
                var pr = tt.E("pips");
                for (int k = 0; k < pips.Value.max; k++) pr.E(k < pips.Value.lvl ? "pip on" : "pip");
            }
            c.L(desc, "idesc");
            c.L(stat, "istat");
            var S = Game.I.S;
            var foot = c.E("ifoot");
            if (done != null)
            {
                foot.L(done, "idone h");
                c.AddToClassList("owned");
                c.Go(() => Sfx.Play("nope", .4f));
            }
            else if (locked != null)
            {
                foot.Ic("lock", "lic");
                foot.L(locked, "ilock");
                c.AddToClassList("locked");
                c.Go(() => Sfx.Play("nope", .4f));
            }
            else
            {
                bool can = S.money >= cost;
                foot.L(Num.Money(cost), "icost h" + (can ? "" : " poor"));
                c.On("afford", can);
                c.Go(() =>
                {
                    string keep = name;
                    if (buy())
                    {
                        Vfx.Confetti(Player.I.cam.transform.position + Player.I.cam.transform.forward * 2, 20, 3);
                        Redraw(keep);
                    }
                    else Sfx.Play("nope", .6f);
                });
            }
        }

        // ================= building, garage, teleport =================
        void BuildMenu()
        {
            var S = Game.I.S;
            var p = Panel("HEX WRENCH", "wrench", "wide fit");
            p.L("Build on any clean plot. Buildings on neighbouring plots join into one network.", "body");
            var sv = new ScrollView();
            sv.AddToClassList("scroll");
            p.Add(sv);
            var grid = sv.E("grid");
            for (int i = 0; i < Content.Buildings.Count; i++)
            {
                var d = Content.Buildings[i];
                int bi = i;
                bool locked = !S.Met(d.needs);
                string stat = d.power > 0 ? $"+{d.power} power by day" : d.power < 0 ? $"Uses {-d.power} power" : d.store > 0 ? $"Stores {d.store} kg" : "";
                if (d.id == "hive") stat = $"{S.Brood} Glitterbugs";
                stat += (string.IsNullOrEmpty(stat) ? "" : "   ·   ") + $"built: {Net.I.Count(d.id)}";
                var c = grid.E("item" + (Build.I.choice == i ? " chosen" : ""));
                c.name = "b-" + d.id;
                var top = c.E("row");
                top.Ic(d.icon, "iic");
                top.L(d.name, "iname h grow");
                c.L(d.desc, "idesc");
                c.L(stat, "istat");
                var foot = c.E("ifoot");
                if (locked)
                {
                    foot.Ic("lock", "lic");
                    foot.L("Needs a " + Build.LockName(d.needs), "ilock");
                    c.AddToClassList("locked");
                    c.Go(() => Sfx.Play("nope", .4f));
                }
                else
                {
                    foot.L(Num.Money(d.cost), "icost h" + (S.money >= d.cost ? "" : " poor"));
                    c.Go(() =>
                    {
                        Build.I.choice = bi;
                        Sfx.Play("pick");
                        Open(null);
                    });
                }
            }
            Hint(p, "[OK] Choose   [BACK] Close");
        }
        void Garage()
        {
            var S = Game.I.S;
            var p = Panel("GARAGE", "garage", "wide fit");
            var grid = p.E("grid");
            Net.Bld garage = null;
            var pp = Player.I.transform.position;
            float bd = float.MaxValue;
            foreach (var b in Net.I.all)
                if (b.def.id == "garage" && (b.pos - pp).sqrMagnitude < bd)
                {
                    bd = (b.pos - pp).sqrMagnitude;
                    garage = b;
                }
            foreach (var v in Content.Vehicles)
            {
                bool own = S.Has("v:" + v.id);
                var c = grid.E("item");
                c.name = "v-" + v.id;
                var top = c.E("row");
                top.Ic(v.icon, "iic");
                top.L(v.name, "iname h grow");
                c.L(v.desc, "idesc");
                c.L($"{v.halfW * 2:0.#} m wide · {v.speed:0} m/s · holds {Num.Kg(v.cap * S.CapMult)}", "istat");
                var foot = c.E("ifoot");
                var vid = v.id;
                if (own)
                {
                    bool out_ = Vehicles.I.car != null && Vehicles.I.car.def.id == v.id;
                    foot.L(out_ ? "Summon here again" : "Summon", "idone h");
                    c.Go(() =>
                    {
                        Vehicles.I.SummonAtGarage(vid, garage);
                        Open(null);
                    });
                }
                else
                {
                    foot.L(Num.Money(v.cost), "icost h" + (S.money >= v.cost ? "" : " poor"));
                    c.Go(() =>
                    {
                        if (Game.I.BuyVehicle(vid))
                        {
                            Vehicles.I.SummonAtGarage(vid, garage);
                            Open(null);
                        }
                        else Sfx.Play("nope");
                    });
                }
            }
            if (Vehicles.I.car != null) p.B("Park the " + Vehicles.I.car.def.name, () =>
            {
                Vehicles.I.Park();
                Open(null);
            }, "", "garage");
            Hint(p, "[OK] Choose   [BACK] Close");
        }
        void Teleport()
        {
            var p = Panel("TELEPORTER", "shooting-star", "small");
            p.L("Step through to any open station.", "body");
            var col = p.E("col");
            var here = World.I.NearestStation(Player.I.transform.position, false);
            foreach (var s in World.I.stations)
            {
                int i = s.index;
                if (s == here) continue;
                var r = col.E("trow" + (s.Open ? "" : " shut"));
                r.Ic(s.Open ? "map-pin" : "lock", "tic2");
                var g = r.E("grow");
                g.L(Planet.StationNames[i] + " STATION", "tn h");
                g.L(s.Open ? $"{Planet.Arc(s.cannon.position, Player.I.transform.position):0} m away" : $"Closed. Repair its cannon for {Num.Money(Content.StationCost[i])}.", "td");
                if (s.Open)
                {
                    r.L("GO", "tgo h");
                    r.Go(() =>
                    {
                        Open(null);
                        World.I.TeleportTo(i);
                    });
                }
            }
            Hint(p, "[OK] Go   [BACK] Close");
        }

        // ================= journal =================
        void Journal()
        {
            var S = Game.I.S;
            var p = Panel("JOURNAL", "book-open", "wide");
            var tabs = p.E("tabs");
            foreach (var (id, name) in new[] { ("jobs", "Shift"), ("cards", $"Guest cards {S.Get("balloons")}/{Content.Balloons}"),
                                               ("wrecks", $"Wrecks {S.Get("wrecks")}/{Content.Wrecks}"), ("ach", $"Medals {S.done.Count}/{Content.Achievements.Count}") })
            {
                var t = tabs.B(name, () =>
                {
                    journalTab = id;
                    Sfx.Play("tick", .5f);
                    Redraw("tab-" + id, false);
                }, journalTab == id ? "tab on" : "tab");
                t.name = "tab-" + id;
            }
            var sv = new ScrollView();
            sv.AddToClassList("scroll");
            p.Add(sv);
            if (journalTab == "jobs")
            {
                var g = sv.E("stats");
                void St(string k, string v)
                {
                    var r = g.E("stat");
                    r.L(k, "sk");
                    r.L(v, "sv h");
                }
                St("Pompom sparkly", Num.Pct(Glitter.I.Fraction));
                St("Plots finished by you", Num.Full((long)S.Get("plots_me")));
                St("Plots finished by robots", Num.Full((long)S.Get("plots_bots")));
                St("Glitter shipped", Num.Kg((float)S.Get("kg")));
                St("Earned in total", Num.Money(S.earned));
                St("Time on shift", Num.Time(S.played));
                St("Swishes", Num.Full((long)S.Get("swish")));
                St("Bunbots", Bots.I.Count(Bots.Kind.Bun).ToString());
                St("Glitterbugs", Bots.I.Count(Bots.Kind.Bug).ToString());
                St("Distance walked", $"{S.Get("walk") / 1000:0.0} km");
                if (S.encore > 0) St("Encore", $"#{S.encore}  (pay x{1 + .5 * S.encore:0.#})");
                var jl = sv.E("joblist");
                foreach (var j in Talk.Jobs)
                {
                    bool done = S.seen.Contains("job_" + j.id);
                    var r = jl.E("jrow" + (done ? " done" : ""));
                    r.Ic(done ? "check-circle" : j.icon, "jic");
                    r.L(j.text, "jtx");
                    if (!done) break;
                }
            }
            else if (journalTab == "cards")
            {
                var grid = sv.E("cards");
                for (int i = 0; i < Content.Balloons; i++)
                {
                    var c = grid.E("gcard" + (S.balloons[i] ? " got" : ""));
                    if (S.balloons[i])
                    {
                        var g = Content.Guest(i);
                        c.L(g.name, "gn h");
                        c.L("of " + g.from, "gf");
                        c.L($"Brought {g.gift}. {g.quirk}", "gd");
                    }
                    else c.L("?", "gq h");
                    c.L("#" + (i + 1), "gi");
                }
            }
            else if (journalTab == "wrecks")
            {
                for (int i = 0; i < Content.Wrecks; i++)
                {
                    var c = sv.E("lore" + (S.wrecks[i] ? " got" : ""));
                    var l = Content.WreckLore[i];
                    c.L(S.wrecks[i] ? l.name : "Unsurveyed wreck", "ln h");
                    c.L(S.wrecks[i] ? l.lore : "Somewhere on Pompom, a party float lies on its side. Find it and hold [USE] by its beacon.", "ll");
                }
            }
            else
            {
                var grid = sv.E("grid");
                foreach (var a in Content.Achievements)
                {
                    bool got = S.done.Contains(a.id);
                    var c = grid.E("ach" + (got ? " got" : ""));
                    c.Ic(a.icon, "aic");
                    var g = c.E("grow");
                    g.L(a.name, "an h");
                    g.L(a.desc + (a.reward > 0 ? $"  ({Num.Money(a.reward)})" : ""), "ad");
                }
            }
            Hint(p, "[PAGE] Tabs   [SCROLL] Scroll   [BACK] Close");
        }

        // ================= map and credits =================
        void MapScreen()
        {
            var m = layer.E("mapui");
            var S = Game.I.S;
            m.L("POMPOM", "mt h");
            m.L($"{Num.Pct(Glitter.I.Fraction)} sparkly · {Num.Full(Glitter.I.Cleaned)} of {Num.Full(Glitter.I.Count)} plots", "ms");
            if (S.Lvl("radar") == 0) m.L("Buy Party Radar to see balloons and wrecks here.", "ms dim");
            Token(m.E("foot"), "Drag or [LOOK] to spin   ·   scroll to zoom   ·   [MAP] to close", "pic");
        }
        void Credits()
        {
            var c = layer.E("fill credits");
            var roll = c.E("roll");
            roll.AddToClassList("pop");
            roll.schedule.Execute(() => roll.RemoveFromClassList("pop")).StartingIn(16);
            roll.L("GLITTERBUG", "ctitle h");
            roll.L("Pompom is sparkling.", "ch h");
            var crew = roll.E("crow");
            void Credit(VisualElement row, string a, string b, string cls)
            {
                var cell = row.E(cls);
                cell.L(a, "cr");
                cell.L(b, "cn h");
            }
            Credit(crew, "Supervisor", "M.O.P.", "ccell");
            Credit(crew, "Glitter Remediation Technician", "You", "ccell");
            var stats = roll.E("crow cstats");
            Credit(stats, "Bunbots", Num.Full(Bots.I.Count(Bots.Kind.Bun)), "cstat");
            Credit(stats, "Glitterbugs", Num.Full(Bots.I.Count(Bots.Kind.Bug)), "cstat");
            Credit(stats, "Time on shift", Num.Time(Game.I.S.played), "cstat");
            Credit(stats, "Glitter shipped", Num.Kg((float)Game.I.S.Get("kg")), "cstat");
            roll.L("Made with Unity, Blender and a great deal of glitter", "cmade");
            roll.L("Thanks for playing!", "cthanks h");
            var col = c.E("tbtns");
            col.B("Play on", () =>
            {
                Ending.I.PlayOn();
                Open(null);
            }, "big", "play");
            col.B("Encore: new shift, more pay", () =>
            {
                Ending.I.Encore();
                Open(null);
            }, "", "confetti");
        }

        // ================= controller navigation =================
        static bool Usable(VisualElement e) => e.panel != null && e.resolvedStyle.display != DisplayStyle.None && e.worldBound.width > 0 && e.enabledInHierarchy;
        void Focus()
        {
            layer.schedule.Execute(() =>
            {
                if (!In.PadOrKeys || sel != null && Usable(sel)) return;
                if (First() is VisualElement first) Select(first);
            }).StartingIn(20);
        }
        /// The button a controller lands on first: the top one that isn't a close button or a tab.
        VisualElement First()
        {
            VisualElement first = null;
            layer.Query(null, "nav").ForEach(e =>
            {
                if (first == null && Usable(e) && !e.ClassListContains("xbtn") && !e.ClassListContains("tab")) first = e;
            });
            return first;
        }
        void Select(VisualElement e)
        {
            sel?.RemoveFromClassList("sel");
            sel = e;
            sel.AddToClassList("sel");
            var sv = sel.GetFirstAncestorOfType<ScrollView>();
            sv?.ScrollTo(sel);
            (sel.userData as Nav)?.hover?.Invoke();
        }
        void MenuInput()
        {
            if (screen == null) return;
            if (In.Esc || In.Back)
            {
                if (screen == "title" || screen == "credits") return;
                Close();
                return;
            }
            if (screen == "map" && In.MapKey)
            {
                Close();
                return;
            }
            if (screen == "locker" && In.Shop)
            {
                Close();
                return;
            }
            if (screen == "journal" && In.Journal)
            {
                Close();
                return;
            }
            int pg = In.Page;
            if (pg != 0 && (screen == "locker" || screen == "journal"))
            {
                string[] tabs = screen == "locker" ? new[] { "tools", "body", "market", "robots" } : new[] { "jobs", "cards", "wrecks", "ach" };
                ref string cur = ref (screen == "locker" ? ref lockerTab : ref journalTab);
                int i = (Array.IndexOf(tabs, cur) + pg + tabs.Length) % tabs.Length;
                cur = tabs[i];
                Sfx.Play("tick", .5f);
                Redraw(null, false);
                return;
            }
            if (Mathf.Abs(In.Reel) > .2f && layer.Q<ScrollView>() is ScrollView sv) sv.scrollOffset += new Vector2(0, -In.Reel * 900 * Time.unscaledDeltaTime);
            var d = In.Nav;
            if (d != Vector2Int.zero)
            {
                if (sel != null && !Usable(sel)) sel = null;
                if (sel == null) Focus();
                else if (sel.userData is Nav n && n.adjust != null && d.x != 0) n.adjust(d.x);
                else
                {
                    var from = sel.worldBound.center;
                    VisualElement best = null;
                    float bs = float.MaxValue;
                    layer.Query(null, "nav").ForEach(e =>
                    {
                        if (e == sel || !Usable(e)) return;
                        var v = e.worldBound.center - from;
                        var dir = new Vector2(d.x, -d.y);
                        float along = Vector2.Dot(v, dir);
                        if (along < 4) return;
                        float side = Mathf.Abs(v.x * dir.y - v.y * dir.x);
                        float s = along + side * 2.5f;
                        if (s < bs)
                        {
                            bs = s;
                            best = e;
                        }
                    });
                    if (best != null)
                    {
                        Select(best);
                        Sfx.Play("hover", .3f);
                    }
                }
            }
            if (In.Submit)
            {
                // the first press on a controller picked up mid-menu presses the top button rather than doing nothing
                if (sel == null || !Usable(sel)) { if (First() is VisualElement f) Select(f); else return; }
                (sel.userData as Nav)?.act?.Invoke();
            }
        }
    }
}
