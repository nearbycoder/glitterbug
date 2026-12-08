using UnityEngine;

namespace GB
{
    /// The tool in your hands and the arms holding it. The hands keep fixed spots in the camera's view, so the arms never
    /// stretch: brooms slide through the hand to rest their heads on the ground ahead, short tools scrub towards it, and
    /// short tools crouch you down while you sweep.
    [DefaultExecutionOrder(60)]
    public class ViewModel : MonoBehaviour
    {
        public static ViewModel I;
        GameObject arms, tool, jar;
        Transform armR, armL, head, gripL, upperR, upperL;
        int shown = -1;
        float swing, swap = 1, lift, crouch, lastSweep = -9, work;
        Vector3 headLocal, gripLLocal;
        MaterialPropertyBlock vm;
        public float Crouch => crouch;
        /// How far the right hand is from its elbow this frame (for tests: it should hardly change).
        public static float ArmLen, ArmLenL;
        const float ArmScale = .82f; // the arms read too chunky at full size up against the lens

        void Awake() => I = this;
        void Start()
        {
            vm = new MaterialPropertyBlock();
            vm.SetFloat("_VM", 1);
            arms = Art.Spawn("Arms", transform);
            armR = Art.Find(arms.transform, "ArmR");
            armL = Art.Find(arms.transform, "ArmL");
            if (armR) { armR.SetParent(transform, true); armR.localScale *= ArmScale; }
            if (armL) { armL.SetParent(transform, true); armL.localScale *= ArmScale; }
            Prep(armR ? armR.gameObject : null);
            Prep(armL ? armL.gameObject : null);
            upperR = Upper(armR);
            upperL = Upper(armL);
            jar = Art.Spawn("Jar", transform);
            Prep(jar);
            jar.SetActive(false);
            Tools.Switched += _ => swap = 0;
        }
        /// The arm model is just a forearm. A plain sleeve tube carries on from its end to a point off the bottom of the screen,
        /// so the arm never ends in mid-air when the hand reaches out to the ground.
        Transform Upper(Transform arm)
        {
            if (!arm) return null;
            Material suit = null;
            foreach (var r in arm.GetComponentsInChildren<Renderer>())
                foreach (var m in r.sharedMaterials)
                    if (m && m.name.StartsWith("Suit") && !m.name.StartsWith("SuitDark")) suit = m;
            // a plain mesh, not CreatePrimitive: that adds a collider, and the web build has no physics module
            var g = new GameObject(arm.name + "Upper");
            g.AddComponent<MeshFilter>().sharedMesh = Resources.GetBuiltinResource<Mesh>("Cylinder.fbx");
            g.transform.SetParent(transform, false);
            var mr = g.AddComponent<MeshRenderer>();
            mr.sharedMaterial = suit ? suit : Art.I.toon;
            Prep(g);
            return g.transform;
        }
        static void Sleeve(Transform up, Transform arm, Vector3 elbow)
        {
            if (!up) return;
            up.gameObject.SetActive(arm && arm.gameObject.activeSelf);
            if (!arm || !arm.gameObject.activeSelf) return;
            // the model's sleeve ends ~.52 m back along -Z, a little low (Blender +Y, tipped down)
            var a = arm.TransformPoint(new Vector3(0, -.08f, -.49f));
            var d = elbow - a;
            float len = d.magnitude;
            if (len < .02f) { up.gameObject.SetActive(false); return; }
            up.SetPositionAndRotation(a + d * .5f, Quaternion.FromToRotation(Vector3.up, d / len));
            float r = .095f * ArmScale;
            up.localScale = new Vector3(r, len * .5f + .02f, r);
        }
        void Prep(GameObject g)
        {
            if (!g) return;
            foreach (var r in g.GetComponentsInChildren<Renderer>(true))
            {
                r.SetPropertyBlock(vm);
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
        }
        void Show(int slot)
        {
            shown = slot;
            if (tool) Destroy(tool);
            tool = Art.Spawn(Content.Tools[slot].model, transform);
            Prep(tool);
            head = Art.Find(tool.transform, "Head");
            gripL = Art.Find(tool.transform, "GripL");
            headLocal = head ? head.localPosition : new Vector3(0, -1, 0);
            gripLLocal = gripL ? gripL.localPosition : Vector3.zero;
        }
        static bool Pole(ToolDef d) => d.id == "pushbroom" || d.id == "widebroom" || d.id == "megabroom" || d.id == "vac";

        void LateUpdate()
        {
            var p = Player.I;
            bool on = Game.I && Game.I.playing && !p.Driving && !Player.Frozen && !Map.On;
            if (!on)
            {
                SetAll(false);
                return;
            }
            SetAll(true);
            var t = Tools.I;
            if (t.slot != shown) Show(t.slot);
            float dt = Time.deltaTime;
            var def = t.Def;
            var cam = p.cam.transform;
            var up = p.Up;
            var fwd = p.fwd;
            var right = Vector3.Cross(up, fwd);
            swap = Mathf.MoveTowards(swap, 1, dt * 3.5f);
            bool sweeping = t.Sweeping;
            if (sweeping) lastSweep = Time.time;
            swing += dt * (sweeping ? 7.5f : 0);
            float sw = Mathf.Sin(swing) * t.sweepAmt;
            bool pole = Pole(def), brush = def.id == "toothbrush";
            // short tools: crouch while sweeping (and a moment after, so tapping doesn't bob you)
            bool low = !pole && !def.build && Time.time - lastSweep < .5f;
            crouch = Mathf.MoveTowards(crouch, low ? 1 : 0, dt * 4);
            lift = Mathf.MoveTowards(lift, World.Aiming ? 1 : 0, dt * 5);
            float bob = Mathf.Sin(p.Bob) * .015f;
            float drop = (1 - EaseOut(swap)) * .6f;
            // Like any first-person game, the hands live in the camera's frame: each has a spot near the bottom of the view and
            // the arm runs from it off the bottom of the screen, so an arm is the same length however you look, move or jump.
            // Tools reach out from the hands; the hands never reach out after the tools.
            var spotR = cam.position + cam.right * .26f - cam.up * (.36f + drop) + cam.forward * .6f + cam.up * bob;
            var spotL = cam.position - cam.right * .17f - cam.up * (.42f + drop) + cam.forward * .55f + cam.up * bob;
            // the elbows sit below the bottom edge of the view, a little in front of the eye: right up against the lens a sleeve
            // would fill half the screen whenever a hand rose up it
            var elbowR = cam.position + cam.right * .36f - cam.up * .8f + cam.forward * .15f;
            var elbowL = cam.position - cam.right * .25f - cam.up * .8f + cam.forward * .15f;
            Vector3 grip, axis, front, handR = spotR;
            Vector3? handL = null;
            float len = Mathf.Max(.15f, headLocal.magnitude);
            if (def.build)
            {
                // the wrench is held up like a ray gun, aimed where you look
                grip = cam.position + cam.right * .24f - cam.up * (.24f + drop) + cam.forward * .42f;
                axis = (cam.up * .55f - cam.forward).normalized;
                front = Vector3.Cross(cam.right, axis);
                float pulse = Build.I && Build.I.aimPlot >= 0 ? Mathf.Sin(Time.time * 8) * .01f : 0;
                grip += cam.forward * pulse;
                handR = grip;
            }
            else
            {
                // where the tool cleans: on the ground a little ahead, swinging side to side as you sweep
                float ahead = def.reach + def.halfD;
                var target = p.transform.position + fwd * ahead + right * sw * Mathf.Min(.35f, def.halfW * .6f);
                target = Planet.Ground(target) + up * .02f;
                work = Mathf.MoveTowards(work, Time.time - lastSweep < .6f ? 1 : 0, dt * 5);
                float w = EaseOut(work);
                if (pole)
                {
                    // a pole is held lower and further out than a short tool. Its head aims at the spot being cleaned and the pole
                    // slides through the fist to get there (a broom up to its top grip, the vac's pistol grip hardly at all); if
                    // the ground is further than that (jumping), the head just lifts off it. The hand itself never moves.
                    handR = cam.position + cam.right * .22f - cam.up * (.42f + drop) + cam.forward * .72f + cam.up * bob + cam.forward * sw * .03f;
                    var toHead = target - handR;
                    float d = toHead.magnitude;
                    axis = -toHead / Mathf.Max(d, 1e-4f);
                    float slide = Mathf.Clamp(d - len, -.1f, def.id == "vac" ? 0 : .3f);
                    grip = handR - axis * slide;
                    var headAt = grip - axis * len;
                    front = Vector3.ProjectOnPlane(fwd, axis).normalized;
                    // the other hand holds the pole a forearm or so below the first, as near an arm's length from its elbow as it
                    // can be (so it doesn't wander off down the pole when you look at your feet)
                    var e = elbowL - headAt;
                    float mid = Vector3.Dot(e, axis), off = (e - axis * mid).sqrMagnitude;
                    float along = Mathf.Clamp(mid - Mathf.Sqrt(Mathf.Max(0, .82f * .82f - off)), len + slide - .5f, len + slide - .3f);
                    handL = headAt + axis * along;
                }
                else
                {
                    // short tools: carried upright in the fist. Sweeping, the hand pushes a little way out towards the spot
                    // being cleaned and scrubs there, the tool pointing at it; the arm goes no further than that.
                    float stroke = Mathf.Sin(swing * 1.3f) * t.sweepAmt;
                    var toward = (target - spotR).normalized;
                    handR = spotR + (toward * (.14f + .05f * stroke) + cam.right * .04f * stroke) * w;
                    var restAxis = (cam.up * .35f - cam.forward + cam.right * .12f).normalized;
                    // the handle runs back up from the head to the hand; a toothbrush is held flatter, bristles to the ground
                    var workAxis = (brush ? (-toward + up * .9f).normalized : -toward);
                    axis = Vector3.Slerp(restAxis, workAxis, w).normalized;
                    grip = handR;
                    front = Vector3.ProjectOnPlane(Vector3.Lerp(cam.forward, fwd, w), axis).normalized;
                    if (brush)
                    {
                        // a toothbrush's bristles point the way its head faces: down, at the bottom of the screen while
                        // carried and onto the glitter while scrubbing
                        var down = Vector3.ProjectOnPlane(-Vector3.Lerp(cam.up, up, w), axis);
                        if (down.sqrMagnitude > 1e-4f) front = down.normalized;
                    }
                }
            }
            // lift the tool aside while aiming a throw
            var aside = (right * .25f - up * .25f) * lift;
            grip += aside;
            handR += aside;
            if (handL.HasValue) handL = handL.Value + aside;
            var rot = Quaternion.LookRotation(front, axis);
            tool.transform.SetPositionAndRotation(grip, rot);
            ArmLen = Vector3.Distance(handR, elbowR);
            ArmLenL = handL.HasValue ? Vector3.Distance(handL.Value, elbowL) : 0;
            // arms: the right hand on the tool, the left on the pole (or GripL) when the tool takes two hands
            Arm(armR, handR, axis, elbowR);
            bool two = gripL && gripLLocal.sqrMagnitude > .001f;
            var gl = handL ?? tool.transform.TransformPoint(gripLLocal);
            if (armL)
            {
                armL.gameObject.SetActive(two || lift > .01f);
                if (lift > .01f && !two)
                {
                    // the left hand holds the jar up, ready to throw
                    var jp = cam.position - cam.right * .22f - cam.up * .2f + cam.forward * .45f;
                    Arm(armL, jp, cam.up, elbowL);
                }
                else Arm(armL, gl, axis, elbowL);
            }
            Sleeve(upperR, armR, elbowR);
            Sleeve(upperL, armL, elbowL);
            jar.SetActive(lift > .01f);
            if (lift > .01f)
            {
                var jp = cam.position - cam.right * .22f - cam.up * (.32f + (1 - lift) * .4f) + cam.forward * .5f;
                jar.transform.SetPositionAndRotation(jp, Quaternion.LookRotation(cam.forward, cam.up));
                var top = Game.I.S.rack.Count > 0 ? Game.I.S.rack[Game.I.S.rack.Count - 1] : new Jar { kg = t.Load };
                Art.SetFill(jar, top.kg, top.goods);
            }
        }
        static void Arm(Transform a, Vector3 at, Vector3 axis, Vector3 elbow)
        {
            if (!a) return;
            // the forearm (Blender +Y, Unity -Z) always points straight back at the elbow, so the arm and its sleeve stay on one
            // line from the hand off the bottom of the screen; the fist turns about it to hold the tool (Blender Z, Unity Y)
            var back = elbow - at;
            if (back.sqrMagnitude < 1e-5f) back = -Vector3.forward;
            var hold = Vector3.ProjectOnPlane(axis, back);
            if (hold.sqrMagnitude < 1e-4f) hold = Vector3.ProjectOnPlane(Vector3.up, back);
            a.SetPositionAndRotation(at, Quaternion.LookRotation(-back.normalized, hold.normalized));
        }
        static float EaseOut(float t) => 1 - (1 - t) * (1 - t) * (1 - t);
        void SetAll(bool v)
        {
            if (tool && tool.activeSelf != v) tool.SetActive(v);
            if (armR && armR.gameObject.activeSelf != v) armR.gameObject.SetActive(v);
            if (!v && armL) armL.gameObject.SetActive(false);
            if (!v && upperR) upperR.gameObject.SetActive(false);
            if (!v && upperL) upperL.gameObject.SetActive(false);
            if (!v && jar) jar.SetActive(false);
        }
    }
}
