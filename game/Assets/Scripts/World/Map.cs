using UnityEngine;

namespace GB
{
    /// The map is the real planet seen from orbit. The camera lifts off your head, you spin the globe with [LOOK] or the mouse,
    /// and markers show stations, you, and (with Party Radar) balloons and wrecks. The ending reuses the same orbit camera.
    public class Map : MonoBehaviour
    {
        public static Map I;
        public static bool On;
        public float dist = 430;
        Vector3 view;          // direction from the planet centre to the camera
        Vector3 viewUp;
        float t;               // 0 on the head .. 1 in orbit
        bool want;
        public bool Cinematic; // the ending drives it
        Transform camT, camHome;

        void Awake() => I = this;
        public void Open()
        {
            if (want) return;
            want = true;
            On = true;
            camT = Player.I.cam.transform;
            camHome = camT.parent;
            view = Player.I.Up;
            viewUp = Player.I.fwd;
            Sfx.Play("map_open");
        }
        public void Close()
        {
            if (!want) return;
            want = false;
            Sfx.Play("map_close");
        }
        void LateUpdate()
        {
            if (!On) return;
            float dt = Time.unscaledDeltaTime;
            t = Mathf.MoveTowards(t, want ? 1 : 0, dt * (want ? 1.1f : 1.6f));
            if (!want && t <= 0)
            {
                On = false;
                Planet.ForceAll = false;
                camT.SetParent(camHome, false);
                camT.localPosition = Vector3.zero;
                camT.localRotation = Quaternion.identity;
                Player.Cut(Player.I.cam);
                return;
            }
            Planet.ForceAll = t > .05f;
            if (!Cinematic && want)
            {
                // spin the globe
                var look = In.MapSpin;
                var right = Vector3.Cross(viewUp, view).normalized;
                view = Quaternion.AngleAxis(look.x * .35f, viewUp) * Quaternion.AngleAxis(-look.y * .35f, right) * view;
                viewUp = Vector3.ProjectOnPlane(viewUp, view).normalized;
                dist = Mathf.Clamp(dist - In.Zoom * 40, 230, 700);
            }
            else if (Cinematic) view = Quaternion.AngleAxis(dt * 6, viewUp) * view;
            if (camT.parent) camT.SetParent(null, true);
            // ease from the head to orbit along a curve, so the planet seems to fall away below you
            var head = camHome.position;
            var headRot = camHome.rotation;
            float e = Mathf.SmoothStep(0, 1, t);
            var orbitPos = view.normalized * dist;
            var orbitRot = Quaternion.LookRotation(-view, viewUp);
            var pos = Vector3.Lerp(head, orbitPos, e * e);
            camT.SetPositionAndRotation(pos, Quaternion.Slerp(headRot, orbitRot, Mathf.SmoothStep(0, 1, Mathf.Clamp01(t * 1.6f))));
            var cam = Player.I.cam;
            cam.farClipPlane = Mathf.Lerp(600, 1400, e);
        }
        /// Where a world point lands on screen in the map (or null if it's round the back).
        public static Vector3? Screen(Vector3 world)
        {
            var cam = Player.I.cam;
            var to = world - cam.transform.position;
            // hidden by the planet?
            if (Vector3.Dot(world.normalized, -cam.transform.forward) < .05f && On) return null;
            var sp = cam.WorldToScreenPoint(world);
            if (sp.z < 0) return null;
            return sp;
        }
    }
}
