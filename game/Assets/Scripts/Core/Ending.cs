using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// 100%: Pompom turns into a mirror ball, the Party Planet sees it shine, and the whole galaxy comes back for the party.
    /// Then the credits, and Encore: play on, or start a new shift on a freshly glittered Pompom for more pay.
    public class Ending : MonoBehaviour
    {
        public static Ending I;
        public static bool Playing;
        readonly List<Transform> ships = new List<Transform>();
        void Awake() => I = this;
        public static void Begin()
        {
            if (Playing || !I) return;
            Game.I.S.ended = true;
            Game.I.Save();
            I.StartCoroutine(I.Run());
        }
        IEnumerator Run()
        {
            Playing = true;
            Talk.Event("full_planet");
            yield return new WaitForSeconds(4);
            Map.I.Cinematic = true;
            Map.I.dist = 380;
            Map.I.Open();
            Sfx.Music = "finale";
            // the planet polishes itself into a mirror ball
            for (float t = 0; t < 1; t += Time.deltaTime / 5)
            {
                Sky.I.mirror = Mathf.SmoothStep(0, 1, t);
                yield return null;
            }
            Sky.I.mirror = 1;
            Game.Big("POMPOM IS SPARKLING", "The Party Planet can see it from here");
            Sfx.Play("fanfare");
            // the Party Planet lights up, and the guests arrive
            for (float t = 0; t < 1; t += Time.deltaTime / 3)
            {
                Sky.I.partyGlow = t;
                yield return null;
            }
            for (int i = 0; i < 24; i++)
            {
                var g = Art.Spawn("PartyShip_" + (i % 3 + 1), transform);
                // lit from within so they read as bright party lanterns against space, even on the night side
                var mpb = new MaterialPropertyBlock();
                mpb.SetVector("_Glow", new Vector4(.13f, .11f, .15f, 0));
                foreach (var r in g.GetComponentsInChildren<Renderer>()) r.SetPropertyBlock(mpb);
                ships.Add(g.transform);
            }
            float tt = 0;
            while (tt < 22)
            {
                tt += Time.deltaTime;
                for (int i = 0; i < ships.Count; i++)
                {
                    // each ship swoops in from the Party Planet's direction and settles into a ring round Pompom
                    float k = Mathf.Clamp01((tt - i * .25f) / 6);
                    var orbitAxis = Quaternion.AngleAxis(i * 47, Vector3.up) * Vector3.right;
                    var start = Sky.PartyDir * 1200 + Random.insideUnitSphere * 5;
                    var ring = Quaternion.AngleAxis(tt * 9 + i * 15, orbitAxis) * Vector3.Cross(orbitAxis, Vector3.up + Vector3.forward * .3f).normalized * (190 + i % 5 * 18);
                    var p = Vector3.Lerp(start, ring, Mathf.SmoothStep(0, 1, k));
                    var prev = ships[i].position;
                    ships[i].position = p;
                    if ((p - prev).sqrMagnitude > 1e-4f) ships[i].rotation = Quaternion.LookRotation(p - prev, p.normalized);
                    ships[i].localScale = Vector3.one * 3.4f;
                }
                if (Random.value < Time.deltaTime * 6)
                {
                    var at = Random.onUnitSphere * (Planet.R + 40 + Random.value * 60);
                    Vfx.Firework(at, 5);
                    Sfx.Play("firework", .5f, .2f);
                }
                yield return null;
            }
            Ui.I.Open("credits");
            Playing = false;
        }
        /// After the credits: carry on with the shiny planet.
        public void PlayOn()
        {
            foreach (var s in ships) Destroy(s.gameObject);
            ships.Clear();
            Map.I.Cinematic = false;
            Map.I.Close();
            Sfx.Music = "game";
            Sky.I.mirror = 0;
            Sky.I.partyGlow = .4f;
        }
        /// Encore: a fresh coat of glitter, everything bought is reset, and every sale pays 50% more per encore.
        public void Encore()
        {
            PlayOn();
            var old = Game.I.S;
            var s = new State {
                encore = old.encore + 1, balloons = old.balloons, wrecks = old.wrecks, done = old.done, seen = new List<string>(),
                statK = old.statK, statV = old.statV
            };
            foreach (var j in Talk.Jobs)
                if (j.id != "all") s.seen.Add("job_" + j.id);
            s.Set("pct", 0);
            Game.I.S = s;
            Glitter.I.ResetAll();
            World.I.ResetStations();
            Game.I.Restore();
            Game.I.Save();
            Game.Big("ENCORE", $"A fresh coat of glitter. Everything pays {1 + .5 * s.encore:0.#}x");
        }
    }
}
