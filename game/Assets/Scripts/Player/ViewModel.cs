using UnityEngine;

namespace GB
{
    /// The tool in your hands and the arms holding it. Pole tools are posed like a real broom: the grip follows your body
    /// and the head sits on the ground ahead, swinging as you sweep. Short tools crouch you down to the ground.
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
            float r = .118f * ArmScale;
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
            bool pole = Pole(def);
            // short tools: crouch while sweeping (and a moment after, so tapping doesn't bob you)
            bool low = !pole && !def.build && Time.time - lastSweep < .5f;
            crouch = Mathf.MoveTowards(crouch, low ? 1 : 0, dt * 4);
            lift = Mathf.MoveTowards(lift, World.Aiming ? 1 : 0, dt * 5);
            float bob = Mathf.Sin(p.Bob) * .015f;
            float drop = (1 - EaseOut(swap)) * .6f;
            Vector3 grip, axis, front;
            float len = headLocal.magnitude;
            bool brush = def.id == "toothbrush";
            float reachOut = 0; // how far a short tool is down on the ground, working (0 carried, 1 scrubbing)
            if (def.build)
            {
                // the wrench is held up like a ray gun, aimed where you look
                grip = cam.position + cam.right * .24f - cam.up * (.24f + drop) + cam.forward * .42f;
                axis = (cam.up * .55f - cam.forward).normalized;
                front = Vector3.Cross(cam.right, axis);
                float pulse = Build.I && Build.I.aimPlot >= 0 ? Mathf.Sin(Time.time * 8) * .01f : 0;
                grip += cam.forward * pulse;
            }
            else
            {
                float reach = def.reach + def.halfD;
                var target = p.transform.position + fwd * reach + right * sw * Mathf.Min(.35f, def.halfW * .6f);
                target = Planet.Ground(target) + up * .02f;
                // pole tools: the hand rides low and ahead of the body, and the pole runs from it to the head on the ground
                // (a long pole pushes the grip back past the hand, off the bottom of the screen, which reads fine)
                var hand = cam.position + right * .24f - up * (.5f + drop) + fwd * .6f + up * bob + fwd * sw * .05f;
                grip = target + (hand - target).normalized * Mathf.Max(.3f, len);
                // short tools are held upright in the fist, bristles down, scrubbing. A toothbrush's bristles stick out sideways
                // from the handle, so it lies almost flat instead, the handle sloping back up to the hand.
                if (!pole)
                {
                    var slope = brush ? up * .38f - fwd * .9f + right * .28f : up * .85f - fwd * .35f + right * .15f;
                    grip = target + slope.normalized * Mathf.Max(.15f, len) + up * bob;
                }
                axis = (grip - target).normalized;
                // pole tools always rest on the ground ahead, like a real broom. Short tools are carried up in view, and reach
                // down to the ground while you sweep, but only as far as you can still see them: looking ahead, they scrub
                // in front of you at the bottom of the screen instead of vanishing below it.
                work = Mathf.MoveTowards(work, pole || Time.time - lastSweep < .6f ? 1 : 0, dt * 5);
                float w = EaseOut(work);
                if (!pole)
                {
                    var vp = p.cam.WorldToViewportPoint(target + up * .1f);
                    w *= Mathf.Clamp01(Mathf.InverseLerp(-.05f, .2f, vp.y));
                }
                if (!pole) reachOut = w;
                float scrub = pole ? 0 : Mathf.Clamp01(work - w) * Mathf.Sin(swing * 1.3f) * t.sweepAmt;
                var restGrip = cam.position + cam.right * (.29f + scrub * .05f) - cam.up * (.37f + drop) + cam.forward * (.62f + scrub * .04f) + cam.up * bob;
                var restAxis = (cam.up * (.35f - Mathf.Clamp01(work - w) * .25f) - cam.forward + cam.right * .12f).normalized;
                grip = Vector3.Lerp(restGrip, grip, w);
                axis = Vector3.Slerp(restAxis, axis, w).normalized;
                // if the pole can't reach, the head just hovers; if it's too close, slide the grip back
                front = Vector3.ProjectOnPlane(Vector3.Lerp(cam.forward, fwd, w), axis).normalized;
                // tilt so the head lies flat (the models are pre-tilted for a pole leaning back 40 degrees)
            }
            // lift the tool aside while aiming a throw
            grip += (right * .25f - up * .25f) * lift;
            // the head faces Blender -Y, which is Unity +Z: point it forward. A toothbrush's bristles point that way too, so aim
            // them down: at the bottom of the screen while carried, and flat onto the glitter while scrubbing.
            if (brush)
            {
                var down = Vector3.ProjectOnPlane(-Vector3.Lerp(cam.up, up, reachOut), axis);
                if (down.sqrMagnitude > 1e-4f) front = down.normalized;
            }
            var rot = Quaternion.LookRotation(front, axis);
            tool.transform.SetPositionAndRotation(grip, rot);
            // arms: the right hand at the grip, the left at GripL (hidden on one-handed tools)
            // reaching down to scrub, the elbow goes forward with the hand, so the arm bends rather than stretching
            var elbowR = cam.position + cam.right * .36f - cam.up * .7f - cam.forward * .05f + (fwd * .45f - up * .2f) * reachOut;
            var elbowL = cam.position - cam.right * .3f - cam.up * .7f - cam.forward * .02f;
            Arm(armR, grip, axis, elbowR);
            var gl = tool.transform.TransformPoint(gripLLocal);
            bool two = gripL && gripLLocal.sqrMagnitude > .001f;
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
            var back = Vector3.ProjectOnPlane(elbow - at, axis);
            if (back.sqrMagnitude < 1e-5f) back = -Vector3.forward;
            // the forearm runs along Blender +Y (Unity -Z) back to the elbow, the pole along Blender Z (Unity Y)
            a.SetPositionAndRotation(at, Quaternion.LookRotation(-back.normalized, axis));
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
