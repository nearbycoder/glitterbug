using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// Recorded lines. A clip is found by the text it speaks, so the words on screen and the words you hear can't drift apart.
    /// A line that was never recorded still moves the mouth for as long as it takes to read.
    public static class Voice
    {
        static AudioSource src;
        static readonly Dictionary<string, AudioClip> clips = new Dictionary<string, AudioClip>();
        static readonly float[] buf = new float[256];
        static float until;
        /// "mop" (the supervisor) or "tannoy" (the Party Planet).
        public static string Who
        {
            get => Mime ?? who;
        private
            set => who = value;
        }
        static string who = "mop";

        /// Small stable hash, also computed by art/audio/voices.py.
        public static string Id(string text)
        {
            uint h = 2166136261;
            foreach (char c in text)
                if (char.IsLetterOrDigit(c) && c < 128) h = (h ^ char.ToLowerInvariant(c)) * 16777619;
            return h.ToString("x8");
        }
        /// Speaks a line and returns how long it lasts, or 0 if it was never recorded.
        public static float Say(string text, string who = "mop")
        {
            Stop();
            Who = who;
            string id = Id(text);
            if (!clips.TryGetValue(id, out var c)) clips[id] = c = Resources.Load<AudioClip>("Voice/" + id);
            if (!c)
            {
                until = Time.unscaledTime + text.Length / 46f;
                return 0;
            }
            if (!src)
            {
                src = new GameObject("Voice").AddComponent<AudioSource>();
                src.priority = 0;
                src.ignoreListenerPause = true;
            }
            src.clip = c;
            src.volume = Settings.Voice;
            Sfx.WhenReady(src);
            float length =
                c.length > 0 ? c.length : text.Length / 13f; // browsers don't know the length until the clip has loaded
            until = Time.unscaledTime + length;
            return length;
        }
        public static void Stop()
        {
            until = 0;
            if (src) src.Stop();
        }
        /// Filming: this character's mouth moves, without any sound.
        public static string Mime;
        public static System.Func<float> Lips;
        public static bool Talking => Mime != null || src && src.isPlaying || Time.unscaledTime < until;
        /// How open the mouth should be right now, 0 to 1.
        public static float Mouth()
        {
            if (!Talking) return 0;
            if (Lips != null) return Lips();
            if (Mime == null && src && src.isPlaying && Application.platform != RuntimePlatform.WebGLPlayer)
            {
                src.GetOutputData(buf, 0);
                float s = 0;
                foreach (var v in buf) s += v * v;
                return Mathf.Clamp01(Mathf.Sqrt(s / buf.Length) * 7 / Mathf.Max(.05f, src.volume));
            }
            // Browsers won't share the sound, so mumble along at talking speed.
            float t = Mime != null ? Time.time : Time.unscaledTime;
            return Mathf.Clamp01(Mathf.Sin(t * 21) * .45f + Mathf.Sin(t * 13.3f) * .35f + .25f);
        }
    }
}
