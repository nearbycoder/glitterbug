using System;
using System.IO;
using UnityEngine;

namespace GB
{
    /// The hub: money, progress, events and saving. Everything else talks through here.
    [DefaultExecutionOrder(-100)]
    public class Game : MonoBehaviour
    {
        public static Game I { get; private set; }
        [NonSerialized] public State S = new State();
        public bool playing;
        public static event Action<string, string, string> Toast;       // icon, title, text
        public static event Action<string, string> Banner;
        public static event Action<double, Vector3, int> Paid;          // amount, where, kind (0 sale, 1 bounty, 2 swish, 3 prize)
        public static event Action<Achievement> Unlocked;
        public static event Action Changed;
        public static event Action<string, float, string> Tip;          // M.O.P. says: text, seconds, mood
        public double rate;                                             // recent income per second
        double rateAcc;
        float rateT, saveT, achT;
        public static string TestDir;
        // the editor keeps its own save, so playing or testing in Unity never touches the shift in the built game
        public static string Dir => TestDir ?? (Application.isEditor ? Path.Combine(Application.persistentDataPath, "Editor") : Application.persistentDataPath);
        public static string SaveFile => Path.Combine(Dir, "shift.json");
        static string GlitterFile => Path.Combine(Dir, "glitter.bin");
        public static bool HasSave => File.Exists(SaveFile) && File.Exists(GlitterFile);
        public static bool NoSave;

        void Awake()
        {
            I = this;
            Glitter.Cleared += OnCleared;
        }
        void OnDestroy() => Glitter.Cleared -= OnCleared;
        public static void Say(string t, float s = 6, string mood = "talk") => Tip?.Invoke(t, s, mood);
        public static void Notify(string i, string t, string d) => Toast?.Invoke(i, t, d);
        public static void Big(string t, string d) => Banner?.Invoke(t, d);
        public static void Dirty() => Changed?.Invoke();

        // ---------------- money ----------------
        public double Price(float kg, int goods) => kg * Content.PricePerKg * Content.GoodsMult[goods] * S.Market;
        /// Ships goods to the Party Planet. bonus: 1.1 for a Swish!
        public double Sell(float kg, int goods, Vector3 at, float bonus = 1, int kind = 0, bool quiet = false)
        {
            if (kg <= 0) return 0;
            double v = Price(kg, goods) * bonus;
            S.Inc("kg", kg);
            if (goods == 1) S.Inc("sequins_sold", kg);
            if (goods == 2) S.Inc("gems_sold", kg);
            Earn(v);
            if (!quiet) Paid?.Invoke(v, at, kind);
            return v;
        }
        public void Earn(double v)
        {
            S.money += v;
            S.earned += v;
            rateAcc += v;
            Dirty();
        }
        /// Money back (packing up a building): spendable, but it isn't new earnings, so it can't farm the money medals.
        public void Refund(double v)
        {
            S.money += v;
            Dirty();
        }
        public void Prize(double v, Vector3 at)
        {
            Earn(v);
            Paid?.Invoke(v, at, 3);
        }
        public bool Spend(double v)
        {
            if (S.money < v - 1e-6) return false;
            S.money -= v;
            Dirty();
            return true;
        }
        void OnCleared(int plot, int who)
        {
            if (!playing || who == 2) return;
            double b = S.BountyCash;
            if (who == 0)
            {
                S.Inc("plots_me");
                if (Sky.I && Sky.I.Night > .6f) S.Inc("nightplot");
            }
            else S.Inc("plots_bots");
            S.Set("pct", Math.Floor(Glitter.I.Fraction * 1000) / 10);
            Earn(b);
            Paid?.Invoke(b, Planet.I.dir[plot] * (Planet.R + Planet.I.height[plot] + 1.5f), 1);
            if (Glitter.I.Cleaned >= Glitter.I.Count && !S.ended) Ending.Begin();
        }

