using UnityEngine;

namespace GB
{
    /// Day and night. The sun circles Pompom every DayLength seconds. Every colour the shaders share (sky, haze, rim, ambient)
    /// is set here from the local time of day where the camera is, so walking into the night side really gets dark.
    [DefaultExecutionOrder(-70)]
    public class Sky : MonoBehaviour
    {
        public static Sky I;
        public Light sun;
        public Material skybox;
        public float DayLength = 480;
        public float time = .12f; // 0..1 round the sun's orbit
        public static float Freeze = -1; // tests and screenshots pin the sun
        public float Local { get; private set; }  // -1 midnight .. 1 noon at the camera
        public float Night { get; private set; }  // 0 day .. 1 night at the camera
        public Vector3 SunDir { get; private set; }
        public static readonly Vector3 PartyDir = new Vector3(.55f, .62f, -.56f).normalized;
        public float partyGlow, mirror;
        static readonly int SkyId = Shader.PropertyToID("_GB_Sky"), HorId = Shader.PropertyToID("_GB_Horizon"),
                            GroundId = Shader.PropertyToID("_GB_Ground"), RimId = Shader.PropertyToID("_GB_Rim"),
                            HazeId = Shader.PropertyToID("_GB_Haze"), FogId = Shader.PropertyToID("_GB_Fog"),
                            SunId = Shader.PropertyToID("_GB_SunDir"), PartyId = Shader.PropertyToID("_GB_PartyDir"),
                            MirrorId = Shader.PropertyToID("_GB_Mirror");

        // the palette, day and night
        static readonly Color DaySky = new Color(.38f, .6f, 1f), DayHor = new Color(.96f, .76f, .9f), Dusk = new Color(1f, .58f, .55f),
                              NightSky = new Color(.06f, .035f, .16f), NightHor = new Color(.22f, .1f, .34f);

        void Awake()
        {
            I = this;
            Shader.SetGlobalColor("_GB_SkyDay", DaySky);
            Shader.SetGlobalColor("_GB_SkyDayH", DayHor);
            Shader.SetGlobalColor("_GB_SkyDusk", Dusk);
            Shader.SetGlobalColor("_GB_SkyNight", NightSky);
            Shader.SetGlobalColor("_GB_SkyNightH", NightHor);
            Shader.SetGlobalVector("_GB_Wave", new Vector4(0, 0, 0, 99));
            if (skybox) RenderSettings.skybox = skybox;
            Apply();
        }
        void Update()
        {
            if (Freeze >= 0) time = Freeze;
            else time = (time + Time.deltaTime / DayLength) % 1;
            Apply();
        }
        /// Puts the sun over a direction at a time of day: 0 noon, .25 dusk, .5 midnight.
        public void SetLocal(Vector3 at, float t)
        {
            // find the orbit time whose sun is that far from overhead at `at`
            float best = 0, bd = 9;
            for (int k = 0; k < 720; k++)
            {
                float tt = k / 720f;
                float x = Vector3.Dot(Orbit(tt), at.normalized);
                float want = Mathf.Cos(t * Mathf.PI * 2);
                float sign = Vector3.Dot(Vector3.Cross(Orbit(tt), Orbit(tt + .01f)), at) > 0 ? 1 : -1;
                float d = Mathf.Abs(x - want) + (t % 1 < .5f ? (sign > 0 ? 0 : .5f) : (sign < 0 ? 0 : .5f));
                if (d < bd) { bd = d; best = tt; }
            }
            time = best;
            Apply();
        }
        /// The sun's direction at orbit time t. The path runs close over the Base pole, so home gets a high noon and a dark
        /// midnight, and leans a little so the far stations see long sunsets.
        public static Vector3 Orbit(float t)
        {
            float a = t * Mathf.PI * 2;
            return Quaternion.Euler(14, 30, 0) * new Vector3(Mathf.Cos(a), Mathf.Sin(a), 0);
        }
        public void Apply()
        {
            SunDir = Orbit(time);
            var cam = Camera.main;
            Vector3 p = cam ? cam.transform.position : Vector3.up * 152;
            var up = p.normalized;
            Local = Vector3.Dot(up, SunDir);
            float day = Smooth(-.18f, .25f, Local);
            Night = 1 - day;
            float dusk = Mathf.Exp(-Local * Local * 14);
            float alt = Mathf.Clamp01((p.magnitude - Planet.R - 25) / 260);
            if (sun)
            {
                sun.transform.rotation = Quaternion.LookRotation(-SunDir, Vector3.up);
                // sunlight goes warm at dusk; at night a cool moonlight from the Party Planet keeps things readable
                var dc = Color.Lerp(new Color(1f, .96f, .9f), new Color(1f, .7f, .6f), dusk * .8f);
                float k = Smooth(-.08f, .15f, Local);
                sun.color = dc;
                sun.intensity = Mathf.Lerp(0, 1.1f, k) + alt * .6f;
                sun.shadowStrength = Mathf.Lerp(.35f, .85f, k);
            }
            Color sky = Color.Lerp(new Color(.2f, .14f, .42f), new Color(.62f, .74f, 1f), day);
            Color hor = Color.Lerp(new Color(.34f, .2f, .5f), new Color(1f, .86f, .9f), day);
            hor = Color.Lerp(hor, Dusk, dusk * .4f);
            Color ground = Color.Lerp(new Color(.24f, .16f, .34f), new Color(.75f, .66f, .62f), day);
            Color rim = Color.Lerp(new Color(.55f, .45f, 1f), new Color(1f, .82f, .92f), day) * Mathf.Lerp(.55f, .35f, day);
            Color haze = Color.Lerp(Color.Lerp(NightHor, NightSky, .3f), Color.Lerp(DayHor, DaySky, .35f), day);
            haze = Color.Lerp(haze, Dusk, dusk * .3f);
            haze = Color.Lerp(haze, new Color(.05f, .03f, .12f), alt);
            // the hemisphere fill is kept well under the sun so pastels keep their colour at noon
            const float fill = .55f;
            Shader.SetGlobalColor(SkyId, sky.linear * fill);
            Shader.SetGlobalColor(HorId, hor.linear * fill);
            Shader.SetGlobalColor(GroundId, ground.linear * fill);
            Shader.SetGlobalColor(RimId, rim.linear);
            Shader.SetGlobalColor(HazeId, haze.linear);
            // fog starts past the near horizon and thins out in orbit; glitter glows at night
            Shader.SetGlobalVector(FogId, new Vector4(Mathf.Lerp(45, 400, alt), Mathf.Lerp(.012f, .0008f, alt), Night, Night * .55f + mirror * .5f));
            Shader.SetGlobalVector(SunId, SunDir);
            Shader.SetGlobalVector(PartyId, new Vector4(PartyDir.x, PartyDir.y, PartyDir.z, partyGlow));
            Shader.SetGlobalFloat(MirrorId, mirror);
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = sky;
            RenderSettings.ambientEquatorColor = hor;
            RenderSettings.ambientGroundColor = ground;
        }
        static float Smooth(float a, float b, float x)
        {
            float t = Mathf.Clamp01((x - a) / (b - a));
            return t * t * (3 - 2 * t);
        }
        /// A ripple of light runs out over the ground from a just-finished plot.
        public static void Wave(Vector3 at) => Shader.SetGlobalVector("_GB_Wave", new Vector4(at.x, at.y, at.z, 0));
        void LateUpdate()
        {
            var w = Shader.GetGlobalVector("_GB_Wave");
            if (w.w < 5)
            {
                w.w += Time.deltaTime;
                Shader.SetGlobalVector("_GB_Wave", w);
            }
        }
    }
}
