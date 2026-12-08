using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;
using Cursor = UnityEngine.Cursor;

namespace GB
{
    /// The heads-up display and everything that pops up while playing. Screens (menus) live in Menus.cs.
    [DefaultExecutionOrder(90)]
    public partial class Ui : MonoBehaviour
    {
        public static Ui I;
        public static bool HudHidden;
        public UIDocument doc;
        public VisualElement Hud => hud;
        public struct Tap
        {
            public VisualElement e;
            public string id;
            public int slot;
        }
        public readonly List<Tap> Taps = new List<Tap>();

        VisualElement root, hud, layer, toasts, tip, tipFace, banner, promptBox, holdRing, holdFill, jobBox, jobF, rackRow, slotsRow, compass, compassStrip,
                      fuelBox, fuelF, carBox, carF, cross, pops, markers, cardBox, swish, keys, flash;
        Label cash, rate, pct, plots, tipT, tipN, banB, banS, promptT, jobT, jobN, toolName, toolKg, carT, cardT, cardS, cardD, cardK;
        readonly List<Label> tokens = new List<Label>();
        class Slot
        {
            public VisualElement e, f, icon;
            public Label n;
        }
        readonly List<Slot> slots = new List<Slot>();
        readonly List<VisualElement> jars = new List<VisualElement>();
        class Pop
        {
            public Label l;
            public Vector3 w;
            public float t;
        }
        readonly List<Pop> popL = new List<Pop>();
        double shownCash, payAcc;
        int payKind;
        Vector3 payAt;
        float payT, bannerT, tipLeft, tipType, cardT0, swishT;
        string tipFull = "";
        bool dirty = true;

        void Awake()
        {
            I = this;
            root = doc.rootVisualElement;
            root.styleSheets.Add(Resources.Load<StyleSheet>("UI/Main"));
            root.Cls("root");
            root.pickingMode = PickingMode.Ignore;
            BuildHud();
            layer = root.E("fill layer");
            Game.Toast += OnToast;
            Game.Banner += OnBanner;
            Game.Paid += OnPaid;
            Game.Unlocked += OnAch;
            Game.Changed += OnChanged;
            Game.Tip += OnTip;
            In.Changed += OnDevice;
            In.Unplugged += OnUnplugged;
            OnDevice();
        }
        void Start() => Open("title");
        void OnDestroy()
        {
            Game.Toast -= OnToast;
            Game.Banner -= OnBanner;
            Game.Paid -= OnPaid;
            Game.Unlocked -= OnAch;
            Game.Changed -= OnChanged;
            Game.Tip -= OnTip;
            In.Changed -= OnDevice;
            In.Unplugged -= OnUnplugged;
        }
        void OnChanged() => dirty = true;
        void OnDevice()
        {
            root.On("touch", In.Device == Device.Touch);
            root.On("pad", In.Device == Device.Pad);
            foreach (var l in tokens) l.Set(In.Say((string)l.userData));
            Fit();
            dirty = true;
            // picking up a controller with a menu open highlights a button straight away
            if (screen != null && In.PadOrKeys) Focus();
        }
        void OnUnplugged()
        {
            if (Game.I && Game.I.playing && screen == null) Open("pause");
        }
        void OnApplicationFocus(bool on)
        {
            if (!on && !In.Bot && !Application.isEditor && Game.I && Game.I.playing && screen == null && !Ending.Playing) Open("pause");
        }
        Vector2 fitted;
        void Fit()
        {
            var ps = doc.panelSettings;
            float w = Screen.width, h = Screen.height;
            bool phone = In.Device == Device.Touch && Screen.dpi > 0 && Mathf.Min(w, h) / Screen.dpi < 4.6f;
            float k = Mathf.Clamp(Settings.Ui, .8f, 1.3f) * (phone ? 1.3f : 1);
            root.On("phone", phone); // a phone's canvas is a third shorter, so some screens pack tighter
            ps.referenceResolution = new Vector2Int(Mathf.RoundToInt(1920 / k), Mathf.RoundToInt(1080 / k));
            ps.screenMatchMode = PanelScreenMatchMode.Shrink; // the whole 16:9 canvas always fits, on ultrawide and 4:3 alike
            fitted = new Vector2(w, h);
            safe = Screen.safeArea;
            // The game draws under a phone's camera hole and rounded corners, but keeps the HUD clear of them. The same margin
            // goes on both sides, so the crosshair stays in the middle of the picture.
            if (hud != null)
            {
                float s = Mathf.Min(w / ps.referenceResolution.x, h / ps.referenceResolution.y);
                float x = Mathf.Max(safe.xMin, w - safe.xMax) / s, y = Mathf.Max(safe.yMin, h - safe.yMax) / s;
                hud.style.left = hud.style.right = x;
                hud.style.top = hud.style.bottom = y;
                topshade.style.left = topshade.style.right = -x; // the shading still reaches the screen's edges
                topshade.style.top = -y;
            }
        }
        Rect safe;
        VisualElement topshade;
        /// A label whose [NAMES] become pictures of the right buttons and follow the controller.
        Label Token(VisualElement p, string t, string c)
        {
            var l = p.L(In.Say(t), c);
            l.userData = t;
            tokens.Add(l);
            return l;
        }

