using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace GB
{
    /// Keeps the game smooth. When frames keep taking too long, the picture is drawn a little smaller and with fewer little flowers,
    /// one step at a time, and after a good while it tries going back up. A step down that does not help is undone: the screen
    /// itself may only run at 30.
    public class AutoQuality : MonoBehaviour
    {
        static readonly float[] Scale = { 1, .88f, .77f, .67f, .58f }, Detail = { 1, .85f, .72f, .6f, .5f };
        const float Slow = 1 / 47f;
        /// The most pixels a phone should draw for the room. Menus and text are always drawn at full size on top.
        static float PhonePixels => Application.platform == RuntimePlatform.WebGLPlayer ? 1.45e6f : 1.8e6f;

        public static int Step { get; private set; }
        /// Detail for things drawn by the thousand (flowers, tufts): 1 full .. .5 sparse.
        public static float Quality = 1;
        static float fullScale = -1;
        static UniversalRenderPipelineAsset Rp => GraphicsSettings.currentRenderPipeline as UniversalRenderPipelineAsset;

        float time, wait = 5;
        int frames, width, height;

        void Start()
        {
            // full size is always 1: reading it back from the asset would compound earlier step-downs (the editor keeps them)
            fullScale = 1;
            if (Lite.On) wait = 2;
            Apply();
        }
        void Update()
        {
            if (Screen.width != width || Screen.height != height) Apply(); // turned, unfolded, or a new window size
            float dt = Time.unscaledDeltaTime;
            if (In.Bot || Shot.On || !Application.isFocused || dt > .25f)
            {
                time = frames = 0;
                return;
            }
            if ((wait -= dt) > 0) return;
            time += dt;
            frames++;
            if (time < 2) return;
            if (Judge(time / frames))
            {
                wait = .5f;
                Apply();
            }
            time = frames = 0;
        }

        static float before;
        static int rest, good, patience = 20;
        static bool tried;
        /// Takes the average frame time over two seconds and says whether the quality changed.
        public static bool Judge(float frame)
        {
            if (before > 0)
            {
                bool helped = frame <= before * .95f;
                before = 0;
                if (!helped)
                {
                    Step--;
                    rest = 45; // a minute and a half: a phone that has warmed up by then may need it after all
                    return true;
                }
            }
            if (rest > 0)
            {
                rest--;
                return false;
            }
            if (frame < Slow)
            {
                if (tried && good > 3) tried = false;
                if (++good < patience || Step == 0) return false;
                good = 0;
                tried = true;
                Step--;
                return true;
            }
            good = 0;
            if (Step >= Scale.Length - 1) return false;
            if (tried)
            {
                // It only just coped before, so leave it longer next time.
                tried = false;
                patience = Mathf.Min(patience * 2, 300);
            }
            else
                before = frame;
            Step++;
            return true;
        }
        public static void Forget()
        {
            Step = rest = good = 0;
            patience = 20;
            before = 0;
            tried = false;
        }
        /// For tests: the share of the pixels still drawn.
        public static float Pixels => Scale[Step] * Scale[Step];
        void Apply()
        {
            width = Screen.width;
            height = Screen.height;
            if (Rp) Rp.renderScale = fullScale * Scale[Step] * Fit(width, height);
            Quality = Detail[Step];
        }
        /// Modern phone screens have far more pixels than their chips can fill with a busy room.
        public static float Fit(float w, float h) => Lite.On ? Mathf.Clamp(Mathf.Sqrt(PhonePixels / (w * h)), .35f, 1) : 1;
        void OnDestroy()
        {
            if (Rp && fullScale > 0) Rp.renderScale = fullScale;
        }
    }
}
