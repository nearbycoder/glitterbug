using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// 120 lost balloon bunches, each tied to a present (untie it for cash and a guest card), and 24 crashed party floats to
    /// survey for their story. Spots are the same every game, spread round the whole planet.
    [DefaultExecutionOrder(-45)]
    public class Collect : MonoBehaviour
    {
        public static Collect I;
        public class Item
        {
            public int index;
            public bool wreck;
            public Vector3 pos, up;
            public GameObject go;
            public Transform balloons, beacon;
            public float fly = -1, seed;
            public World.Use use;
        }
        public readonly List<Item> balloons = new List<Item>(), wrecks = new List<Item>();
        static State S => Game.I.S;

        void Awake() => I = this;
        void Start()
        {
            var r = new System.Random(777);
            var used = new List<Vector3>(Planet.Stations);
            used.AddRange(Flora.I.propSpots);
            Vector3 Pick(float spacing)
            {
                for (int t = 0; t < 4000; t++)
                {
                    var d = new Vector3((float)r.NextDouble() * 2 - 1, (float)r.NextDouble() * 2 - 1, (float)r.NextDouble() * 2 - 1);
                    if (d.sqrMagnitude > 1 || d.sqrMagnitude < .01f) continue;
                    d.Normalize();
                    bool ok = true;
                    foreach (var u in used)
                        if (Planet.Arc(u, d) < spacing)
                        {
                            ok = false;
                            break;
                        }
                    if (!ok) continue;
                    used.Add(d);
                    return d;
                }
                return Random.onUnitSphere;
            }
            for (int i = 0; i < Content.Wrecks; i++)
            {
                var d = Pick(60);
                var it = new Item { index = i, wreck = true, up = d, pos = Planet.Ground(d) };
                it.go = Art.Spawn("Wreck_" + (i % 4 + 1), transform);
                it.go.transform.position = it.pos;
                it.go.transform.rotation = Quaternion.AngleAxis((float)r.NextDouble() * 360, d) * World.Facing(it.pos, it.pos + Vector3.Cross(d, Vector3.right));
                it.beacon = Art.Find(it.go.transform, "Beacon");
                var wt = Art.Find(it.go.transform, "Wreck");
                World.I.AddSolid(it.pos, 3.2f, 5, it, false);
                var bp = it.beacon ? it.beacon.position : it.pos;
                var item = it;
                it.use = World.I.AddUse(bp, 3, () => S.wrecks[item.index] ? null : "Hold [USE] to survey the " + Content.WreckLore[item.index].name, () => Survey(item), it, 2);
                it.use.hold = () => true;
                it.use.holdTime = 2.5f;
                wrecks.Add(it);
                // clean round it so the float can be reached
                World.I.KeepClean(it.pos, Vector3.ProjectOnPlane(Vector3.forward, d) + Vector3.ProjectOnPlane(Vector3.right, d) * .01f, 3.4f, 3.4f);
            }
            for (int i = 0; i < Content.Balloons; i++)
            {
                var d = Pick(30);
                var it = new Item { index = i, up = d, pos = Planet.Ground(d), seed = (float)r.NextDouble() * 10 };
                it.go = Art.Spawn("Balloons", transform);
                it.go.transform.position = it.pos;
                it.go.transform.rotation = Quaternion.AngleAxis((float)r.NextDouble() * 360, d) * World.Facing(it.pos, it.pos + Vector3.Cross(d, Vector3.right));
                it.balloons = Art.Find(it.go.transform, "Balloons");
                var item = it;
                it.use = World.I.AddUse(it.pos, 2.6f, () => S.balloons[item.index] || item.fly >= 0 ? null : "Hold [USE] to untie the present", () => Untie(item), it, 2);
                it.use.hold = () => true;
                it.use.holdTime = .9f;
                balloons.Add(it);
            }
        }
        public void Restore()
        {
            foreach (var b in balloons)
            {
                b.fly = -1;
                b.go.SetActive(!S.balloons[b.index]);
                if (b.balloons) b.balloons.gameObject.SetActive(true);
            }
            foreach (var w in wrecks)
                if (w.beacon) w.beacon.gameObject.SetActive(!S.wrecks[w.index]);
        }
        void Untie(Item it)
        {
            if (S.balloons[it.index]) return;
            S.balloons[it.index] = true;
            S.Inc("balloons");
            it.fly = 0;
            double cash = Content.BalloonCash(it.index);
            Game.I.Prize(cash, it.pos + it.up * 1.5f);
            Sfx.Play("present");
            Vfx.Confetti(it.pos + it.up * .6f, 40);
            var g = Content.Guest(it.index);
            Ui.Card(it.index, g.name, g.from, g.gift, g.quirk);
            Talk.Event("balloon");
            Game.Dirty();
        }
        void Survey(Item it)
        {
            if (S.wrecks[it.index]) return;
            S.wrecks[it.index] = true;
            S.Inc("wrecks");
            Game.I.Prize(Content.WreckCash(it.index), it.pos + it.up * 3);
            Sfx.Play("survey");
            if (it.beacon)
            {
                Vfx.Sparkle(it.beacon.position + it.up, 30);
                it.beacon.gameObject.SetActive(false);
            }
            var l = Content.WreckLore[it.index];
            Ui.Lore(it.index, l.name, l.lore);
            Talk.Event("wreck");
            Game.Dirty();
        }
        void Update()
        {
            float dt = Time.deltaTime, t = Time.time;
            var cam = Camera.main;
            foreach (var b in balloons)
            {
                if (!b.go.activeSelf || !b.balloons) continue;
                if (b.fly >= 0)
                {
                    // the presents' balloons drift up and away, then the present goes poof
                    b.fly += dt;
                    b.balloons.position += b.up * dt * (1 + b.fly * 2.5f);
                    if (b.fly > .4f && b.fly - dt <= .4f)
                    {
                        var gift = Art.Find(b.go.transform, "Gift");
                        if (gift) gift.gameObject.SetActive(false);
                        Vfx.Puff(b.pos, b.up, 10);
                    }
                    if (b.fly > 6)
                    {
                        Vfx.Pop(b.balloons.position, Vfx.Party[b.index % Vfx.Party.Length]);
                        Sfx.Play("pop", .5f, .1f, b.balloons.position);
                        b.go.SetActive(false);
                    }
                    continue;
                }
                if (cam && (cam.transform.position - b.pos).sqrMagnitude > 90 * 90) continue;
                b.balloons.localRotation = Quaternion.Euler(Mathf.Sin(t * .9f + b.seed) * 7, Mathf.Sin(t * .3f + b.seed) * 20, Mathf.Sin(t * 1.1f + b.seed * 2) * 7);
            }
            foreach (var w in wrecks)
                if (w.beacon && w.beacon.gameObject.activeSelf)
                    w.beacon.localScale = Vector3.one * (1 + Mathf.Sin(t * 4 + w.index) * .08f);
        }
        /// The nearest unfound thing, for the compass and map with Party Radar.
        public Item Nearest(Vector3 p, bool wreck)
        {
            Item best = null;
            float bd = float.MaxValue;
            foreach (var it in wreck ? wrecks : balloons)
            {
                if (wreck ? S.wrecks[it.index] : S.balloons[it.index]) continue;
                float d = (it.pos - p).sqrMagnitude;
                if (d < bd)
                {
                    bd = d;
                    best = it;
                }
            }
            return best;
        }
    }
}
