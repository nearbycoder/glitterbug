using UnityEngine;

namespace GB
{
    /// Ride-on cleaners from the Garage. One is out at a time. Hop in with [USE], drive with [MOVE], sweep with [FIRE].
    /// They follow the ground on the round planet like the player does, and carry a big hopper you empty at any cannon.
    [DefaultExecutionOrder(-15)]
    public class Vehicles : MonoBehaviour
    {
        public static Vehicles I;
        public class Car
        {
            public VehicleDef def;
            public GameObject go;
            public Transform seat, roller, fan;
            public Transform[] wheels;
            public Vector3 pos, fwd;
            public float speed, load, spin, alt, upVel;
            public World.Use use;
        }
        public Car car;          // the one that's out
        public Car driving;      // the one the player is in
        float lookYaw;
        public float Speed01 => driving == null ? 0 : Mathf.Abs(driving.speed) / driving.def.speed;
        static State S => Game.I.S;

        void Awake() => I = this;
        public void Restore()
        {
            Park();
            if (!string.IsNullOrEmpty(S.vehicle) && S.Has("v:" + S.vehicle))
            {
                Summon(S.vehicle, S.vehiclePos, S.vehicleYaw);
                car.load = S.vehicleLoad;
            }
        }
        public void Flush()
        {
            if (car == null)
            {
                S.vehicle = null;
                return;
            }
            S.vehicle = car.def.id;
            S.vehiclePos = car.pos;
            S.vehicleYaw = Vector3.SignedAngle(Vector3.ProjectOnPlane(Vector3.up, car.pos.normalized), car.fwd, car.pos.normalized);
            S.vehicleLoad = car.load;
        }
        /// Puts the vehicle away (back in the garage).
        public void Park()
        {
            if (car == null) return;
            if (driving != null) GetOut();
            World.I.RemoveUses(car);
            Destroy(car.go);
            car = null;
        }
        public void Summon(string id, Vector3 at, float yawDeg)
        {
            float keep = car != null && car.def.id == id ? car.load : 0;
            Park();
            var def = Content.Vehicle(id);
            var up = at.normalized;
            var north = Vector3.ProjectOnPlane(Vector3.up, up);
            if (north.sqrMagnitude < 1e-4f) north = Vector3.ProjectOnPlane(Vector3.forward, up);
            car = new Car { def = def, go = Art.Spawn(def.model, transform), pos = Planet.Ground(up), fwd = Quaternion.AngleAxis(yawDeg, up) * north.normalized, load = keep };
            car.alt = car.pos.magnitude;
            car.seat = Art.Find(car.go.transform, "Seat");
            car.roller = Art.Find(car.go.transform, "Roller");
            car.fan = Art.Find(car.go.transform, "Fan");
            var ws = new System.Collections.Generic.List<Transform>();
            foreach (var n in new[] { "Wheel_F", "Wheel_BL", "Wheel_BR", "Wheel_1", "Wheel_2", "Wheel_3", "Wheel_4", "Wheel_5", "Wheel_6" })
            {
                var w = Art.Find(car.go.transform, n);
                if (w) ws.Add(w);
            }
            car.wheels = ws.ToArray();
            var c = car;
            car.use = World.I.AddUse(car.pos, 3.5f, () => driving == null ? $"[USE] Drive the {c.def.name}" : null, () => GetIn(c), car, 1);
            Place(car);
        }
        public void SummonAtGarage(string id, Net.Bld garage)
        {
            var p = World.Offset(garage.up, 6, Vector3.SignedAngle(Vector3.ProjectOnPlane(Vector3.up, garage.up), garage.go.transform.forward, garage.up));
            Summon(id, p, Vector3.SignedAngle(Vector3.ProjectOnPlane(Vector3.up, p.normalized), garage.go.transform.forward, p.normalized));
            Vfx.Confetti(p + p.normalized * 2, 30);
            Sfx.Play("summon");
        }
        void GetIn(Car c)
        {
            driving = c;
            lookYaw = 0;
            Player.I.hvel = Vector3.zero;
            Sfx.Play("door");
            S.Inc("drive");
            Game.Dirty();
        }
        public void GetOut()
        {
            if (driving == null) return;
            var c = driving;
            driving = null;
            var right = Vector3.Cross(c.pos.normalized, c.fwd);
            var p = c.pos - right * (c.def.halfW + 1.2f);
            Player.I.Teleport(p + p.normalized * .3f, 0);
            Player.I.LookAt(p + c.fwd * 10);
            Sfx.Play("door");
            Game.Dirty();
        }
        public void Look(float dx) => lookYaw = Mathf.Clamp(lookYaw + dx, -120, 120);
        public float Unload()
        {
            if (car == null) return 0;
            float k = car.load;
            car.load = 0;
            return k;
        }
        void Place(Car c)
        {
            var up = c.pos.normalized;
            // tilt to the ground under the wheels
            var right = Vector3.Cross(up, c.fwd).normalized;
            float L = 1.2f + c.def.halfD * 2, W = c.def.halfW * .8f;
            Vector3 G(Vector3 p) => Planet.Ground(p);
            var f = G(c.pos + c.fwd * L);
            var b = G(c.pos - c.fwd * L);
            var l = G(c.pos - right * W);
            var r = G(c.pos + right * W);
            var n = Vector3.Cross(r - l, f - b).normalized;
            if (Vector3.Dot(n, up) < 0) n = -n;
            n = Vector3.Slerp(up, n, .8f);
            var fw = Vector3.ProjectOnPlane(c.fwd, n).normalized;
            c.go.transform.SetPositionAndRotation(c.pos + up * (c.def.hover ? .5f + Mathf.Sin(Time.time * 2.2f) * .06f : 0), Quaternion.LookRotation(fw, n));
            if (c.use != null) c.use.pos = c.pos;
        }