        // ================= building the HUD =================
        void BuildHud()
        {
            hud = root.E("fill hud");
            fitted = default; // fits it to the screen's safe area next frame
            topshade = hud.E("topshade");
            pops = hud.E("fill");
            markers = hud.E("fill");
            cross = hud.E("cross");
            // wallet
            var wal = hud.E("wallet");
            cash = wal.L("$0", "cash h");
            rate = wal.L("", "rate");
            // planet progress and compass
            var top = hud.E("top");
            var pr = top.E("progress");
            pr.Ic("globe-hemisphere-west", "pic");
            var pg = pr.E("grow");
            var row = pg.E("row");
            pct = row.L("0%", "pct h");
            row.L("SPARKLY", "pctk h");
            plots = row.L("", "plots");
            compass = top.E("compass");
            compassStrip = compass.E("strip");
            compass.E("tick");
            // next job
            jobBox = hud.E("job");
            var jh = jobBox.E("row");
            jh.Ic("clipboard-text", "jic");
            jh.L("NEXT JOB", "jk h");
            jobN = jh.L("", "jn");
            jobT = jobBox.L("", "jt");
            jobF = jobBox.Bar().f;
            toasts = hud.E("toasts");
            // tools and jars
            var tray = hud.E("tray");
            var tl = tray.E("toolline");
            toolName = tl.L("", "tname h");
            toolKg = tl.L("", "tkg");
            rackRow = tray.E("rack");
            slotsRow = tray.E("slots");
            for (int i = 0; i < Content.Tools.Count; i++)
            {
                var s = new Slot { e = slotsRow.E("slot") };
                s.icon = s.e.Ic(Content.Tools[i].icon);
                s.f = s.e.E("fillbar").E("f");
                s.n = s.e.L((i + 1).ToString(), "num h");
                slots.Add(s);
                Taps.Add(new Tap { e = s.e, slot = i });
            }
            // vehicle hopper and jetpack fuel
            carBox = hud.E("car");
            carT = carBox.L("", "h");
            carF = carBox.Bar().f;
            fuelBox = hud.E("fuel");
            fuelF = fuelBox.Bar().f;
            // prompt with a hold ring
            promptBox = hud.E("prompt");
            var pill = promptBox.E("pill");
            holdRing = pill.E("hold");
            holdFill = holdRing.E("hf");
            promptT = pill.L("", "h pic");
            // banner, swish, card
            banner = hud.E("banner out");
            banB = banner.L("", "b h");
            banS = banner.L("", "s");
            swish = hud.L("SWISH!", "swish h out");
            cardBox = hud.E("card out");
            cardK = cardBox.L("", "ck h");
            cardT = cardBox.L("", "ct h");
            cardS = cardBox.L("", "cs");
            cardD = cardBox.L("", "cd");
            // M.O.P. speaking
            tip = hud.E("tip out");
            tipFace = tip.E("face");
            var bb = tip.E("bubble");
            tipN = bb.L("M.O.P.", "n h");
            tipT = bb.L("", "tx");
            // key hints
            keys = hud.E("keys");
            void Hint(string id, string tok, string t, string ic)
            {
                var h = keys.E("hint");
                h.Ic(ic, "ti");
                Token(h, tok, "pic");
                h.L(t, "tx");
                Taps.Add(new Tap { e = h, id = id, slot = -1 });
            }
            Hint("shop", "[SHOP]", "Locker", "shopping-bag");
            Hint("map", "[MAP]", "Map", "globe-hemisphere-west");
            Hint("journal", "[JOURNAL]", "Journal", "book-open");
            Hint("pause", "[PAUSE]", "Pause", "pause");
            flash = root.E("fill flash");
        }

