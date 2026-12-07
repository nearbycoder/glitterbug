using System;
using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    [Serializable]
    public class Jar
    {
        public float kg;
        public int goods; // Goods
    }
    [Serializable]
    public class Placed
    {
        public string id;
        public int plot, rot;
        public float stock; // kg of glitter waiting
        public float sequins, gems, energy;
    }

    /// Everything that is saved. Plain fields so JsonUtility can write it.
    [Serializable]
    public class State
    {
        public double money, earned, played;
        public int[] up = new int[Content.Upgrades.Count];
        public List<string> owned = new List<string> { "toothbrush" }; // tools, vehicles ("v:id"), flags ("f:id")
        public List<string> done = new List<string>();                 // achievements
        public List<string> seen = new List<string>();                 // talks heard
        public List<Placed> built = new List<Placed>();
        public List<Jar> rack = new List<Jar>();
        public float[] load = new float[Content.Tools.Count];          // kg in each tool
        public int tool;
        public bool[] balloons = new bool[Content.Balloons];
        public bool[] wrecks = new bool[Content.Wrecks];
        public bool[] stations = { true, false, false, false };
        public List<string> statK = new List<string>();
        public List<double> statV = new List<double>();
        public int encore;                // finished the planet this many times
        public Vector3 pos;
        public float yaw;
        public string vehicle;            // the vehicle parked out, if any
        public Vector3 vehiclePos;
        public float vehicleYaw, vehicleLoad;
        public bool ended;

        // ---- counters ----
        public double Get(string k)
        {
            int i = statK.IndexOf(k);
            return i < 0 ? 0 : statV[i];
        }
        public void Inc(string k, double v = 1)
        {
            int i = statK.IndexOf(k);
            if (i < 0)
            {
                statK.Add(k);
                statV.Add(v);
            }
            else statV[i] += v;
        }
        public void Max(string k, double v)
        {
            if (v > Get(k)) Set(k, v);
        }
        public void Set(string k, double v)
        {
            int i = statK.IndexOf(k);
            if (i < 0)
            {
                statK.Add(k);
                statV.Add(v);
            }
            else statV[i] = v;
        }
        public bool Has(string id) => owned.Contains(id);
        public int Lvl(string id)
        {
            int i = Content.Upgrades.FindIndex(u => u.id == id);
            return i < 0 ? 0 : up[i];
        }
        public int Built(string id)
        {
            int n = 0;
            foreach (var b in built)
                if (b.id == id) n++;
            return n;
        }
        /// Whether a requirement like "scrubber", "rack", "b:hutch" or "f:met" is met.
        public bool Met(string need)
        {
            if (string.IsNullOrEmpty(need)) return true;
            if (need.StartsWith("b:")) return Built(need.Substring(2)) > 0 || Get("ever_" + need.Substring(2)) > 0;
            if (Content.Upgrade(need) != null) return Lvl(need) > 0;
            return Has(need);
        }

        // ---- derived stats ----
        public float WidthMult => 1 + .14f * Lvl("width");
        public float CapMult => 1 + .3f * Lvl("bins");
        public int Rack => 1 + Lvl("rack");
        public float Walk => 4.4f * (1 + .08f * Lvl("boots"));
        public float JumpH => 1.5f * (1 + .2f * Lvl("spring"));
        public bool Jet => Lvl("jet") > 0;
        public float JetTime => 3.2f * (1 + .45f * Lvl("fuel"));
        public float Throw => 1 + .35f * Lvl("arm");
        public double Market => (1 + .05 * Lvl("market")) * (1 + .5 * encore);
        public double BountyCash => Content.Bounty[Mathf.Min(Lvl("bounty"), Content.Bounty.Length - 1)] * (1 + .5 * encore);
        public float BunSpeed => 1 + .3f * Lvl("bunturbo");
        public float BugSpeed => 1 + .3f * Lvl("bugwings");
        public int Brood => 2 + Lvl("bugbrood");
        public float RefineSpeed => 1 + .35f * Lvl("refine");
        public float PetalPower => 1 + .4f * Lvl("petals");
        public float ToolCap(int t) => Content.Tools[t].cap * CapMult;
        public float RackKg
        {
            get {
                float s = 0;
                foreach (var j in rack) s += j.kg;
                return s;
            }
        }
    }
}
