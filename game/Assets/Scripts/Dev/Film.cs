using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Random = UnityEngine.Random;

namespace GB
{
    /// Films the trailer from inside the running game: `Film.Begin(folder, "A,B", draft)`. The shots are in Film.Shots.cs.
    /// Time is slowed down so several moments are drawn and averaged into every frame, which gives real motion blur.
    /// Each clip comes with a list of the sounds the game made, so the mix can put them back in time with the picture.
    [DefaultExecutionOrder(30001)]
    public partial class Film : MonoBehaviour
    {
        const int Fps = 30;
        public static string Status = "";
        string dir;
        string[] only;
        bool draft;
        int wide = 1920, high = 1080, sub, open;

        class Key
        {
            public float t, fov, roll;
            public Vector3 p, at, up;
        }
        readonly List<Key> keys = new List<Key>();
        float clock, shake, hand;
        Func<(Vector3 p, Vector3 at, float fov)> follow;
        bool rolling, hud, free;
        int tick;
        string sounds;

        RenderTexture rt, sum, fin;
        Material add, over;
        Texture2D back;
        Process ffmpeg;
        Camera cam;
        Transform camHome;
        class Stage : MonoBehaviour
        {
        }
        Stage stage;

        public static string Begin(string folder, string shots = null, bool draft = false)
        {
            if (FindFirstObjectByType<Film>()) return "already filming";
            Directory.CreateDirectory(folder);
            var f = new GameObject("Film").AddComponent<Film>();
            f.dir = folder;
            f.only = string.IsNullOrEmpty(shots) ? null : shots.Split(',');
            f.draft = draft;
            Status = "starting";
            return "ok";
        }