        // ================= events =================
        public static void Pay(double v, Vector3 at, int kind)
        {
            if (!I || v <= 0) return;
            I.OnPaid(v, at, kind);
        }
        void OnPaid(double v, Vector3 at, int kind)
        {
            payAcc += v;
            payAt = at;
            payKind = Math.Max(payKind, kind);
            if (payT <= 0) payT = .12f;
        }
        void FlushPay()
        {
            if (popL.Count < 14)
            {
                var c = payKind == 1 ? " bounty" : payKind == 2 ? " swishp" : payKind == 3 ? " prize" : "";
                var l = pops.L("+" + Num.Money(payAcc), "payout h" + c);
                popL.Add(new Pop { l = l, w = payAt + UnityEngine.Random.insideUnitSphere * .6f });
            }
            cash.AddToClassList("pop");
            Sfx.Play(payKind == 1 ? "bounty" : "cash", .45f, .08f);
            payAcc = 0;
            payKind = 0;
        }
        public static void Swish()
        {
            if (!I) return;
            I.swish.RemoveFromClassList("out");
            I.swishT = 1.2f;
        }
        public static void JobDone(string t)
        {
            if (!I) return;
            I.Toast("check-circle", "JOB DONE", t, "done");
        }
        public static void Card(int i, string name, string from, string gift, string quirk)
        {
            if (!I) return;
            I.ShowCard($"GUEST CARD {i + 1} / {Content.Balloons}", name, "of " + from, $"Brought {gift}. {quirk}");
        }
        public static void Lore(int i, string name, string lore)
        {
            if (!I) return;
            I.ShowCard($"PARTY WRECK {i + 1} / {Content.Wrecks}", name, "", lore);
        }
        void ShowCard(string k, string t, string s, string d)
        {
            cardK.Set(k);
            cardT.Set(t);
            cardS.Set(s);
            cardS.Show(s.Length > 0);
            cardD.Set(d);
            cardBox.RemoveFromClassList("out");
            cardT0 = 7;
        }
        void OnToast(string ic, string t, string d) => Toast(ic, t, d, "");
        void OnAch(Achievement a) => Toast("trophy", a.name, a.desc + (a.reward > 0 ? $"  +{Num.Money(a.reward)}" : ""), "medal");
        readonly Queue<Action> toastQ = new Queue<Action>();
        int toastLive;
        void Toast(string ic, string t, string d, string c)
        {
            void Go()
            {
                toastLive++;
                var e = toasts.E("toast out " + c);
                e.Ic(ic, "tic");
                var g = e.E("grow shrink");
                g.L(t, "t h");
                g.L(In.Say(d), "d");
                e.schedule.Execute(() => e.RemoveFromClassList("out")).StartingIn(30);
                e.schedule.Execute(() => e.AddToClassList("out")).StartingIn(4500);
                e.schedule.Execute(() =>
                {
                    e.RemoveFromHierarchy();
                    toastLive--;
                    if (toastQ.Count > 0) toastQ.Dequeue()();
                }).StartingIn(4850);
            }
            if (toastLive < 3) Go();
            else if (toastQ.Count < 8) toastQ.Enqueue(Go);
        }
        void OnBanner(string t, string s)
        {
            banB.Set(t);
            banS.Set(s ?? "");
            banS.Show(!string.IsNullOrEmpty(s));
            banner.RemoveFromClassList("out");
            bannerT = 3.2f;
            Sfx.Play("banner", .7f);
        }
        static readonly Dictionary<string, string> Faces = new Dictionary<string, string> {
            ["talk"] = "mop_neutral", ["happy"] = "mop_happy", ["excited"] = "mop_excited", ["shock"] = "mop_shocked", ["point"] = "mop_stern" };
        void OnTip(string t, float s, string mood)
        {
            tipFull = In.Say(t);
            tipType = 0;
            tipFace.style.backgroundImage = Resources.Load<Texture2D>("Portraits/" + (Faces.TryGetValue(mood, out var f) ? f : "mop_neutral"));
            float v = Voice.Say(t, "mop");
            tipLeft = Mathf.Max(s, 2.4f + t.Length * .055f, v + .6f);
            tip.RemoveFromClassList("out");
            if (v <= 0) Sfx.Play("mop_blip", .5f, .12f);
        }
        public bool TipShowing => tipLeft > 0;
        /// Clears every pop-up (tip, guest card, banner, toasts). The trailer recorder uses it between shots.
        public void Quiet(bool toastsOnly = false)
        {
            toasts.Clear();
            if (toastsOnly) return;
            tipLeft = 0;
            tip.AddToClassList("out");
            cardT0 = 0;
            cardBox.AddToClassList("out");
            bannerT = 0;
            banner.AddToClassList("out");
        }
        public void Flash(Color c)
        {
            flash.style.backgroundColor = c;
            flash.style.opacity = 1;
            flash.schedule.Execute(() => flash.style.opacity = 0).StartingIn(60);
        }