        // ---------------- buying ----------------
        public bool BuyUpgrade(int i)
        {
            var u = Content.Upgrades[i];
            if (S.up[i] >= u.max || !S.Met(u.needs)) return false;
            if (!Spend(u.Cost(S.up[i]))) return false;
            S.up[i]++;
            S.Inc("upgrades");
            Sfx.Play("buy");
            Dirty();
            return true;
        }
        public bool BuyTool(int t)
        {
            var d = Content.Tools[t];
            if (S.Has(d.id) || !Spend(d.cost)) return false;
            S.owned.Add(d.id);
            S.Inc("upgrades");
            Sfx.Play("buy");
            if (Tools.I) Tools.I.Equip(t);
            Dirty();
            return true;
        }
        public bool BuyVehicle(string id)
        {
            var v = Content.Vehicle(id);
            if (S.Has("v:" + id) || !Spend(v.cost)) return false;
            S.owned.Add("v:" + id);
            S.Inc("upgrades");
            Sfx.Play("buy");
            Dirty();
            return true;
        }

        // ---------------- ticking ----------------
        void Update()
        {
            if (!playing) return;
            float dt = Time.deltaTime;
            if (!S.ended) S.played += dt;
            rateT += dt;
            if (rateT > 1)
            {
                rate = rate * .8 + rateAcc / rateT * .2;
                rateAcc = 0;
                rateT = 0;
            }
            achT += dt;
            if (achT > 1)
            {
                achT = 0;
                CheckAchievements();
            }
            saveT += dt;
            if (saveT > 40)
            {
                saveT = 0;
                Save();
            }
        }
        public void CheckAchievements()
        {
            foreach (var a in Content.Achievements)
                if (!S.done.Contains(a.id) && a.value(S) >= a.goal)
                {
                    S.done.Add(a.id);
                    if (a.reward > 0) Earn(a.reward);
                    Unlocked?.Invoke(a);
                    Sfx.Play("achieve");
                }
        }

        // ---------------- saving ----------------
        public void Save()
        {
            if (NoSave || !playing) return;
            try
            {
                if (Player.I)
                {
                    S.pos = Player.I.transform.position;
                    S.yaw = Player.I.yaw;
                }
                if (Tools.I) Tools.I.Flush();
                if (Vehicles.I) Vehicles.I.Flush();
                if (Net.I) Net.I.Flush();
                Directory.CreateDirectory(Dir);
                File.WriteAllText(SaveFile, JsonUtility.ToJson(S));
                File.WriteAllBytes(GlitterFile, Glitter.I.Save());
            }
            catch (Exception e)
            {
                Debug.LogWarning("save failed: " + e.Message);
            }
        }
        public bool LoadGame()
        {
            try
            {
                var s = JsonUtility.FromJson<State>(File.ReadAllText(SaveFile));
                if (s.up.Length != Content.Upgrades.Count) Array.Resize(ref s.up, Content.Upgrades.Count);
                if (s.load.Length != Content.Tools.Count) Array.Resize(ref s.load, Content.Tools.Count);
                if (s.balloons.Length != Content.Balloons) Array.Resize(ref s.balloons, Content.Balloons);
                if (s.wrecks.Length != Content.Wrecks) Array.Resize(ref s.wrecks, Content.Wrecks);
                S = s;
                Glitter.I.Load(File.ReadAllBytes(GlitterFile));
                Restore();
                return true;
            }
            catch (Exception e)
            {
                Debug.LogWarning("load failed: " + e.Message);
                return false;
            }
        }
        /// Rebuilds the world from S (after loading, or starting fresh).
        public void Restore()
        {
            if (Net.I) Net.I.Restore();
            if (World.I) World.I.Restore();
            if (Vehicles.I) Vehicles.I.Restore();
            if (Flora.I) Flora.I.Restore();
            if (Tools.I) Tools.I.Restore();
            if (Player.I)
            {
                if (S.pos != Vector3.zero) Player.I.Teleport(S.pos, S.yaw);
                else Player.I.Spawn();
            }
            Dirty();
        }
        public static void WipeSave()
        {
            if (NoSave) return;
            try
            {
                File.Delete(SaveFile);
                File.Delete(GlitterFile);
            }
            catch
            {
            }
        }
        void OnApplicationQuit() => Save();
        static bool Fickle => Application.isMobilePlatform || Application.platform == RuntimePlatform.WebGLPlayer;
        void OnApplicationPause(bool away)
        {
            if (away && Fickle) Save();
        }
        void OnApplicationFocus(bool here)
        {
            if (!here && Fickle) Save();
        }
    }
}
