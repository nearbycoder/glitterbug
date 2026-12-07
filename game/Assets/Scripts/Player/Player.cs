using UnityEngine;

namespace GB
{
    /// First-person walking on a tiny ball. Gravity pulls to the centre, "up" turns as you walk, and you can walk all the
    /// way round. Kinematic: the ground is the analytic terrain, and buildings and rocks are round solids from World.
    [DefaultExecutionOrder(-20)]
    public class Player : MonoBehaviour
    {
        public static Player I { get; private set; }
        public Transform head;
        public Camera cam;
        Light lamp;
        public Vector3 fwd = Vector3.forward;  // body facing, in the tangent plane
        public float pitch, fuel = 1, upVel;
        public Vector3 hvel;                   // tangent velocity
        public bool grounded, jetting, sprinting;
        public float yaw => Vector3.SignedAngle(North(transform.position), fwd, Up);
        public Vector3 Up => transform.position.normalized;
        public float Speed01 { get; private set; }
        public bool Driving => Vehicles.I && Vehicles.I.driving != null;
        public static bool Frozen;             // cutscenes and the map
        float coyote, buffer, eye = 1.62f, dip, dipV, bobT, tilt, fov, step, flyT, shake, airT;
        bool jetReleased = true;
        Vector3 lastPos;
        public float Bob => bobT;
        public const float RadiusBody = .35f;

        void Awake()
        {
            I = this;
            fov = Settings.Fov;
        }
        static Vector3 North(Vector3 p)
        {
            var up = p.normalized;
            var n = Vector3.ProjectOnPlane(Vector3.up, up);
            if (n.sqrMagnitude < 1e-4f) n = Vector3.ProjectOnPlane(Vector3.forward, up);
            return n.normalized;
        }
        public void Spawn()
        {
            // beside the base cannon, looking out over the glitter
            var at = World.I ? World.I.spawn : Planet.Ground(Vector3.up);
            Teleport(at, 0);
            if (World.I) LookAt(World.I.spawnLook);
        }
        public void Teleport(Vector3 p, float yawDeg)
        {
            var up = p.normalized;
            float g = Planet.Radius(up);
            transform.position = up * Mathf.Max(p.magnitude, g);
            fwd = Quaternion.AngleAxis(yawDeg, up) * North(p);
            hvel = Vector3.zero;
            upVel = 0;
            lastPos = transform.position;
            Orient();
            Cut(cam);
        }
        public void LookAt(Vector3 target)
        {
            var up = Up;
            var d = Vector3.ProjectOnPlane(target - transform.position, up);
            if (d.sqrMagnitude > .01f) fwd = d.normalized;
            pitch = 0;
            Orient();
        }
        void Orient() => transform.rotation = Quaternion.LookRotation(fwd, Up);
        float Wide(float f) => cam.aspect >= 1.15f ? f : Mathf.Min(98, 2 * Mathf.Rad2Deg * Mathf.Atan(Mathf.Tan(f * .5f * Mathf.Deg2Rad) * 1.15f / cam.aspect));
        public static void Cut(Camera c)
        {
            if (!c) return;
            var d = c.GetComponent<UnityEngine.Rendering.Universal.UniversalAdditionalCameraData>();
            if (d) d.resetHistory = true;
        }
        public void Shake(float a)
        {
            shake = Mathf.Max(shake, a);
            In.Rumble(a * .6f, a * .35f, .12f + a * .25f);
        }
        public void Kick(float v) => dipV -= v;