        // ================= every frame =================
        void Update()
        {
            if (new Vector2(Screen.width, Screen.height) != fitted || Screen.safeArea != safe) Fit();
            if (screen != null || !Game.I || !Game.I.playing) MenuInput();
            else GameInput();
            if (Game.I && Game.I.playing) Tick(Time.unscaledDeltaTime);
            hud.Show(Game.I && Game.I.playing && !HudHidden && screen != "title" && screen != "credits");
            hud.On("mapping", Map.On);
            hud.On("menu", screen != null && screen != "map");
            bool lockIt = Game.I && Game.I.playing && screen == null && !Map.On && In.Device != Device.Touch && !In.Bot;
            var want = lockIt ? CursorLockMode.Locked : CursorLockMode.None;
            if (Cursor.lockState != want) Cursor.lockState = want;
            Cursor.visible = !lockIt && In.Arrow;
        }
        void GameInput()
        {
            if (Ending.Playing) return;
            if (In.Esc) Open("pause");
            else if (In.Shop) Open("locker");
            else if (In.MapKey) Open("map");
            else if (In.Journal) Open("journal");
            else if (TouchPad.Down("shop")) Open("locker");
        }
        void Tick(float dt)
        {
            var g = Game.I;
            var S = g.S;
            // cash counts up
            shownCash = shownCash < S.money ? Math.Min(S.money, shownCash + Math.Max(1, (S.money - shownCash) * dt * 8)) : S.money;
            cash.Set(Num.Money(Math.Floor(shownCash)));
            cash.RemoveFromClassList("pop");
            rate.Set(g.rate > .05 ? "+" + Num.Money(g.rate) + "/s" : "");
            if (payT > 0 && (payT -= dt) <= 0) FlushPay();
            // pay popups float up from where they were earned
            for (int i = popL.Count - 1; i >= 0; i--)
            {
                var p = popL[i];
                p.t += dt;
                var sp = Proj(p.w + p.w.normalized * p.t * 1.1f);
                if (p.t > 1.6f || sp == null)
                {
                    p.l.RemoveFromHierarchy();
                    popL.RemoveAt(i);
                    continue;
                }
                p.l.style.left = sp.Value.x;
                p.l.style.top = sp.Value.y;
                p.l.style.opacity = Mathf.Clamp01((1.6f - p.t) * 2.5f);
            }
            // banner, swish, card, tip
            if (bannerT > 0 && (bannerT -= dt) <= 0) banner.AddToClassList("out");
            if (swishT > 0 && (swishT -= dt) <= 0) swish.AddToClassList("out");
            if (cardT0 > 0 && (cardT0 -= dt) <= 0) cardBox.AddToClassList("out");
            if (tipLeft > 0)
            {
                tipType += dt * 60;
                int n = Mathf.Min(tipFull.Length, (int)tipType);
                // don't cut a rich-text tag in half
                int lt = tipFull.LastIndexOf('<', Mathf.Max(0, n - 1));
                if (lt >= 0 && tipFull.IndexOf('>', lt) >= n) n = tipFull.IndexOf('>', lt) + 1;
                tipT.Set(tipFull.Substring(0, n));
                if ((tipLeft -= dt) <= 0) tip.AddToClassList("out");
            }
            // prompt
            var w = World.I;
            string pt = w.prompt;
            if (Build.I && Build.I.aimPlot >= 0 && Tools.I.Def.build && pt == null)
            {
                var d = Build.I.Def;
                // a hutch says how much its Bunbot would have to clean here
                string reach = "";
                if (d.id == "hutch" && Build.I.why == null)
                {
                    int n = Bots.DirtyInReach(Build.I.aimPlot);
                    reach = n == 0 ? "   <b>No glitter in reach!</b>" : $"   {n} dirty plot{(n == 1 ? "" : "s")} in reach";
                }
                pt = Build.I.why == null ? $"[FIRE] Build {d.name}  <b>{Num.Money(d.cost)}</b>{reach}   [SIG] Choose" :
                     Build.I.why == "pick" ? null : $"{Build.I.why}   [SIG] Choose";
            }
            else if (Tools.I.Def.build && pt == null) pt = "[SIG] Choose a building";
            promptBox.Show(!string.IsNullOrEmpty(pt) && screen == null);
            if (!string.IsNullOrEmpty(pt)) promptT.Set(In.Say(pt));
            bool hold = w.current != null && w.current.hold != null;
            holdRing.Show(hold);
            if (hold) holdFill.style.height = Length.Percent(w.holdT * 100);
            cross.On("aim", World.Aiming);
            // fuel and car
            var pl = Player.I;
            fuelBox.Show(S.Jet && pl.fuel < .999f);
            fuelF.Frac(pl.fuel);
            var car = Vehicles.I.driving;
            carBox.Show(car != null);
            if (car != null)
            {
                float cap = car.def.cap * S.CapMult;
                carT.Set($"{car.def.name.ToUpper()}  {Num.Kg(car.load)} / {Num.Kg(cap)}" + (car.load >= cap - .01f ? "   Full! Drive to a cannon" : "   [USE] Get out"));
                carF.Frac(car.load / cap);
            }
            Compass();
            MapMarkers();
            if (dirty)
            {
                dirty = false;
                Refresh();
            }
            // the tool bin fills as you sweep
            var t = Tools.I;
            for (int i = 0; i < slots.Count; i++) slots[i].f.Frac(Content.Tools[i].build ? 0 : S.load[i] / S.ToolCap(i));
            toolKg.Set(t.Def.build ? (S.money > 0 ? "" : "") : $"{Num.Kg(t.Load)} / {Num.Kg(t.Cap)}");
            toolKg.On("full", t.Full);
        }
        void Refresh()
        {
            var g = Game.I;
            var S = g.S;
            float f = Glitter.I.Fraction;
            pct.Set(Num.Pct(f));
            plots.Set($"{Num.Full(Glitter.I.Cleaned)} / {Num.Full(Glitter.I.Count)} plots");
            // tools
            for (int i = 0; i < slots.Count; i++)
            {
                bool own = S.Has(Content.Tools[i].id);
                slots[i].e.Show(own);
                slots[i].e.On("on", i == Tools.I.slot);
            }
            toolName.Set(Tools.I.Def.name.ToUpper());
            // jars on the rack
            while (jars.Count < S.Rack) jars.Add(rackRow.E("jar"));
            for (int i = 0; i < jars.Count; i++)
            {
                jars[i].Show(i < S.Rack);
                bool full = i < S.rack.Count;
                jars[i].On("full", full);
                jars[i].On("seq", full && S.rack[i].goods == 1);
                jars[i].On("gem", full && S.rack[i].goods == 2);
            }
            // job
            var j = Talk.I ? Talk.I.Current : null;
            jobBox.Show(j != null);
            if (j != null)
            {
                jobT.Set(In.Say(j.text));
                double have = Math.Min(j.goal, j.have(S));
                jobN.Set(j.goal > 1 ? $"{Num.Short(have)} / {Num.Short(j.goal)}" : "");
                jobF.Frac((float)(have / j.goal));
            }
        }
        Vector2? Proj(Vector3 w)
        {
            var cam = Player.I.cam;
            var sp = cam.WorldToScreenPoint(w);
            if (sp.z < .2f) return null;
            return RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(sp.x, Screen.height - sp.y));
        }

