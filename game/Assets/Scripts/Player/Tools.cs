using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// What's in your hands: sweeping, packing jars onto your back rack, throwing them and delivering them.
    /// Each tool has its own bin, so switching to another tool when one is full lets you carry more.
    [DefaultExecutionOrder(-10)]
    public class Tools : MonoBehaviour
    {
        public static Tools I;
        public int slot;
        public bool Sweeping { get; private set; }
        public float sweepAmt;                // 0..1, how hard we're sweeping (for the view model and sound)
        public float packT, throwCharge;
        public bool fullFlash;
        float fullMsgT, sweptKg, sweptT, kgSfxT, lastKg;
        static State S => Game.I.S;
        public ToolDef Def => Content.Tools[slot];
        public float Load => S.load[slot];
        public float Cap => S.ToolCap(slot);
        public bool Full => !Def.build && Load >= Cap - .01f;
        public bool RackFull => S.rack.Count >= S.Rack;
        public float Held
        {
            get {
                float s = S.RackKg;
                foreach (var l in S.load) s += l;
                return s;
            }
        }
        public static event System.Action<int> Switched;
        public static event System.Action Packed, Thrown;

        void Awake() => I = this;
        public void Restore()
        {
            slot = Mathf.Clamp(S.tool, 0, Content.Tools.Count - 1);
            if (!S.Has(Def.id)) slot = 0;
            Switched?.Invoke(slot);
        }
        public void Flush() => S.tool = slot;
        public bool Owned(int t) => S.Has(Content.Tools[t].id);
        public void Equip(int t)
        {
            if (t < 0 || t >= Content.Tools.Count || !Owned(t) || t == slot) return;
            slot = t;
            Sfx.Play("swap", .6f);
            Switched?.Invoke(t);
            Game.Dirty();
        }
        void Cycle(int d)
        {
            int n = Content.Tools.Count;
            for (int k = 1; k <= n; k++)
            {
                int t = ((slot + d * k) % n + n) % n;
                if (Owned(t))
                {
                    Equip(t);
                    return;
                }
            }
        }

        void Update()
        {
            if (!Game.I || !Game.I.playing) return;
            float dt = Time.deltaTime;
            Sweeping = false;
            if (Player.I.Driving || Player.Frozen)
            {
                sweepAmt = Mathf.MoveTowards(sweepAmt, 0, dt * 4);
                return;
            }
            int s = In.Slot;
            if (s >= 0) Equip(s);
            int c = In.Cycle;
            if (c != 0 && !(Def.build && Build.I && Build.I.Menu)) Cycle(c);
            packT = Mathf.MoveTowards(packT, 0, dt * 3);
            if (Def.build)
            {
                sweepAmt = Mathf.MoveTowards(sweepAmt, 0, dt * 4);
                return; // Build handles the wrench
            }
            // ---- sweeping ----
            bool want = In.Fire;
            if (want && !Full)
            {
                Sweeping = true;
                var p = Player.I.transform.position;
                var up = p.normalized;
                var f = Player.I.fwd;
                float w = Def.halfW * S.WidthMult, d = Def.halfD;
                // the brush swings a little side to side; the footprint follows it
                float swing = Mathf.Sin(Time.time * 7.5f) * Mathf.Min(.35f, w * .25f);
                var centre = p + f * (Def.reach + d) + Vector3.Cross(up, f) * swing;
                // sweep the whole strip passed since last frame, so fast walking can't skip texels
                float speed = Player.I.hvel.magnitude;
                float extra = Mathf.Min(speed * dt * .6f, .5f);
                float kg = Glitter.I.Sweep(centre, f, w, d + extra, Cap - Load, 0);
                if (kg > 0)
                {
                    S.load[slot] = Mathf.Min(Cap, Load + kg);
                    sweptKg += kg;
                    S.Inc("swept", kg);
                    kgSfxT -= dt;
                    if (kgSfxT <= 0)
                    {
                        kgSfxT = .09f;
                        Sfx.Play("sweep_glitter", Mathf.Clamp01(.35f + kg * 4), .12f);
                    }
                    Vfx.Sweep(centre, up, f, w, kg);
                    if (Full) OnFull();
                    Game.Dirty();
                }
                sweepAmt = Mathf.MoveTowards(sweepAmt, kg > 0 ? 1 : .55f, dt * 5);
            }
            else
            {
                sweepAmt = Mathf.MoveTowards(sweepAmt, 0, dt * 4);
                if (want && Full && In.FireDown) OnFull();
            }
            if (In.AltDown) Pack(true);
            fullMsgT -= dt;
        }
        void OnFull()
        {
            if (S.Lvl("autopack") > 0 && !RackFull)
            {
                Pack(false);
                return;
            }
            if (fullMsgT > 0) return;
            fullMsgT = 4;
            fullFlash = true;
            Sfx.Play("full", .7f);
            // the bin flashes and chimes every time; M.O.P. only nags until you've got the hang of packing
            if (!RackFull)
            {
                if (S.Get("packed") < 10) Game.Say(S.Get("packed") < 3 ? "Bin's full! Pack it into a jar with [SIG]." : "Full. Pack it! [SIG]", 3, "point");
            }
            else
            {
                int other = BestOther();
                Game.Say(other >= 0 ? $"Rack's full too. Switch to the {Content.Tools[other].name} and keep going, or head to a cannon."
                                    : "Rack's full. Take your jars to a cannon!", 4, "point");
            }
        }
        int BestOther()
        {
            for (int t = Content.Tools.Count - 1; t >= 0; t--)
                if (t != slot && Owned(t) && !Content.Tools[t].build && S.load[t] < S.ToolCap(t) * .9f) return t;
            return -1;
        }
        /// Puts the current tool's glitter into a jar on the back rack.
        public bool Pack(bool loud)
        {
            if (Def.build) return false;
            if (Load <= .01f)
            {
                if (loud) Sfx.Play("nope", .5f);
                return false;
            }
            if (RackFull)
            {
                if (loud)
                {
                    Sfx.Play("nope", .6f);
                    Game.Say("No room on the rack. Deliver your jars, or upgrade the Jar Rack.", 3.5f, "point");
                }
                return false;
            }
            S.rack.Add(new Jar { kg = Load, goods = 0 });
            S.load[slot] = 0;
            S.Inc("packed");
            packT = 1;
            Sfx.Play("pack");
            Packed?.Invoke();
            Game.Dirty();
            return true;
        }
        /// Empties every tool and jar into a cannon or catcher. Returns kg delivered.
        public float DeliverAll(Vector3 at, System.Func<Jar, bool> into)
        {
            float kg = 0;
            for (int t = 0; t < S.load.Length; t++)
                if (S.load[t] > 0)
                {
                    var j = new Jar { kg = S.load[t] };
                    if (into(j))
                    {
                        kg += S.load[t];
                        S.load[t] = 0;
                    }
                }
            for (int i = S.rack.Count - 1; i >= 0; i--)
                if (into(S.rack[i]))
                {
                    kg += S.rack[i].kg;
                    S.rack.RemoveAt(i);
                }
            if (kg > 0) Game.Dirty();
            return kg;
        }
        /// Takes the top jar off the rack for throwing (or packs the current tool first).
        public Jar TakeJar()
        {
            if (S.rack.Count == 0 && !Pack(false)) return null;
            var j = S.rack[S.rack.Count - 1];
            S.rack.RemoveAt(S.rack.Count - 1);
            Thrown?.Invoke();
            Game.Dirty();
            return j;
        }
        public void GiveJar(Jar j)
        {
            S.rack.Add(j);
            Packed?.Invoke();
            Game.Dirty();
        }
    }
}
