using System.IO;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace GB
{
    /// Developer capture helper: renders the main camera to a PNG from any context (works in batch mode).
    public static class Shot
    {
        /// True while a capture is rendering (AutoQuality holds still).
        public static bool On;
        /// Runs an action at the very end of this frame's LateUpdate, after every instanced draw has been issued, so a
        /// capture taken there includes particles, robots and rocks.
        public static void Later(System.Action a)
        {
            if (!runner) runner = new GameObject("ShotRunner") { hideFlags = HideFlags.HideAndDontSave }.AddComponent<Runner>();
            runner.queue.Enqueue(a);
        }
        static Runner runner;
        [DefaultExecutionOrder(30000)]
        class Runner : MonoBehaviour
        {
            public readonly System.Collections.Generic.Queue<System.Action> queue = new System.Collections.Generic.Queue<System.Action>();
            void LateUpdate()
            {
                while (queue.Count > 0) queue.Dequeue()();
            }
        }
        static RenderTexture ui;
        /// Redirects the UI panel into a texture so batch-mode captures include it.
        public static void UiOn(int w = 1600, int h = 900)
        {
            var ps = Ui.I.doc.panelSettings;
            ui = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            ui.Create();
            ps.targetTexture = ui;
            ps.clearColor = true;
            ps.colorClearValue = Color.clear;
        }
        public static void UiOff()
        {
            Ui.I.doc.panelSettings.targetTexture = null;
            Ui.I.doc.panelSettings.clearColor = false;
            ui = null;
        }
        public static void Overlay(RenderTexture onto)
        {
            if (ui) Graphics.Blit(ui, onto, new Material(Shader.Find("Hidden/GB/Over")));
        }
        public static string Take(string path, int w = 1600, int h = 900, int warm = 10)
        {
            var cam = Camera.main;
            if (!cam) return "no camera";
            On = true;
            int ow = w, oh = h;
            w *= 2;
            h *= 2;
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            rt.Create();
            var old = cam.targetTexture;
            cam.targetTexture = rt;
            cam.aspect = w / (float)h;
            Player.Cut(cam);
            for (int i = 0; i < warm; i++) cam.Render(); // let TAA converge
            var sm = RenderTexture.GetTemporary(ow, oh, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            rt.filterMode = FilterMode.Bilinear;
            Graphics.Blit(rt, sm);
            if (ui) Graphics.Blit(ui, sm, new Material(Shader.Find("Hidden/GB/Over")));
            w = ow;
            h = oh;
            var prev = RenderTexture.active;
            RenderTexture.active = sm;
            var t = new Texture2D(w, h, TextureFormat.RGB24, false);
            t.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            t.Apply();
            RenderTexture.active = prev;
            RenderTexture.ReleaseTemporary(sm);
            cam.targetTexture = old;
            File.WriteAllBytes(path, t.EncodeToPNG());
            Object.DestroyImmediate(t);
            rt.Release();
            On = false;
            return path;
        }

        /// Average milliseconds for the graphics card to draw one full frame at this size.
        public static float Cost(int w, int h, int frames = 60)
        {
            var cam = Camera.main;
            var old = cam.targetTexture;
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var dot = new Texture2D(1, 1, TextureFormat.RGB24, false);
            cam.targetTexture = rt;
            void Wait()
            {
                RenderTexture.active = rt;
                dot.ReadPixels(new Rect(0, 0, 1, 1), 0, 0);
                RenderTexture.active = null;
            }
            for (int i = 0; i < 10; i++) cam.Render();
            Wait();
            float t = Time.realtimeSinceStartup;
            for (int i = 0; i < frames; i++) cam.Render();
            Wait();
            t = (Time.realtimeSinceStartup - t) * 1000 / frames;
            cam.targetTexture = old;
            rt.Release();
            return t;
        }
    }
}