        // ================= compass =================
        class Mk
        {
            public VisualElement e, icon;
            public Label l;
        }
        readonly List<Mk> compassL = new List<Mk>(), mapL = new List<Mk>();
        static Mk Marker(List<Mk> pool, VisualElement parent, ref int n, string cls, string icon, string text)
        {
            if (n >= pool.Count)
            {
                var m = new Mk { e = parent.E() };
                m.icon = m.e.Ic("flag", "mki");
                m.l = m.e.L("", "mkl");
                pool.Add(m);
            }
            var k = pool[n++];
            k.e.ClearClassList();
            k.e.Cls(cls);
            k.icon.Show(icon != null);
            if (icon != null) k.icon.SetIcon(icon);
            k.l.Set(text ?? "");
            k.l.Show(!string.IsNullOrEmpty(text));
            return k;
        }
        int compassN;
        void Mark(Vector3 p, string text, string icon, string c, bool dist = true)
        {
            var pl = Player.I;
            var up = pl.Up;
            var to = Vector3.ProjectOnPlane(p - pl.transform.position, up);
            if (to.sqrMagnitude < .5f) return;
            float a = Vector3.SignedAngle(pl.fwd, to, up);
            if (Mathf.Abs(a) > 80) return;
            float m = Planet.Arc(p, pl.transform.position);
            var k = Marker(compassL, compassStrip, ref compassN, "cm " + c, icon, dist && m > 8 ? $"{m:0}m" : text);
            k.e.style.left = Length.Percent(50 + a / 80 * 50);
        }
        void Compass()
        {
            compassN = 0;
            var pl = Player.I;
            var p = pl.transform.position;
            var up = pl.Up;
            // north is the Base pole
            var n = Vector3.ProjectOnPlane(Vector3.up, up);
            if (n.sqrMagnitude > 1e-4f)
            {
                n.Normalize();
                var e = Vector3.Cross(up, n);
                Mark(p + n * 50, "N", null, "cardinal", false);
                Mark(p + e * 50, "E", null, "cardinal", false);
                Mark(p - n * 50, "S", null, "cardinal", false);
                Mark(p - e * 50, "W", null, "cardinal", false);
            }
            foreach (var s in World.I.stations) Mark(s.cannon.position, "", s.Open ? "house" : "lock", "st");
            if (Game.I.S.Lvl("radar") > 0)
            {
                var b = Collect.I.Nearest(p, false);
                if (b != null) Mark(b.pos, "", "balloon", "bal");
                var w = Collect.I.Nearest(p, true);
                if (w != null) Mark(w.pos, "", "treasure-chest", "wreck");
            }
            for (int i = compassN; i < compassL.Count; i++) compassL[i].e.Show(false);
        }

