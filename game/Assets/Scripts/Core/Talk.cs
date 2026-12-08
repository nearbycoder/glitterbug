using System;
using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// M.O.P., your supervisor: the jobs list (one "next job" at a time), and everything M.O.P. says. M.O.P. also floats round
    /// Base in person, turning to look at you and pulling faces as it talks.
    [DefaultExecutionOrder(-5)]
    public class Talk : MonoBehaviour
    {
        public static Talk I;
        public class Job
        {
            public string id, text, icon;
            public Func<State, double> have;
            public double goal;
            public string[] start, done;
        }
        static State S => Game.I.S;
        static (string mood, string text) L(string mood, string text) => (mood, text);

        // ---------------- the jobs ----------------
        public static readonly List<Job> Jobs = new List<Job> {
            J("sweep", "Sweep up 2 kg of glitter", "broom", s => s.Get("swept"), 2,
              new[] { "Welcome to Pompom, Technician! I'm M.O.P., your supervisor. The universe had its birthday party here, and now look at it.",
                      "Hold [FIRE] to sweep. Your TidyCorp-issue toothbrush is small, but it believes in you." },
              new[] { "Lovely work. Look at that clean stripe. Beautiful." }),
            J("pack", "Pack your toothbrush into a jar", "package", s => s.Get("packed"), 1,
              new[] { "Your toothbrush is not a bucket. Press [SIG] to pack its glitter into a jar on your back." }, null),
            J("fire", "Fire your jar from the Glitter Cannon", "rocket", s => s.Get("shots") + s.Get("swish"), 1,
              new[] { "Now take it to the Glitter Cannon and press [USE]. Or throw it in with [THROW] for a little bonus. Ka-pow!" },
              new[] { "Straight to the Party Planet! They pay by the kilo, you know. Some of it even reaches you." }),
            J("upgrade", "Buy something at the Supply Locker", "shopping-bag", s => s.Get("upgrades"), 1,
              new[] { "The Supply Locker is by the cannon. Spend your pay on better gear. TidyCorp encourages spending." },
              new[] { "Ooh, new gear smell." }),
            J("plot", "Finish a whole plot", "flower", s => s.Get("plots_me"), 1,
              new[] { "See the hexagons? Each plot is about sixteen kilos. Clean one completely and it blooms, and you get a bounty." },
              new[] { "It BLOOMED! Every clean plot pays a bounty. Ten thousand two hundred and forty-one to go!" }),
            J("scrubber", "Buy the Scrub Brush", "paint-brush-broad", s => s.Has("scrubber") ? 1 : 0, 1,
              new[] { "Every tool has its own bin. When one's full, switch to another and keep sweeping. Get the Scrub Brush." }, null),
            J("rack", "Upgrade your Jar Rack", "stack", s => s.Lvl("rack"), 1,
              new[] { "One jar at a time? Amateur hour. Upgrade your Jar Rack and carry more per trip." }, null),
            J("plots10", "Finish 10 plots", "flower-lotus", s => s.Get("plots_me"), 10,
              new[] { "Ten clean plots, please. A garden is just a lot of plots that stopped arguing." },
              new[] { "Ten! Look at all those flowers. The board will hear of this. Probably." }),
            J("wrench", "Buy the Hex Wrench", "wrench", s => s.Has("wrench") ? 1 : 0, 1,
              new[] { "You can't sweep a whole planet by hand. Buy the Hex Wrench, and you can build on clean plots." }, null),
            J("hutch", "Build a Bunbot Hutch on a clean plot", "rabbit", s => s.Get("ever_hutch"), 1,
              new[] { "Equip the wrench, press [SIG] to choose, then [FIRE] on a clean plot. A Bunbot cleans the plots around its hutch." },
              new[] { "A Bunbot! They're hard-working, loyal, and only mildly sentient. Collect its glitter from the hutch with [USE]." }),
            J("pad", "Build a Launch Pad next to the hutch", "rocket", s => s.Get("ever_pad"), 1,
              new[] { "Buildings on neighbouring plots link up. Put a Launch Pad beside the hutch and it will sell the glitter for you." },
              new[] { "Liftoff! Now that network pays you while you sleep. Not that you sleep. TidyCorp doesn't allow it." }),
            J("station", "Repair the West, South or East station", "map-trifold", s => s.Get("stations"), 1,
              new[] { "Pompom has three more stations. Repair one and you get a cannon and a teleporter out there. Check the map with [MAP]." },
              new[] { "Teleporter online! Step on any open pad to zip between stations." }),
            J("garage", "Build a Garage and buy the Puff Scooter", "garage", s => s.Has("v:scooter") ? 1 : 0, 1,
              new[] { "Time for wheels. Build a Garage, then buy the Puff Scooter. It sweeps a lane as wide as a sofa." },
              new[] { "Vroom! Drive it with [MOVE], sweep with [FIRE], and empty it at any cannon." }),
            J("sifter", "Power a Sifter with Sunflowers", "funnel", s => s.Get("sequins"), 1,
              new[] { "Raw glitter is cheap. Sequins are worth triple. Build a Sifter in a network with a Sunflower and a Launch Pad." },
              new[] { "Sequins! Shiny AND profitable. My two favourite things." }),
            J("hive", "Build a Catcher and a Bug Hive", "bug", s => s.Get("ever_hive"), 1,
              new[] { "Now for the good stuff. Glitterbugs fly to dirty plots by themselves and lob their jars into the nearest Catcher." },
              new[] { "Look at them go! Build more hives further out. They'll do the rest." }),
            J("quarter", "Clean 25% of Pompom", "chart-pie-slice", s => s.Get("pct"), 25,
              new[] { "A quarter of the planet, Technician. Then half. Then all of it. Chop chop!" },
              new[] { "A quarter shiny! The Party Planet has noticed. They sent a fruit basket. I ate it." }),
            J("fuser", "Make a disco gem in a Fuser", "diamond", s => s.Get("gems"), 1,
              new[] { "A Fuser presses glitter and sequins into disco gems, worth seven times as much. It's very loud. I love it." },
              new[] { "A disco gem! Put that in a frame. Then sell it." }),
            J("half", "Clean 50% of Pompom", "chart-pie", s => s.Get("pct"), 50,
              new[] { "Halfway there! Fill the planet with hives and gems." },
              new[] { "Half a planet! I'm told that's 'a lot'. Keep going!" }),
            J("all", "Clean 100% of Pompom", "disco-ball", s => s.Get("pct"), 100,
              new[] { "Every last plot. Every last speck. Then Pompom will shine like a disco ball, and you will have done it." }, null),
        };
        static Job J(string id, string text, string icon, Func<State, double> have, double goal, string[] start, string[] done) =>
            new Job { id = id, text = text, icon = icon, have = have, goal = goal, start = start, done = done };
        public Job Current
        {
            get {
                foreach (var j in Jobs)
                    if (!S.seen.Contains("job_" + j.id)) return j;
                return null;
            }
        }

        // ---------------- events ----------------
        static readonly Dictionary<string, string[]> Events = new Dictionary<string, string[]> {
            ["station"] = new[] { "Another station back online! TidyCorp thanks you. Mostly me. I thank you." },
            ["balloon"] = new[] { "A present! Party guests always tie their gifts to balloons. Nobody knows why. Keep them coming.",
                                  "Another guest card for the collection! Check them in your Journal.",
                                  "Pop! There are a hundred and twenty bunches out there, apparently." },
            ["wreck"] = new[] { "A party float! These things were driven by the most famous guests in the universe. Badly.",
                                "Another wreck surveyed. Read about it in your Journal. Riveting stuff." },
            ["built_hutch"] = new[] { "A Bunbot hops out! It'll clean the plots near its hutch. Build them at the edge of the glitter." },
            ["bun_dry"] = new[] { "One of your Bunbots has cleaned everything it can reach. Take out the Hex Wrench and [USE] its hutch to pack it up for a full refund, then rebuild it out by the glitter." },
            ["built_sunflower"] = new[] { "Sunflowers follow the sun. They power anything in their network by day." },
            ["built_bulb"] = new[] { "Bulbs store spare daylight for the night. Clever bulbs." },
            ["built_catcher"] = new[] { "A Catcher! Glitterbugs lob their jars into these. So can you, with [THROW]." },
            ["built_garage"] = new[] { "A Garage. Use it with [USE] to buy and summon vehicles." },
            ["night"] = new[] { "Night on Pompom. See how the glitter glows? Pretty. Still needs sweeping." },
            ["full_planet"] = new[] { "You did it. Every plot. Pompom is shining. Oh. Oh my. Look up!" },
        };
        public static void Event(string id)
        {
            if (!I || !Game.I.playing || !Events.TryGetValue(id, out var lines)) return;
            int n = (int)S.Get("ev_" + id);
            if (n >= lines.Length && !id.StartsWith("built")) return;
            if (id.StartsWith("built") && n > 0) return;
            S.Inc("ev_" + id);
            I.Queue(lines[Mathf.Min(n, lines.Length - 1)], id == "full_planet" ? "excited" : "happy");
        }

        // ---------------- speaking ----------------
        readonly Queue<(string text, string mood)> q = new Queue<(string, string)>();
        float wait;
        public void Queue(string t, string mood = "talk") => q.Enqueue((t, mood));
        public bool Busy => q.Count > 0 || wait > 0;

        void Awake() => I = this;
        float jobT, nightT;
        void Update()
        {
            if (!Game.I || !Game.I.playing) return;
            float dt = Time.deltaTime;
            wait -= dt;
            if (wait <= 0 && q.Count > 0 && !In.Menu)
            {
                var (t, mood) = q.Dequeue();
                Game.Say(t, 5, mood);
                wait = Mathf.Max(3.5f, 1.8f + t.Length * .055f);
            }
            jobT -= dt;
            if (jobT <= 0)
            {
                jobT = .5f;
                var j = Current;
                if (j != null)
                {
                    if (!S.seen.Contains("start_" + j.id))
                    {
                        S.seen.Add("start_" + j.id);
                        if (j.start != null)
                            foreach (var l in j.start) Queue(l);
                    }
                    if (j.have(S) >= j.goal)
                    {
                        S.seen.Add("job_" + j.id);
                        if (j.done != null)
                            foreach (var l in j.done) Queue(l, "happy");
                        Sfx.Play("job");
                        Ui.JobDone(j.text);
                        Game.Dirty();
                    }
                }
            }
            // first night
            if (Sky.I && Sky.I.Night > .8f)
            {
                nightT += dt;
                if (nightT > 4) Event("night");
            }
            Mop(dt);
        }

        // ---------------- M.O.P. in person ----------------
        public Transform mop;
        Transform hair, armL, armR, hover;
        Transform[] mouths;
        Vector3 home;
        void Start()
        {
            var b = World.I.stations[0];
            var g = Art.Spawn("Mop", World.I.transform);
            mop = g.transform;
            home = World.Offset(b.dir, 10, 20) ;
            home += home.normalized * 1.6f;
            mop.position = home;
            hair = Art.Find(mop, "Hair");
            armL = Art.Find(mop, "ArmL");
            armR = Art.Find(mop, "ArmR");
            hover = Art.Find(mop, "Hover");
            mouths = new[] { Art.Find(mop, "Mouth_Flat"), Art.Find(mop, "Mouth_Smile"), Art.Find(mop, "Mouth_O"), Art.Find(mop, "Mouth_Grin") };
            World.I.AddSolid(home - home.normalized * 1.6f, .6f, 2.2f, this, false);
            World.I.AddUse(home, 3.2f, () => "[USE] Talk to M.O.P.", Chat, this, 0);
        }
        int chat;
        static readonly string[] Chatter = {
            "Did you know Pompom is the 4,000th most popular party planet? We're on the up.",
            "TidyCorp motto: 'If it sparkles, it's ours.' Legally, that's been challenged.",
            "I used to be a regular mop. Then I applied myself.",
            "Bunbots are cute, but they're also employees. Please don't pet them during work hours.",
            "Throwing jars into the cannon pays ten percent more. Showing off is a valid strategy.",
            "Glitter is forever. That's why we have to keep sweeping.",
            "At night the glitter glows. Easier to find. Harder to sleep.",
            "If you see a balloon, untie the present. Free money and a guest card. What's not to love?",
            "The Party Planet is watching. Wave! No, the other way.",
        };
        void Chat()
        {
            var j = Current;
            Game.Say(j != null && chat % 2 == 0 ? "Your next job: " + j.text.ToLower() + "." : Chatter[chat / 2 % Chatter.Length], 5, chat % 3 == 0 ? "happy" : "talk");
            chat++;
        }
        void Mop(float dt)
        {
            if (!mop) return;
            float t = Time.time;
            var up = home.normalized;
            mop.position = home + up * (Mathf.Sin(t * 1.6f) * .12f);
            var p = Player.I.transform.position;
            var look = (p - mop.position).sqrMagnitude < 30 * 30 ? p : home + Vector3.ProjectOnPlane(Vector3.forward, up);
            var want = World.Facing(mop.position, look) * Quaternion.Euler(0, Mathf.Sin(t * .7f) * 8, 0);
            mop.rotation = Quaternion.Slerp(mop.rotation, want, 1 - Mathf.Exp(-3 * dt));
            if (hair) hair.localRotation = Quaternion.Euler(Mathf.Sin(t * 2.3f) * 6, 0, Mathf.Sin(t * 1.7f) * 6);
            float talk = Voice.Mouth();
            if (armL) armL.localRotation = Quaternion.Euler(0, 0, 20 + Mathf.Sin(t * 2) * 10 + talk * 25);
            if (armR) armR.localRotation = Quaternion.Euler(0, 0, -20 - Mathf.Sin(t * 2.2f) * 10 - talk * 25);
            // pick a mouth: open when talking loud, smile otherwise
            int m = talk > .55f ? 2 : talk > .2f ? 3 : 1;
            for (int i = 0; i < mouths.Length; i++)
                if (mouths[i]) mouths[i].gameObject.SetActive(i == m);
        }
    }
}