        void Update()
        {
            var g = Game.I;
            if (!g || Time.deltaTime <= 0) return;
            float dt = Mathf.Min(Time.deltaTime, .05f);
            if (Frozen) return;
            var S = g.S;
            var look = In.Look;
            if (Driving)
            {
                pitch = Mathf.Clamp(pitch - look.y, -70, 70);
                Vehicles.I.Look(look.x);
                CameraRig(dt, 0);
                lastPos = transform.position;
                return;
            }
            var up = Up;
            fwd = Quaternion.AngleAxis(look.x, up) * fwd;
            pitch = Mathf.Clamp(pitch - look.y, -88, 88);
            var m = In.Move;
            bool sweeping = Tools.I && Tools.I.Sweeping;
            sprinting = In.Sprint && m.y > .1f && !sweeping;
            float spd = S.Walk * (sprinting ? 1.55f : 1) * (sweeping ? .82f : 1);
            if (jetting) spd *= 1.25f;
            var right = Vector3.Cross(up, fwd);
            var want = (fwd * m.y + right * m.x) * spd;
            hvel = Vector3.Lerp(hvel, want, 1 - Mathf.Exp(-(grounded ? 12 : 3.2f) * dt));
            // jump with coyote time and buffering
            coyote = grounded ? .14f : coyote - dt;
            buffer = In.JumpDown ? .14f : buffer - dt;
            if (buffer > 0 && coyote > 0)
            {
                upVel = Mathf.Sqrt(2 * Planet.Gravity * S.JumpH * 1.0f) * 1.35f;
                grounded = false;
                coyote = buffer = 0;
                jetReleased = false;
                S.Inc("jump");
                Sfx.Play("jump", .7f);
            }
            if (!In.Jump) jetReleased = true;
            jetting = S.Jet && !grounded && In.Jump && fuel > 0 && (jetReleased || upVel < .4f);
            if (jetting)
            {
                fuel -= dt / S.JetTime;
                upVel = Mathf.MoveTowards(upVel, 6.5f, dt * 16);
                flyT += dt;
                if (flyT > 1)
                {
                    S.Inc("fly", flyT);
                    flyT = 0;
                }
            }
            else
            {
                upVel -= Planet.Gravity * dt;
                fuel = Mathf.MoveTowards(fuel, 1, dt * (grounded ? .5f : .03f));
            }
            upVel = Mathf.Max(upVel, -22);
            // move along the surface: step the position, then re-project the facing onto the new tangent plane
            var pos = transform.position;
            var np = pos + hvel * dt;
            np = World.I ? World.I.Collide(np, RadiusBody, pos.magnitude - Planet.R) : np;
            var nup = np.normalized;
            float alt = np.magnitude + upVel * dt;
            float ground = World.I ? World.I.GroundAt(nup, alt) : Planet.Radius(nup);
            bool was = grounded;
            if (alt <= ground + .02f || (was && upVel <= 0 && alt < ground + .35f))
            {
                if (!was && upVel < -4)
                {
                    dipV -= Mathf.Min(6, -upVel) * .25f;
                    Sfx.Play("land", .55f);
                    if (airT > 1.2f) Vfx.Puff(nup * ground, nup, 6);
                }
                alt = ground;
                upVel = 0;
                grounded = true;
                airT = 0;
            }
            else
            {
                grounded = false;
                airT += dt;
            }
            transform.position = nup * alt;
            fwd = Vector3.ProjectOnPlane(fwd, nup).normalized;
            hvel = Vector3.ProjectOnPlane(hvel, nup);
            Orient();
            var moved = transform.position - lastPos;
            float dist = Vector3.ProjectOnPlane(moved, nup).magnitude;
            lastPos = transform.position;
            if (dist < 2)
            {
                S.Inc("walk", dist);
                step += grounded ? dist : 0;
            }
            Speed01 = Mathf.Lerp(Speed01, grounded ? Mathf.Clamp01(dist / dt / 7f) : 0, 1 - Mathf.Exp(-10 * dt));
            if (step > (sprinting ? 2.4f : 1.8f))
            {
                step = 0;
                Sfx.Play(Glitter.I.clean[Planet.I.PlotAt(nup)] ? "step" : "step_glitter", .45f, .1f);
            }
            CameraRig(dt, m.x);
        }
        public void CameraRig(float dt, float strafe)
        {
            eye = Mathf.Lerp(eye, Mathf.Lerp(1.62f, 1.0f, ViewModel.I ? ViewModel.I.Crouch : 0), 1 - Mathf.Exp(-14 * dt));
            dipV += (-dip * 160 - dipV * 17) * dt;
            dip += dipV * dt;
            bobT += dt * (sprinting ? 12.5f : 9.5f) * Speed01;
            tilt = Mathf.Lerp(tilt, -strafe * 1.1f, 1 - Mathf.Exp(-7 * dt));
            shake = Mathf.MoveTowards(shake, 0, dt * 2.2f);
            float bob = Settings.Bob && !Driving ? Speed01 : 0;
            var sh = shake * shake * Settings.Shake;
            head.localPosition = new Vector3(Mathf.Cos(bobT * .5f) * .022f * bob, eye + dip * .3f + Mathf.Sin(bobT) * .03f * bob, 0);
            head.localRotation = Quaternion.Euler(pitch + (Mathf.PerlinNoise(Time.time * 24, 0) - .5f) * 6 * sh,
                                                  (Mathf.PerlinNoise(0, Time.time * 24) - .5f) * 6 * sh,
                                                  tilt + (Mathf.PerlinNoise(Time.time * 24, 9) - .5f) * 5 * sh);
            fov = Mathf.Lerp(fov, Settings.Fov + (sprinting && Speed01 > .5f ? 6 : 0) + (jetting ? 7 : 0) + (Driving ? 8 : 0), 1 - Mathf.Exp(-7 * dt));
            cam.fieldOfView = Wide(fov);
            if (!lamp)
            {
                lamp = new GameObject("HeadLamp").AddComponent<Light>();
                lamp.transform.SetParent(cam.transform, false);
                lamp.transform.localPosition = new Vector3(-.15f, .3f, -.1f);
                lamp.type = LightType.Spot;
                lamp.range = 22;
                lamp.spotAngle = 110;
                lamp.innerSpotAngle = 35;
                lamp.color = new Color(1, .86f, .95f);
                lamp.shadows = LightShadows.None;
            }
            float night = Sky.I ? Sky.I.Night : 0;
            lamp.intensity = Mathf.Lerp(lamp.intensity, night * 9, 1 - Mathf.Exp(-2 * dt));
            lamp.enabled = lamp.intensity > .05f;
            Shader.SetGlobalVector("_GB_Lamp", new Vector4(0, 0, 0, night));
        }
        public Ray Aim => new Ray(cam.transform.position, cam.transform.forward);
    }
}