        // ================= map markers =================
        void MapMarkers()
        {
            int k = 0;
            void M(Vector3 w, string t, string icon, string c)
            {
                var sp = Map.Screen(w);
                if (sp == null) return;
                var m = Marker(mapL, markers, ref k, "mk " + c, icon, t);
                var q = RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(sp.Value.x, Screen.height - sp.Value.y));
                m.e.style.left = q.x;
                m.e.style.top = q.y;
            }
            if (Map.On && !Map.I.Cinematic)
            {
                var S = Game.I.S;
                M(Player.I.transform.position + Player.I.Up * 2, "YOU", "person-simple-run", "you");
                foreach (var s in World.I.stations)
                    M(s.cannon.position + s.dir * 6, Planet.StationNames[s.index] + (s.Open ? "" : " (closed)"), s.Open ? "house" : "lock", s.Open ? "st" : "st off");
                if (S.Lvl("radar") > 0)
                {
                    foreach (var b in Collect.I.balloons)
                        if (!S.balloons[b.index]) M(b.pos + b.up * 5, null, "balloon", "bal");
                    foreach (var w in Collect.I.wrecks)
                        if (!S.wrecks[w.index]) M(w.pos + w.up * 6, null, "treasure-chest", "wreck");
                }
                if (Vehicles.I.car != null) M(Vehicles.I.car.pos + Vehicles.I.car.pos.normalized * 3, Vehicles.I.car.def.name, "steering-wheel", "veh");
            }
            for (int i = k; i < mapL.Count; i++) mapL[i].e.Show(false);
        }
    }
}
