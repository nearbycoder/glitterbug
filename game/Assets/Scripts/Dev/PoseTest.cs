using System.Collections;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.UIElements;

namespace GB
{
    /// `Glitterbug -posetest <folder>`: plays a fresh shift in a throwaway save, holds each tool carried, sweeping while
    /// looking ahead and down, and at the top of a jump, and saves a screenshot of each plus `arms.txt` (how far each hand is
    /// from its elbow, which should barely change). Then it quits. Your own save is never touched.
    public class PoseTest : MonoBehaviour
    {
        string dir;
        readonly StringBuilder log = new StringBuilder();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Boot()
        {
            int i = System.Array.IndexOf(Cli.Args, "-posetest");
            if (i < 0 || i + 1 >= Cli.Args.Length) return;
            var dir = Path.GetFullPath(Cli.Args[i + 1]);
            Directory.CreateDirectory(dir);
            Game.TestDir = Path.Combine(dir, "save");
            Application.runInBackground = true;  // keep playing when the window isn't in front
            AudioListener.volume = 0;  // test runs are silent
            var g = new GameObject("PoseTest");
            DontDestroyOnLoad(g);
            g.AddComponent<PoseTest>().dir = dir;
        }

        IEnumerator Start()
        {
            while (!Ui.I || !Game.I || !Player.I || !Tools.I) yield return null;
            yield return Wait(2);
            Debug.Log("[posetest] starting a shift");
            Ui.I.StartGame(false);
            yield return Wait(3);
            Ui.I.Open(null);
            var S = Game.I.S;
            S.money = 1e7;
            In.Bot = true;
            yield return MenuTest();
            for (int t = 0; t < Content.Tools.Count; t++)
            {
                var def = Content.Tools[t];
                if (def.build) continue;
                if (!S.Has(def.id)) Game.I.BuyTool(t);
                if (!S.Has(def.id)) continue;
                Tools.I.Equip(t);
                Debug.Log("[posetest] " + def.id);
                In.bFire = false;
                yield return Wait(1);
                yield return Snap(def.id + "_carry", 5);
                foreach (var pitch in new[] { 5f, 40f, 70f })
                {
                    Player.I.pitch = pitch;
                    In.bFire = true;
                    yield return Wait(1.4f);
                    yield return Snap($"{def.id}_sweep{pitch:0}", pitch);
                }
                // jump while sweeping, and catch the top of it
                Player.I.pitch = 30;
                yield return Wait(.6f);
                In.bJump = true;
                yield return Wait(.12f);
                In.bJump = false;
                float best = 0, at = Time.time;
                while (Time.time - at < 1.5f)
                {
                    var p = Player.I.transform.position;
                    float air = p.magnitude - Planet.Ground(p).magnitude;
                    if (air > best) best = air;
                    else if (best > .3f) break;
                    yield return null;
                }
                yield return Snap($"{def.id}_jump", 30, $" {best:0.00} m up");
                In.bFire = false;
                yield return Wait(1.2f);
            }
            In.Bot = false;
            File.WriteAllText(Path.Combine(dir, "arms.txt"), log.ToString());
            Application.Quit();
        }

        /// Buys an upgrade and flips a tab in the locker, filming the frames straight after: the screen should not blink.
        IEnumerator MenuTest()
        {
            Debug.Log("[posetest] menus");
            Ui.I.Open("locker");
            yield return Wait(1.5f);
            yield return Frames("menu_open", 1);
            var presses = new[] { "u-bins", "u-bins", "tab-body", "u-boots" };
            for (int k = 0; k < presses.Length; k++)
            {
                var press = presses[k];
                var e = Ui.I.doc.rootVisualElement.Q(press);
                if (e?.userData is Nav n && n.act != null) n.act();
                else Debug.Log("[posetest] no " + press);
                yield return Frames($"menu{k}_{press}", 4);
                yield return Wait(.6f);
            }
            yield return Frames("menu_end", 1);
            Ui.I.Open(null);
            yield return Wait(1);
        }

        IEnumerator Frames(string name, int n)
        {
            for (int i = 0; i < n; i++)
            {
                yield return new WaitForEndOfFrame();
                var tex = ScreenCapture.CaptureScreenshotAsTexture();
                File.WriteAllBytes(Path.Combine(dir, $"{name}_{i}.png"), tex.EncodeToPNG());
                Destroy(tex);
            }
        }

        IEnumerator Snap(string name, float pitch, string note = "")
        {
            Player.I.pitch = pitch;
            yield return new WaitForEndOfFrame();
            log.AppendLine($"{name}: right arm {ViewModel.ArmLen:0.00}, left {ViewModel.ArmLenL:0.00}{note}");
            Shot.Take(Path.Combine(dir, name + ".png"), 960, 540, 2);
        }

        static IEnumerator Wait(float s)
        {
            float t = Time.realtimeSinceStartup + s;
            while (Time.realtimeSinceStartup < t) yield return null;
        }
    }
}