        IEnumerator Start()
        {
            Game.NoSave = true;
            Application.runInBackground = true;
            AudioListener.volume = 0;
            if (draft) (wide, high) = (960, 540);
            cam = Player.I.cam;
            camHome = cam.transform.parent;
            stage = gameObject.AddComponent<Stage>();
            rt = new RenderTexture(wide, high, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            fin = new RenderTexture(rt.descriptor);
            sum = new RenderTexture(wide, high, 0, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear);
            back = new Texture2D(wide, high, TextureFormat.RGBA32, false);
            add = new Material(Shader.Find("Hidden/GB/Film"));
            over = new Material(Shader.Find("Hidden/GB/Over"));
            if (FindFirstObjectByType<AutoQuality>() is AutoQuality aq) aq.enabled = false;
            if (GraphicsSettings.currentRenderPipeline is UniversalRenderPipelineAsset urp) urp.renderScale = draft ? 1 : 1.5f;
            Shot.On = true;
            In.Bot = true;
            Sfx.Heard = (n, v, p) => Note($"{n} {v:0.###} {p:0.###}");
            yield return Prepare();
            var list = Shots().ToList();
            foreach (var (name, secs, play) in list)
            {
                if (only != null && !only.Any(o => name.StartsWith(o))) continue;
                Status = "filming " + name;
                yield return Roll(name, secs, play);
            }
            Done();
            Status = "done";
            Destroy(gameObject);
        }
        void Done()
        {
            Sfx.Heard = null;
            In.Bot = false;
            Shot.On = false;
            Shot.UiOff();
            Time.captureDeltaTime = 0;
            AudioListener.volume = 1;
            Sky.Freeze = -1;
            Home();
            cam.targetTexture = null;
            cam.ResetAspect();
            Player.I.enabled = Tools.I.enabled = true;
            ViewModel.I.gameObject.SetActive(true);
        }
        void OnDestroy()
        {
            if (rolling) Done();
        }
        void Note(string s)
        {
            if (rolling && clock >= 0) sounds += clock.ToString("0.000", CultureInfo.InvariantCulture) + " " + s + "\n";
        }

        IEnumerator Roll(string name, float secs, Func<IEnumerator> play)
        {
            Reset();
            for (int i = 0; i < 3; i++) yield return null;
            Random.InitState(7);
            clock = -.6f; // a moment for everything to settle
            tick = 0;
            sounds = "";
            (sub, open) = draft ? (1, 1) : (4, 3);
            Time.captureDeltaTime = 1f / (Fps * sub);
            stage.StartCoroutine(play());
            yield return null;
            if (hud) Shot.UiOn(wide, high);
            Player.Cut(cam);
            ffmpeg = Process.Start(new ProcessStartInfo(
                "ffmpeg", $"-v error -y -f rawvideo -pix_fmt rgba -s {wide}x{high} -r {Fps} -i - -vf vflip,format=yuv420p " +
                          $"-c:v libx264 -preset veryfast -crf {(draft ? 26 : 12)} \"{Path.Combine(dir, name + ".mp4")}\"") {
                UseShellExecute = false, RedirectStandardInput = true, CreateNoWindow = true
            });
            // the camera keeps rendering as usual (the game reads Camera.main for its fog, detail and sound), but into
            // our texture; each LateUpdate adds the picture drawn at the end of the frame before
            cam.targetTexture = rt;
            cam.aspect = wide / (float)high;
            rolling = true;
            while (clock < secs) yield return null;
            rolling = false;
            cam.targetTexture = null;
            cam.ResetAspect();
            stage.StopAllCoroutines();
            ffmpeg.StandardInput.Close();
            ffmpeg.WaitForExit();
            File.WriteAllText(Path.Combine(dir, name + ".txt"), sounds);
            Time.captureDeltaTime = 0;
            Shot.UiOff();
            UnityEngine.Debug.Log($"GB filmed {name} {secs}s");
        }

        // ---------------- every moment ----------------
        void Update()
        {
            if (!rolling && clock >= 0) return;
            clock += Time.deltaTime;
        }
        void Pose()
        {
            int i = 0;
            while (i < keys.Count - 2 && clock > keys[i + 1].t) i++;
            Key K(int k) => keys[Mathf.Clamp(k, 0, keys.Count - 1)];
            Key a = K(i), b = K(i + 1), y = K(i - 1), z = K(i + 2);
            float u = b.t > a.t ? Mathf.Clamp01((clock - a.t) / (b.t - a.t)) : 0;
            if (keys.Count == 2) u = Mathf.Lerp(u, Mathf.SmoothStep(0, 1, u), .6f); // a move between two points starts and ends softly
            Vector3 C(Vector3 p0, Vector3 p1, Vector3 p2, Vector3 p3) =>
                .5f * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (3 * p1 - p0 - 3 * p2 + p3) * u * u * u);
            Vector3 p = C(y.p, a.p, b.p, z.p), at = C(y.at, a.at, b.at, z.at);
            var up = Vector3.Lerp(a.up == default ? p.normalized : a.up, b.up == default ? p.normalized : b.up, u);
            Aim(p, at, up, Mathf.Lerp(a.fov, b.fov, u), Mathf.Lerp(a.roll, b.roll, u));
        }
        void Aim(Vector3 p, Vector3 at, Vector3 up, float fov, float roll = 0)
        {
            float t = clock * 1.1f;
            Vector3 N(float s, float f) => new Vector3(Mathf.PerlinNoise(t * f, s) - .5f, Mathf.PerlinNoise(s, t * f) - .5f,
                                                       Mathf.PerlinNoise(t * f, s + 9) - .5f);
            p += N(3, .8f) * hand * .25f;
            shake = Mathf.MoveTowards(shake, 0, Time.deltaTime * 1.2f);
            var e = N(1, 1) * hand * 3 + N(5, 13) * shake * shake * 9;
            var f = at - p;
            if (Mathf.Abs(Vector3.Dot(f.normalized, up.normalized)) > .98f) up = Vector3.Cross(f, Vector3.right);
            cam.transform.SetPositionAndRotation(p, Quaternion.LookRotation(f, up) * Quaternion.Euler(e.x, e.y, roll + e.z * .6f));
            cam.fieldOfView = fov;
        }
        void LateUpdate()
        {
            if (!add) return;
            if ((rolling || clock < 0) && free)
            {
                if (keys.Count > 0) Pose();
                if (follow != null)
                {
                    var (p, at, f) = follow();
                    Aim(p, at, p.normalized, f);
                }
            }
            if (rolling || clock < 0)
            {
                Ui.I.Quiet(true);
                Hush();
            }
            if (!rolling || clock < 0) return;
            int k = tick++ % sub;
            if (k >= open) return;
            add.SetFloat("_K", 1f / open);
            add.SetFloat("_Dst", k == 0 ? 0 : 1);
            Graphics.Blit(rt, sum, add);
            if (k < open - 1) return;
            add.SetFloat("_K", 1);
            add.SetFloat("_Dst", 0);
            Graphics.Blit(sum, fin, add);
            if (hud) Shot.Overlay(fin);
            RenderTexture.active = fin;
            back.ReadPixels(new Rect(0, 0, wide, high), 0, 0);
            RenderTexture.active = null;
            var d = back.GetRawTextureData();
            ffmpeg.StandardInput.BaseStream.Write(d, 0, d.Length);
            foreach (var h in AudioHandle.All)
                if (h.s && h.s.isPlaying && h.volume > .01f) Note($"~{h.s.clip.name} {h.volume:0.###} {h.pitch:0.###}");
        }
    }
}
