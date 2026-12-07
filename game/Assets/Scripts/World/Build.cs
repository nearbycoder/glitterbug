using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// The Hex Wrench: aim at a clean plot, see a glowing hex and a ghost of the building, click to build.
    /// [SIG] opens the build menu to choose what to build.
    public class Build : MonoBehaviour
    {
        public static Build I;
        public int choice;        // index into Content.Buildings
        public bool Menu => Ui.I && Ui.I.screen == "build";
        public int aimPlot = -1;
        public string why;        // why the aimed plot can't be built on
        MeshFilter hexF;
        MeshRenderer hexR;
        GameObject ghost;
        string ghostId;
        Material okMat, badMat;
        static State S => Game.I.S;
        public BuildDef Def => Content.Buildings[choice];

        void Awake() => I = this;
        void Start()
        {
            var go = new GameObject("BuildHex");
            go.transform.SetParent(transform, false);
            hexF = go.AddComponent<MeshFilter>();
            hexR = go.AddComponent<MeshRenderer>();
            okMat = new Material(Art.I.fx);
            okMat.SetColor("_Color", new Color(.5f, 1.6f, 1.2f, 1));
            badMat = new Material(Art.I.fx);
            badMat.SetColor("_Color", new Color(1.8f, .45f, .6f, 1));
            hexF.sharedMesh = new Mesh();
            hexR.enabled = false;
        }
        /// A glowing hexagon ring hugging the ground round a plot.
        void HexMesh(int plot)
        {
            var P = Planet.I;
            var m = hexF.sharedMesh;
            m.Clear();
            var c = P.corner[plot];
            var v = new List<Vector3>();
            var col = new List<Color>();
            var tri = new List<int>();
            int sides = c.Length;
            const int Sub = 6;
            for (int k = 0; k < sides; k++)
                for (int s = 0; s < Sub; s++)
                {
                    var d = Vector3.Lerp(c[k], c[(k + 1) % sides], s / (float)Sub).normalized;
                    var inner = Vector3.Lerp(d, P.dir[plot], .1f).normalized;
                    v.Add(d * (Planet.Radius(d) + .12f));
                    v.Add(inner * (Planet.Radius(inner) + .12f));
                    col.Add(new Color(1, 1, 1, 1));
                    col.Add(new Color(1, 1, 1, 0));
                }
            int n = sides * Sub;
            for (int i = 0; i < n; i++)
            {
                int a = i * 2, b = (i + 1) % n * 2;
                tri.AddRange(new[] { a, b, a + 1, b, b + 1, a + 1 });
            }
            m.SetVertices(v);
            m.SetColors(col);
            m.SetTriangles(tri, 0);
            m.RecalculateNormals();
            m.RecalculateBounds();
        }
        int lastHex = -1;
        void Update()
        {
            bool on = Game.I && Game.I.playing && Tools.I && Tools.I.Def.build && !Player.I.Driving && !Player.Frozen;
            if (!on)
            {
                hexR.enabled = false;
                if (ghost) ghost.SetActive(false);
                aimPlot = -1;
                return;
            }
            if (In.AltDown) Ui.I.Open("build");
            aimPlot = Aim(out var hit);
            why = null;
            if (aimPlot < 0)
            {
                hexR.enabled = false;
                if (ghost) ghost.SetActive(false);
                return;
            }
            var b = Net.I.At(aimPlot);
            if (b != null) why = "pick";
            else if (!Net.I.Free(aimPlot)) why = "Too close to a station";
            else if (!Glitter.I.clean[aimPlot]) why = "Clean this plot first";
            else if (!S.Met(Def.needs)) why = "Locked";
            else if (S.money < Def.cost) why = "Need " + Num.Money(Def.cost);
            if (aimPlot != lastHex)
            {
                HexMesh(aimPlot);
                lastHex = aimPlot;
            }
            hexR.enabled = true;
            hexR.sharedMaterial = why == null ? okMat : badMat;
            // the ghost
            if (ghostId != Def.id)
            {
                if (ghost) Destroy(ghost);
                ghost = Art.Spawn(Def.model, transform);
                foreach (var r in ghost.GetComponentsInChildren<Renderer>())
                {
                    var mats = r.sharedMaterials;
                    for (int i = 0; i < mats.Length; i++) mats[i] = Art.I.glass;
                    r.sharedMaterials = mats;
                    r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                }
                ghostId = Def.id;
            }
            ghost.SetActive(b == null);
            if (b == null)
            {
                var d = Planet.I.dir[aimPlot];
                var p = Planet.Ground(d);
                ghost.transform.position = p + d * (.35f + Mathf.Sin(Time.time * 3) * .06f);
                var st = World.I.NearestStation(p, false);
                ghost.transform.rotation = World.Facing(p, st.cannon.position);
            }
            if (In.FireDown && b == null)
            {
                if (why == null)
                {
                    Game.I.Spend(Def.cost);
                    Net.I.Place(Def.id, aimPlot);
                    Sfx.Play("build");
                    Player.I.Shake(.15f);
                    S.Inc("built");
                    Talk.Event("built_" + Def.id);
                }
                else
                {
                    Sfx.Play("nope");
                    if (why == "Locked") Game.Say($"The {Def.name} needs a {LockName(Def.needs)} first.", 3, "point");
                }
            }
        }
        public static string LockName(string need)
        {
            if (string.IsNullOrEmpty(need)) return "";
            if (need.StartsWith("b:")) return Content.Building(need.Substring(2)).name;
            var u = Content.Upgrade(need);
            if (u != null) return u.name;
            var t = Content.Tool(need);
            return t != null ? t.name : need;
        }
        /// The plot under the crosshair, up to 24 m away.
        public static int Aim(out Vector3 hit)
        {
            var r = Player.I.Aim;
            hit = Vector3.zero;
            for (float t = .5f; t < 24; t += .25f)
            {
                var p = r.GetPoint(t);
                float g = Planet.Radius(p.normalized);
                if (p.magnitude <= g)
                {
                    hit = p;
                    return Planet.I.PlotAt(p);
                }
            }
            return -1;
        }
    }
}
