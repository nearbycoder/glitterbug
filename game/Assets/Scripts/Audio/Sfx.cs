using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// A sound that keeps going while something runs (sweeping, driving, jetpack). Set it every frame and it follows smoothly.
    public class AudioHandle
    {
        public static readonly List<AudioHandle> All = new List<AudioHandle>();
        public AudioSource s;
        public float volume, pitch = 1;

        public void Set(float toVolume, float toPitch)
        {
            if (!s) return;
            float dt = Time.unscaledDeltaTime;
            volume = Mathf.Lerp(volume, toVolume, 1 - Mathf.Exp(-12 * dt));
            pitch = Mathf.Lerp(pitch, toPitch, 1 - Mathf.Exp(-8 * dt));
            s.volume = volume * Settings.Sfx;
            s.pitch = pitch;
            if (volume > .003f && !s.isPlaying) s.Play();
            else if (volume < .003f && s.isPlaying) s.Pause();
        }
    }

    /// Sound effects and music. Clips live in Resources/Audio; name_1, name_2... are variations picked at random.
    public class Sfx : MonoBehaviour
    {
        static Sfx I;
        static readonly Dictionary<string, AudioClip[]> clips = new Dictionary<string, AudioClip[]>();
        static readonly Dictionary<string, float> last = new Dictionary<string, float>();
        readonly AudioSource[] pool = new AudioSource[28];
        int next;
        AudioHandle sweep, jet, wind, drive, amb;

        void Awake()
        {
            I = this;
            AudioHandle.All.Clear();
            Music = "";
            for (int i = 0; i < pool.Length; i++) pool[i] = Source(false);
            now = Source(true);
            before = Source(true);
            if (Application.platform == RuntimePlatform.WebGLPlayer) Resources.LoadAll<AudioClip>("Audio");
            sweep = Loop("sweep_loop");
            jet = Loop("jet_loop");
            wind = Loop("wind_loop");
            drive = Loop("drive_loop");
            amb = Loop("amb_day");
        }
        AudioSource Source(bool loop)
        {
            var s = gameObject.AddComponent<AudioSource>();
            s.playOnAwake = false;
            s.loop = loop;
            s.volume = 0;
            return s;
        }
        public static System.Action<string, float, float> Heard;
        static AudioClip[] Get(string name)
        {
            if (clips.TryGetValue(name, out var found)) return found;
            var l = new List<AudioClip>();
            var one = Resources.Load<AudioClip>("Audio/" + name);
            if (one) l.Add(one);
            for (int i = 1; i < 7; i++)
            {
                var c = Resources.Load<AudioClip>($"Audio/{name}_{i}");
                if (!c) break;
                l.Add(c);
            }
            return clips[name] = l.ToArray();
        }
        public static void Play(string name, float volume = 1, float vary = .04f, float pitch = 1)
        {
            if (!I) return;
            var c = Get(name);
            if (c.Length == 0) return;
            float t = Time.unscaledTime;
            if (last.TryGetValue(name, out var before) && t - before < .035f) return;
            last[name] = t;
            var s = I.pool[I.next++ % I.pool.Length];
            s.clip = c[Random.Range(0, c.Length)];
            s.volume = volume * Settings.Sfx;
            s.pitch = pitch * Random.Range(1 - vary, 1 + vary);
            s.panStereo = 0;
            s.Play();
            Heard?.Invoke(s.clip.name, volume, s.pitch);
        }
        /// A sound from somewhere in the world: quieter with distance, panned to its side.
        public static void Play(string name, float volume, float vary, Vector3 at)
        {
            var cam = Camera.main;
            if (!cam)
            {
                Play(name, volume, vary);
                return;
            }
            var d = at - cam.transform.position;
            float k = Mathf.Clamp01(1 - (d.magnitude - 4) / 45f);
            if (k <= .01f) return;
            Play(name, volume * k * k, vary);
            var s = I ? I.pool[(I.next - 1 + I.pool.Length) % I.pool.Length] : null;
            if (s) s.panStereo = Mathf.Clamp(Vector3.Dot(d.normalized, cam.transform.right), -1, 1) * .6f;
        }
        public static AudioHandle Loop(string name)
        {
            var h = new AudioHandle();
            if (!I) return h;
            var c = Get(name);
            if (c.Length == 0) return h;
            AudioHandle.All.Add(h);
            h.s = I.Source(true);
            h.s.clip = c[0];
            return h;
        }
        public static void WhenReady(AudioSource s, float patience = 3)
        {
            if (I) I.StartCoroutine(Wait(s, s.clip, patience));
        }
        static IEnumerator Wait(AudioSource s, AudioClip c, float patience)
        {
            if (c.loadState == AudioDataLoadState.Unloaded) c.LoadAudioData();
            for (float t = 0; t < patience && s && s.clip == c; t += Time.unscaledDeltaTime)
            {
                if (c.loadState == AudioDataLoadState.Loaded)
                {
                    s.Play();
                    yield break;
                }
                yield return null;
            }
        }

        // ---------------- music ----------------
        /// What should be playing: "menu", "game", "finale" or nothing.
        public static string Music = "";
        AudioSource now, before;
        string playing = "";
        float nightK;
        static AudioClip Track(string name) => Resources.Load<AudioClip>("Audio/music_" + name);
        string Wanted()
        {
            if (Music != "game") return Music;
            // day and night have their own tunes; switch with a little lag so dusk doesn't flicker
            float n = Sky.I ? Sky.I.Night : 0;
            nightK = Mathf.MoveTowards(nightK, n > .6f ? 1 : n < .4f ? 0 : nightK, Time.unscaledDeltaTime * .2f);
            return nightK > .5f ? "night" : "day";
        }
        void Update()
        {
            float dt = Time.unscaledDeltaTime;
            bool live = Time.timeScale > 0 && Game.I && Game.I.playing && !In.Menu;
            var p = Player.I;
            sweep.Set(live && Tools.I ? Tools.I.sweepAmt * .55f : 0, Tools.I ? .9f + Tools.I.sweepAmt * .2f : 1);
            jet.Set(live && p && p.jetting ? .6f : 0, 1);
            wind.Set(live && p && !p.grounded && !p.Driving ? Mathf.Clamp01(Mathf.Abs(p.upVel) / 8) * .4f : 0, 1);
            drive.Set(live && Vehicles.I && Vehicles.I.driving != null ? .25f + Vehicles.I.Speed01 * .45f : 0, .8f + (Vehicles.I ? Vehicles.I.Speed01 * .6f : 0));
            amb.Set(live ? .35f * (Sky.I ? 1 - Sky.I.Night * .5f : 1) : 0, 1);
            string want = Wanted();
            if (want != playing)
            {
                playing = want;
                (now, before) = (before, now);
                now.clip = want == "" ? null : Track(want);
                now.volume = 0;
                if (now.clip) WhenReady(now, 60);
                else now.Stop();
            }
            float loud = Settings.Music * (Voice.Talking ? .45f : 1);
            now.volume = Mathf.MoveTowards(now.volume, loud, dt * .4f);
            before.volume = Mathf.MoveTowards(before.volume, 0, dt * .4f);
            if (before.volume > 0 || !before.clip) return;
            before.Stop();
            if (Application.platform == RuntimePlatform.WebGLPlayer && before.clip != now.clip) before.clip.UnloadAudioData();
            before.clip = null;
        }
    }
}