        void Update()
        {
            if (car == null || !Game.I || !Game.I.playing) return;
            float dt = Time.deltaTime;
            var c = car;
            var def = c.def;
            var up = c.pos.normalized;
            if (driving == c && !Player.Frozen)
            {
                if (In.Interact && World.I.current == null)
                {
                    GetOut();
                    return;
                }
                var m = In.Move;
                float target = m.y * def.speed * (m.y < 0 ? .5f : 1) * (In.Sprint ? 1.2f : 1);
                c.speed = Mathf.MoveTowards(c.speed, target, (Mathf.Abs(target) > Mathf.Abs(c.speed) ? def.speed * .9f : def.speed * 1.6f) * dt);
                float turn = m.x * def.turn * Mathf.Clamp01(.35f + Mathf.Abs(c.speed) / def.speed) * Mathf.Sign(c.speed >= 0 ? 1 : -1);
                c.fwd = Quaternion.AngleAxis(turn * dt, up) * c.fwd;
                // sweep with the roller
                if (In.Fire && c.load < def.cap * S.CapMult)
                {
                    var centre = c.pos + c.fwd * (def.reach + def.halfD);
                    float kg = Glitter.I.Sweep(centre, c.fwd, def.halfW * S.WidthMult, def.halfD + Mathf.Abs(c.speed) * dt * .6f, def.cap * S.CapMult - c.load, 0);
                    if (kg > 0)
                    {
                        c.load += kg;
                        S.Inc("swept", kg);
                        Vfx.Sweep(centre, up, c.fwd, def.halfW, kg);
                        Game.Dirty();
                    }
                    c.spin += dt * 900;
                }
            }
            else c.speed = Mathf.MoveTowards(c.speed, 0, def.speed * 2 * dt);
            // move and collide
            var np = c.pos + c.fwd * c.speed * dt;
            np = World.I.Collide(np, def.halfW + .3f, 0);
            var nup = np.normalized;
            c.pos = nup * Planet.Radius(nup);
            c.fwd = Vector3.ProjectOnPlane(c.fwd, nup).normalized;
            foreach (var w in c.wheels) w.localRotation *= Quaternion.Euler(c.speed * dt * 120, 0, 0);
            if (c.roller) c.roller.localRotation *= Quaternion.Euler((In.Fire && driving == c ? 700 : 0) * dt + c.speed * dt * 60, 0, 0);
            if (c.fan) c.fan.localRotation *= Quaternion.Euler(0, (300 + Mathf.Abs(c.speed) * 80) * dt, 0);
            Place(c);
            if (driving == c)
            {
                // the player sits in the seat and looks around freely
                var seat = c.seat ? c.seat.position : c.go.transform.position + c.go.transform.up * 1.6f;
                Player.I.transform.SetPositionAndRotation(seat - c.go.transform.up * 1.62f, Quaternion.LookRotation(Quaternion.AngleAxis(lookYaw, c.go.transform.up) * c.go.transform.forward, c.go.transform.up));
                Player.I.fwd = Quaternion.AngleAxis(lookYaw, up) * c.fwd;
            }
        }
    }
}
