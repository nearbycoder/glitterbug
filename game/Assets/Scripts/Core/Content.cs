using System;
using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    public class ToolDef
    {
        public string id, name, icon, model, desc;
        public double cost;
        public float halfW, halfD, cap, reach; // reach: how far ahead the footprint sits
        public bool build;                     // the Hex Wrench builds instead of sweeping
    }
    public class UpgradeDef
    {
        public string id, name, icon, desc, needs; // needs: a tool, upgrade or flag id that must be owned first
        public int max;
        public double cost, grow;
        public string cat; // "tools", "body", "market", "robots"
        public Func<int, string> effect;
        public double Cost(int lvl) => Math.Round(cost * Math.Pow(grow, lvl) / 5) * 5;
    }
    public class BuildDef
    {
        public string id, name, icon, model, desc, needs;
        public double cost;
        public float power;  // + makes, - uses
        public int store;    // kg it can hold
        public float radius = 2.4f;
    }
    public class VehicleDef
    {
        public string id, name, icon, model, desc;
        public double cost;
        public float speed, halfW, halfD, cap, reach, turn;
        public bool hover;
    }
    public class Achievement
    {
        public string id, name, desc, icon;
        public Func<State, double> value;
        public double goal;
        public double reward;
    }
    public enum Goods { Glitter, Sequins, Gems }

    /// Every price, stat and name in the game, in one place.
    public static class Content
    {
        // ---------------- money ----------------
        public const double PricePerKg = 1;
        public static readonly double[] GoodsMult = { 1, 3, 7 };
        public static readonly string[] GoodsName = { "glitter", "sequins", "disco gems" };
        public static readonly double[] Bounty = { 4, 6, 9, 12, 16, 21, 27 };

        // ---------------- tools: slots 1-8 ----------------
        public static readonly List<ToolDef> Tools = new List<ToolDef> {
            new ToolDef { id = "toothbrush", name = "Toothbrush", icon = "tooth", model = "Toothbrush", cost = 0, halfW = .17f, halfD = .14f, cap = 3, reach = .85f,
                          desc = "TidyCorp-issue. Small, sincere, and somehow regulation." },
            new ToolDef { id = "scrubber", name = "Scrub Brush", icon = "paint-brush-broad", model = "Scrubber", cost = 18, halfW = .25f, halfD = .16f, cap = 6, reach = .95f,
                          desc = "A palm brush with real opinions about grout." },
            new ToolDef { id = "handbroom", name = "Hand Broom", icon = "broom", model = "HandBroom", cost = 95, halfW = .34f, halfD = .18f, cap = 12, reach = 1.05f,
                          desc = "Short handle, big feelings. Twice the swish." },
            new ToolDef { id = "pushbroom", name = "Push Broom", icon = "broom", model = "PushBroom", cost = 400, halfW = .5f, halfD = .2f, cap = 26, reach = 1.15f,
                          desc = "The classic. Sweeps a lane as wide as a hallway." },
            new ToolDef { id = "widebroom", name = "Wide Broom", icon = "arrows-out-line-horizontal", model = "WideBroom", cost = 1600, halfW = .75f, halfD = .22f, cap = 55, reach = 1.2f,
                          desc = "Three heads, one handle, zero hesitation." },
            new ToolDef { id = "megabroom", name = "Mega Broom", icon = "sparkle", model = "MegaBroom", cost = 3500, halfW = 1.05f, halfD = .25f, cap = 110, reach = 1.3f,
                          desc = "Bristles of spun candy floss. Leaves a polish." },
            new ToolDef { id = "vac", name = "Glitter Vac", icon = "wind", model = "GlitterVac", cost = 12000, halfW = 1.3f, halfD = 1.1f, cap = 400, reach = 1.4f,
                          desc = "Pulls glitter in from metres away. Hold it like you mean it." },
            new ToolDef { id = "wrench", name = "Hex Wrench", icon = "wrench", model = "HexWrench", cost = 250, build = true,
                          desc = "Builds on clean plots. Machines on neighbouring plots join up by themselves." },
        };
        public static ToolDef Tool(string id) => Tools.Find(t => t.id == id);

        // ---------------- upgrades (the Supply Locker) ----------------
        static string Pct(int l, float per) => $"+{Mathf.RoundToInt(l * per * 100)}%";
        public static readonly List<UpgradeDef> Upgrades = new List<UpgradeDef> {
            new UpgradeDef { id = "rack", cat = "body", name = "Jar Rack", icon = "stack", max = 7, cost = 15, grow = 2.4,
                             desc = "Carry one more jar on your back.", effect = l => $"{1 + l} jar{(l == 0 ? "" : "s")}" },
            new UpgradeDef { id = "bins", cat = "tools", name = "Bigger Bins", icon = "tray-arrow-down", max = 9, cost = 30, grow = 2.0,
                             desc = "Every tool holds more before it needs packing.", effect = l => Pct(l, .3f) },
            new UpgradeDef { id = "width", cat = "tools", name = "Fluffier Bristles", icon = "arrows-horizontal", max = 6, cost = 60, grow = 2.3, needs = "scrubber",
                             desc = "Every tool sweeps a wider lane.", effect = l => Pct(l, .14f) },
            new UpgradeDef { id = "boots", cat = "body", name = "Moon Boots", icon = "sneaker-move", max = 6, cost = 45, grow = 2.2,
                             desc = "Walk and run faster.", effect = l => Pct(l, .08f) },
            new UpgradeDef { id = "spring", cat = "body", name = "Spring Heels", icon = "arrow-fat-line-up", max = 4, cost = 120, grow = 2.6,
                             desc = "Jump higher. Pompom's gravity is already on your side.", effect = l => Pct(l, .2f) },
            new UpgradeDef { id = "jet", cat = "body", name = "Bubble Jetpack", icon = "rocket-launch", max = 1, cost = 2400, grow = 1, needs = "spring",
                             desc = "Hold Jump in the air to fly. Refills on the ground.", effect = l => l > 0 ? "Owned" : "" },
            new UpgradeDef { id = "fuel", cat = "body", name = "Bigger Bubbles", icon = "gas-can", max = 4, cost = 3000, grow = 2.4, needs = "jet",
                             desc = "Longer flights.", effect = l => Pct(l, .45f) },
            new UpgradeDef { id = "arm", cat = "body", name = "Throwing Arm", icon = "baseball", max = 3, cost = 160, grow = 3,
                             desc = "Throw jars farther. A Swish! pays 10% extra.", effect = l => Pct(l, .35f) },
            new UpgradeDef { id = "market", cat = "market", name = "Party Market", icon = "trend-up", max = 8, cost = 220, grow = 1.8,
                             desc = "The Party Planet pays more for every kilogram.", effect = l => Pct(l, .05f) },
            new UpgradeDef { id = "bounty", cat = "market", name = "Plot Bounty", icon = "flower", max = 6, cost = 140, grow = 2.4,
                             desc = "More cash for every plot you finish.", effect = l => "$" + Content.Bounty[l] },
            new UpgradeDef { id = "autopack", cat = "tools", name = "Auto-Pack", icon = "package", max = 1, cost = 700, grow = 1, needs = "rack",
                             desc = "Full tools pack themselves into a jar.", effect = l => l > 0 ? "Owned" : "" },
            new UpgradeDef { id = "magnet", cat = "tools", name = "Cannon Magnet", icon = "magnet", max = 1, cost = 1800, grow = 1, needs = "autopack",
                             desc = "Walk near any cannon and your jars fly in by themselves.", effect = l => l > 0 ? "Owned" : "" },
            new UpgradeDef { id = "radar", cat = "market", name = "Party Radar", icon = "target", max = 1, cost = 3500, grow = 1, needs = "wrench",
                             desc = "Lost balloons and party wrecks show on your compass and map.", effect = l => l > 0 ? "Owned" : "" },
            new UpgradeDef { id = "bunturbo", cat = "robots", name = "Bunbot Turbo", icon = "rabbit", max = 4, cost = 1500, grow = 2.6, needs = "b:hutch",
                             desc = "Bunbots hop faster and hold more.", effect = l => Pct(l, .3f) },
            new UpgradeDef { id = "bugwings", cat = "robots", name = "Bug Wings", icon = "butterfly", max = 4, cost = 25000, grow = 2.4, needs = "b:hive",
                             desc = "Glitterbugs fly and sweep faster.", effect = l => Pct(l, .3f) },
            new UpgradeDef { id = "bugbrood", cat = "robots", name = "Bigger Broods", icon = "bug", max = 3, cost = 45000, grow = 2.5, needs = "b:hive",
                             desc = "Each Bug Hive keeps one more Glitterbug.", effect = l => $"{2 + l} per hive" },
            new UpgradeDef { id = "refine", cat = "robots", name = "Faster Refining", icon = "gear-six", max = 4, cost = 9000, grow = 2.5, needs = "b:sifter",
                             desc = "Sifters and Fusers work faster.", effect = l => Pct(l, .35f) },
            new UpgradeDef { id = "petals", cat = "robots", name = "Brighter Petals", icon = "sun", max = 3, cost = 6000, grow = 2.5, needs = "b:sunflower",
                             desc = "Sunflowers make more power.", effect = l => Pct(l, .4f) },
        };
        public static UpgradeDef Upgrade(string id) => Upgrades.Find(u => u.id == id);

        // ---------------- buildings (the Hex Wrench) ----------------
        public static readonly List<BuildDef> Buildings = new List<BuildDef> {
            new BuildDef { id = "hutch", name = "Bunbot Hutch", icon = "rabbit", model = "Hutch", cost = 250, store = 60,
                           desc = "Home to one Bunbot, who cleans the plots up to three rings round it: build it beside the glitter. Collect its jar, or link a Launch Pad." },
            new BuildDef { id = "pad", name = "Launch Pad", icon = "rocket", model = "LaunchPad", cost = 400, store = 200,
                           desc = "Fires its network's glitter, sequins and gems to the Party Planet every few seconds." },
            new BuildDef { id = "sunflower", name = "Sunflower", icon = "sun", model = "Sunflower", cost = 600, power = 3, needs = "b:pad",
                           desc = "Solar petals that follow the sun. Powers machines in its network by day." },
            new BuildDef { id = "bulb", name = "Bulb", icon = "lightbulb", model = "Bulb", cost = 600, power = 0, needs = "b:sunflower",
                           desc = "Stores spare daylight and lets it out at night." },
            new BuildDef { id = "sifter", name = "Sifter", icon = "funnel", model = "Sifter", cost = 2500, power = -2, store = 80, needs = "b:sunflower",
                           desc = "Sifts glitter into sequins, worth three times as much. Needs power." },
            new BuildDef { id = "fuser", name = "Fuser", icon = "diamond", model = "Fuser", cost = 14000, power = -4, store = 80, needs = "b:sifter",
                           desc = "Fuses glitter and sequins into disco gems, worth seven times as much. Needs power." },
            new BuildDef { id = "catcher", name = "Catcher", icon = "basket", model = "Catcher", cost = 1000, store = 150, needs = "b:pad",
                           desc = "A big friendly cup. Glitterbugs lob their jars into the nearest one, and so can you." },
            new BuildDef { id = "hive", name = "Bug Hive", icon = "bug", model = "Hive", cost = 22000, store = 0, needs = "b:catcher",
                           desc = "Home to two Glitterbugs, who fly out to the nearest dirty plot, clean it, and lob the jar to a Catcher." },
            new BuildDef { id = "garage", name = "Garage", icon = "garage", model = "Garage", cost = 2000, store = 0, radius = 3.2f, needs = "b:hutch",
                           desc = "Buy and summon ride-on cleaners." },
        };
        public static BuildDef Building(string id) => Buildings.Find(b => b.id == id);

        // ---------------- vehicles (the Garage) ----------------
        public static readonly List<VehicleDef> Vehicles = new List<VehicleDef> {
            new VehicleDef { id = "scooter", name = "Puff Scooter", icon = "scooter", model = "Scooter", cost = 3500, speed = 9, halfW = .75f, halfD = .3f, cap = 150, reach = 1.3f, turn = 110,
                             desc = "A ride-on sweeper with a fluffy roller. Zippy." },
            new VehicleDef { id = "hoover", name = "Hoovercraft", icon = "wind", model = "Hoover", cost = 30000, speed = 11, halfW = 1.25f, halfD = .45f, cap = 600, reach = 1.9f, turn = 95, hover = true,
                             desc = "Floats on a cushion of air and sucks up a wide lane." },
            new VehicleDef { id = "bertha", name = "Big Bertha", icon = "truck", model = "Bertha", cost = 100000, speed = 10, halfW = 2.1f, halfD = .5f, cap = 3000, reach = 3.1f, turn = 60,
                             desc = "Six wheels, one mission. Cleans a plot in two passes." },
        };
        public static VehicleDef Vehicle(string id) => Vehicles.Find(v => v.id == id);

        // ---------------- stations ----------------
        public static readonly double[] StationCost = { 0, 1500, 8000, 30000 };

        // ---------------- achievements ----------------
        public static readonly List<Achievement> Achievements = new List<Achievement> {
            A("first", "First Sparkle", "Finish your first plot.", "flower", s => s.Get("plots_me"), 1, 10),
            A("ten", "Tidy Ten", "Finish 10 plots yourself.", "flower-lotus", s => s.Get("plots_me"), 10, 60),
            A("hundred", "Hundred Club", "Finish 100 plots yourself.", "flower-tulip", s => s.Get("plots_me"), 100, 800),
            A("swish", "Swish!", "Throw a jar straight into a cannon.", "basketball", s => s.Get("swish"), 1, 25),
            A("swish25", "Nothing But Cannon", "Land 25 swishes.", "basketball", s => s.Get("swish"), 25, 1500),
            A("ton", "One Tonne", "Ship 1,000 kg of glitter.", "scales", s => s.Get("kg"), 1000, 400),
            A("ton10", "Ten Tonnes", "Ship 10,000 kg.", "scales", s => s.Get("kg"), 10000, 4000),
            A("rich", "Party Budget", "Earn $10,000 in total.", "piggy-bank", s => s.earned, 10000, 0),
            A("richer", "Galactic Budget", "Earn $1,000,000 in total.", "bank", s => s.earned, 1e6, 0),
            A("bun", "Some Bunny Loves You", "Build a Bunbot Hutch.", "rabbit", s => s.Built("hutch"), 1, 100),
            A("bun10", "Warren", "Have 10 Bunbots working.", "rabbit", s => s.Built("hutch"), 10, 2500),
            A("bug", "Ladybug, Gentlebug", "Build a Bug Hive.", "bug", s => s.Built("hive"), 1, 900),
            A("bug40", "The Swarm", "Have 40 Glitterbugs flying.", "bug-beetle", s => s.Get("bugs"), 40, 30000),
            A("sequin", "Sequinned", "Make your first sequins.", "funnel", s => s.Get("sequins"), 1, 300),
            A("gem", "Disco Gem", "Fuse your first disco gem.", "diamond", s => s.Get("gems"), 1, 2000),
            A("pad", "Lift Off", "Fire your first Launch Pad.", "rocket", s => s.Get("launches"), 1, 150),
            A("ride", "Joyride", "Drive a vehicle.", "steering-wheel", s => s.Get("drive"), 1, 200),
            A("bertha", "Big Bertha", "Own Big Bertha.", "truck", s => s.Has("v:bertha") ? 1 : 0, 1, 0),
            A("fly", "Bubble Pilot", "Fly for 60 seconds in total.", "rocket-launch", s => s.Get("fly"), 60, 500),
            A("orbit", "Round The World", "Walk 940 m, one lap of Pompom.", "globe-hemisphere-west", s => s.Get("walk"), 940, 300),
            A("balloon", "Pop!", "Untie your first lost balloon bunch.", "balloon", s => s.Get("balloons"), 1, 0),
            A("balloon60", "Half The Bunches", "Untie 60 balloon bunches.", "confetti", s => s.Get("balloons"), 60, 1000),
            A("balloon120", "Every Last Balloon", "Untie all 120 balloon bunches.", "balloon", s => s.Get("balloons"), 120, 3000),
            A("wreck", "Float Inspector", "Survey a party wreck.", "magnifying-glass", s => s.Get("wrecks"), 1, 0),
            A("wreck24", "Every Float", "Survey all 24 party wrecks.", "binoculars", s => s.Get("wrecks"), 24, 4000),
            A("stations", "Frequent Flyer", "Reopen every outlying station.", "map-trifold", s => s.Get("stations"), 3, 5000),
            A("night", "Night Shift", "Clean a plot on the night side.", "moon-stars", s => s.Get("nightplot"), 1, 50),
            A("quarter", "A Quarter Shiny", "Clean 25% of Pompom.", "chart-pie-slice", s => s.Get("pct"), 25, 5000),
            A("half", "Halfway Party", "Clean 50% of Pompom.", "chart-pie", s => s.Get("pct"), 50, 20000),
            A("all", "Mirror Ball", "Clean 100% of Pompom.", "disco-ball", s => s.Get("pct"), 100, 0),
        };
        static Achievement A(string id, string n, string d, string ic, Func<State, double> v, double goal, double reward) =>
            new Achievement { id = id, name = n, desc = d, icon = ic, value = v, goal = goal, reward = reward };

        // ---------------- guest cards (balloon presents) ----------------
        static readonly string[] Title = { "Countess", "Baron", "Doctor", "Captain", "Auntie", "Professor", "Sir", "Dame", "Little", "Grand Duke",
                                           "Sister", "DJ", "Mx.", "Lady", "Uncle", "Chef" };
        static readonly string[] NameA = { "Zib", "Quo", "Flor", "Mim", "Bax", "Tul", "Yop", "Nim", "Vex", "Pell", "Gor", "Lu", "Sprock", "Wim", "Oddo", "Fen" };
        static readonly string[] NameB = { "zab", "bly", "ix", "oodle", "erton", "ki", "wump", "ara", "o", "ifer", "nash", "pip", "elle", "ston" };
        static readonly string[] From = { "Nebula 9", "the Crab Cluster", "Lower Andromeda", "Planet Fondue", "the Kuiper Belt (cheap seats)", "Galaxy Quadrant Q",
                                          "the Moons of Marzipan", "Comet Clarence", "the Big Dipper's Little Dipper", "Saturn's Ring Road", "Asteroid 1138",
                                          "the Pleiades Sisters' house", "Planet Polka", "the Dog Star", "Orion's Other Belt", "a quasar, apparently" };
        static readonly string[] Gift = { "a jar of bottled starlight", "a knitted scarf for a black hole", "a cake shaped like a smaller cake", "a kazoo tuned to C-sharp minor",
                                          "seventeen socks, none matching", "a disco ball for a moon", "a comet's autograph", "an inflatable sun (some assembly required)",
                                          "a time-travel watch, always ten minutes slow", "a bottle of zero-gravity lemonade", "a gift card for a shop that closed in 1977",
                                          "a framed photo of themselves", "the left half of a piano", "a meteorite, still warm", "a puppy made of nebula (ethically sourced)",
                                          "a hat with a smaller party inside it", "a fruitcake older than the Sun", "a mixtape titled 'BANGERS (do not play)'" };
        static readonly string[] Quirk = { "Danced for nine hours straight, then apologised to the dance floor.",
                                           "Claims to have invented the conga line. Did not.",
                                           "Arrived fashionably late by about four thousand years.",
                                           "Spent the whole party guarding the snacks from nobody.",
                                           "Brought a plus-one, who was also a plus-one.",
                                           "Won the limbo contest by being a gas.",
                                           "Requested the same song 212 times. It was the birthday song.",
                                           "Left early to 'feed the quasar'. Nobody asked.",
                                           "Did a speech. Nobody knows what about. Everybody cried.",
                                           "Was the life of the party until the party ran out of life.",
                                           "Brought confetti. So much confetti. You have met their confetti.",
                                           "Insists the glitter was already there when they arrived." };
        /// The guest whose present was tied to balloon bunch i. Generated, but the same every game.
        public static (string name, string from, string gift, string quirk) Guest(int i)
        {
            var r = new System.Random(i * 7919 + 13);
            string n = Title[r.Next(Title.Length)] + " " + NameA[r.Next(NameA.Length)] + NameB[r.Next(NameB.Length)];
            return (n, From[r.Next(From.Length)], Gift[r.Next(Gift.Length)], Quirk[r.Next(Quirk.Length)]);
        }
        public const int Balloons = 120, Wrecks = 24;
        public static double BalloonCash(int i) => 20 + i % 7 * 5;
        public static double WreckCash(int i) => 100 + i * 25;

        // ---------------- party wrecks (lore) ----------------
        public static readonly (string name, string lore)[] WreckLore = {
            ("The Big Bang's Bouncy Castle", "Inflated once, 13.8 billion years ago, and still slowly going down. The sign says SHOES OFF, PLEASE."),
            ("Andromeda's Conga Wagon", "Built for a conga line that circled the galaxy twice. Somebody took the corner at Pompom too fast."),
            ("The Black Hole's Snack Table", "Every snack that has ever gone missing ends up here. There are 400 trillion cheese puffs inside."),
            ("Comet Clarence's Party Bus", "Clarence drove the late shift. Clarence also drank the late shift. Clarence is fine; the bus is not."),
            ("Saturn's Ring Toss", "Saturn brought its own rings to the ring toss. This was considered cheating, and the stall was overturned in protest."),
            ("The Sun's Birthday Cake Float", "Candles: 4.6 billion. Fire safety officers present: zero. The icing is still warm."),
            ("Neptune's Foam Machine", "Set to 'a reasonable amount' and left alone for one minute. That was the last reasonable amount."),
            ("The Milky Way's Milkshake Bar", "Served one flavour: galaxy. Customers reported it tasted 'mostly of space'."),
            ("Orion's DJ Booth", "Orion played one long track for six hours. It was the sound of his own belt buckle. It went off."),
            ("The Pleiades' Karaoke Stage", "Seven sisters, one microphone. The fight that followed formed three new nebulae."),
            ("Quasar Quentin's Light Show", "Brightest thing in the universe for one night. Pompom's sheep still see spots. Pompom does not have sheep."),
            ("The Kuiper Belt Buffet", "Mostly ice. Partly cubes. The 'cocktail sausages' were frozen comets in a trench coat."),
            ("Halley's Merry-Go-Round", "Comes round every 76 years. Nobody has managed to get off yet."),
            ("The Asteroid Belt Bumper Cars", "No rules, no brakes, no insurance. Ten out of ten, would bump again."),
            ("Mercury's Hot Tub", "Set to 430 degrees. Mercury says it's 'just how he likes it'. Nobody else got in."),
            ("The Dark Matter Dance Floor", "Nobody could see it, so nobody knew where to dance. Everyone danced anyway. It was beautiful."),
            ("Pluto's Very Small Float", "Pluto wasn't invited. Pluto came anyway. Pluto had the best float there. Be like Pluto."),
            ("The Nebula Bubble Machine", "Made bubbles that became stars. One of them is your sun. You're welcome, says the machine."),
            ("Jupiter's Inflatable Moon", "It has 95 real moons, but brought an inflatable one 'just in case'. In case of what, nobody knows."),
            ("The Supernova Piñata", "Hit once. Exploded with the force of a billion suns. Contained mostly sweets."),
            ("Venus's Glitter Cannon", "The source of roughly 31% of all glitter on Pompom. Venus has been asked to leave. Venus has not left."),
            ("The Great Attractor's Photo Booth", "Pulls every guest towards it for a picture. There are 40 billion photos. All of them blurry."),
            ("Uranus's Tilted Tea Party", "Everything is on its side. The tea poured sideways for the whole party. Nobody mentioned it, out of politeness."),
            ("The Universe's Own Birthday Throne", "Where the birthday universe sat to open presents. Under the cushion: a note. 'Same time next eon?'"),
        };
    }
}
