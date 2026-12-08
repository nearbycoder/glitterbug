using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace GB
{
    /// Phones and tablets, in the app or in a browser. They get their own graphics level, less hidden detail in the money,
    /// and a picture no larger than their chip can draw sixty times a second.
    /// Start the desktop game with `-gb-phone` to see what they see.
    public static class Lite
    {
        public static readonly bool On = Application.isMobilePlatform || System.Array.IndexOf(Cli.Args, "-gb-phone") > 0;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Boot()
        {
            if (!On) return;
            int level = System.Array.IndexOf(QualitySettings.names, "Phone");
            if (level >= 0) QualitySettings.SetQualityLevel(level, true);
            // Apple's phones run games at 30 unless asked. Browsers pick the speed themselves.
            if (Application.platform == RuntimePlatform.WebGLPlayer) return;
            Application.targetFrameRate = 60;
            // A normal phone is always held sideways. A tablet or a folding phone is nearly square, so either way up works.
            float a = Screen.width, b = Screen.height;
            Screen.autorotateToPortrait = Screen.autorotateToPortraitUpsideDown = Mathf.Max(a, b) < Mathf.Min(a, b) * 1.7f;
        }

        /// The phone level smooths edges with the chip's own multisampling, and URP won't run its temporal smoothing beside
        /// that: it turns it off itself, and says so in the log every frame.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Edges()
        {
            if (!On) return;
            foreach (var c in Object.FindObjectsByType<UniversalAdditionalCameraData>(FindObjectsSortMode.None))
                if (c.antialiasing == AntialiasingMode.TemporalAntiAliasing) c.antialiasing = AntialiasingMode.None;
        }
    }
}
