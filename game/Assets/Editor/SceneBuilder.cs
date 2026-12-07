using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;

namespace GB.EditorTools
{
    /// Builds Assets/Scenes/Game.unity from scratch. Everything on Pompom is made at runtime from the models list, so the scene
    /// only holds the systems, the camera, the light and the materials.
    public static partial class SceneBuilder
    {
        public static Material Mat(string path, string shader, System.Action<Material> init = null)
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!m)
            {
                m = new Material(Shader.Find(shader));
                AssetDatabase.CreateAsset(m, path);
            }
            m.shader = Shader.Find(shader);
            m.enableInstancing = true;
            init?.Invoke(m);
            EditorUtility.SetDirty(m);
            return m;
        }
        static Transform Node(string n, Transform p, Vector3 pos)
        {
            var t = new GameObject(n).transform;
            t.SetParent(p, false);
            t.localPosition = pos;
            return t;
        }

        [MenuItem("Glitterbug/Build Game Scene")]
        public static void BuildGame()
        {
            System.IO.Directory.CreateDirectory("Assets/Scenes");
            System.IO.Directory.CreateDirectory("Assets/Settings");
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene);
            const string M = "Assets/Art/";
            // ---- materials ----
            var toon = Mat(M + "Toon.mat", "GB/Toon", x => x.SetColor("_Color", Color.white));
            var ghost = Mat(M + "Ghost.mat", "GB/Glass", x =>
            {
                x.SetColor("_Color", new Color(.55f, 1, .85f, .45f));
            });
            var fx = Mat(M + "Fx.mat", "GB/Fx", x => x.SetFloat("_Mode", 0));
            var particle = Mat(M + "Particle.mat", "GB/Particle");
            var ground = Mat(M + "Ground.mat", "GB/Ground", x =>
            {
                x.SetColor("_GlitterA", new Color(1f, .55f, .85f));
                x.SetColor("_GlitterB", new Color(.55f, .85f, 1f));
                x.SetColor("_GlitterC", new Color(1f, .9f, .55f));
            });
            var sky = Mat(M + "Sky.mat", "GB/Sky");
            // ---- art ----
            var art = new GameObject("Art").AddComponent<Art>();
            art.models = AssetDatabase.FindAssets("t:Model", new[] { M + "Models" })
                                      .Select(g => AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.GUIDToAssetPath(g)))
                                      .Where(g => g).OrderBy(g => g.name).ToArray();
            art.toon = toon;
            art.glass = ghost;
            art.fx = fx;
            art.particle = particle;
            var dupes = art.models.GroupBy(g => g.name).Where(g => g.Count() > 1).Select(g => g.Key).ToList();
            if (dupes.Count > 0) Debug.LogError("duplicate model names: " + string.Join(", ", dupes));
            // ---- light, sky, post ----
            var sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.intensity = 2.2f;
            sun.color = new Color(1, .94f, .86f);
            sun.shadows = LightShadows.Soft;
            sun.shadowStrength = .75f;
            sun.shadowBias = .5f;
            sun.shadowNormalBias = .4f;
            RenderSettings.skybox = sky;
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.fog = false;
            RenderSettings.sun = sun;
            var skyC = new GameObject("Sky").AddComponent<Sky>();
            skyC.sun = sun;
            skyC.skybox = sky;
            BuildPost();
            // ---- the planet ----
            var planet = new GameObject("Planet").AddComponent<Planet>();
            planet.ground = ground;
            new GameObject("Glitter").AddComponent<Glitter>();
            var world = new GameObject("World");
            world.AddComponent<World>();
            world.AddComponent<Net>();
            world.AddComponent<Build>();
            world.AddComponent<Bots>();
            world.AddComponent<Vehicles>();
            world.AddComponent<Flora>();
            world.AddComponent<Collect>();
            world.AddComponent<Map>();
            // ---- systems ----
            var sys = new GameObject("Systems");
            sys.AddComponent<Game>();
            sys.AddComponent<Talk>();
            sys.AddComponent<Ending>();
            sys.AddComponent<AutoQuality>();
            new GameObject("Sfx").AddComponent<Sfx>();
            new GameObject("Vfx").AddComponent<Vfx>().mat = particle;
            // ---- player ----
            var cam = BuildCamera();
            var pgo = new GameObject("Player") { layer = 2 };
            pgo.transform.position = Vector3.up * (Planet.R + 1);
            var pl = pgo.AddComponent<Player>();
            pl.head = Node("Head", pgo.transform, Vector3.up * 1.6f);
            cam.transform.SetParent(pl.head, false);
            pl.cam = cam;
            cam.gameObject.AddComponent<AudioListener>();
            pgo.AddComponent<Tools>();
            Node("ViewModel", cam.transform, Vector3.zero).gameObject.AddComponent<ViewModel>();
            BuildUi();
            EditorSceneManager.SaveScene(EditorSceneManager.GetActiveScene(), "Assets/Scenes/Game.unity");
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene("Assets/Scenes/Game.unity", true) };
            AssetDatabase.SaveAssets();
            Debug.Log($"GB scene built: {art.models.Length} models");
        }
        static Camera BuildCamera()
        {
            var c = new GameObject("Camera") { tag = "MainCamera" };
            var cam = c.AddComponent<Camera>();
            cam.fieldOfView = 74;
            cam.nearClipPlane = .05f;
            cam.farClipPlane = 1400;
            cam.clearFlags = CameraClearFlags.Skybox;
            cam.allowHDR = true;
            var cd = cam.GetUniversalAdditionalCameraData();
            cd.renderPostProcessing = true;
            cd.antialiasing = AntialiasingMode.TemporalAntiAliasing;
            cd.taaSettings.quality = TemporalAAQuality.High;
            cd.taaSettings.contrastAdaptiveSharpening = .3f;
            cd.dithering = true;
            return cam;
        }
        static void BuildPost()
        {
            const string p = "Assets/Settings/Post.asset";
            AssetDatabase.DeleteAsset(p);
            var prof = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(prof, p);
            T Add<T>() where T : VolumeComponent
            {
                var c = prof.Add<T>(true);
                AssetDatabase.AddObjectToAsset(c, prof);
                return c;
            }
            Add<Tonemapping>().mode.value = TonemappingMode.Neutral;
            var b = Add<Bloom>();
            b.threshold.value = 1.15f;
            b.intensity.value = .55f;
            b.scatter.value = .7f;
            b.highQualityFiltering.value = true;
            b.tint.value = new Color(1, .9f, .97f);
            var ca = Add<ColorAdjustments>();
            ca.postExposure.value = 0;
            ca.contrast.value = 14;
            ca.saturation.value = 16;
            var v = Add<Vignette>();
            v.intensity.value = .18f;
            v.smoothness.value = .5f;
            v.color.value = new Color(.16f, .05f, .22f);
            EditorUtility.SetDirty(prof);
            AssetDatabase.SaveAssets();
            var g = new GameObject("Post").AddComponent<Volume>();
            g.isGlobal = true;
            g.sharedProfile = prof;
        }
        static void BuildUi()
        {
            const string p = "Assets/Settings/Panel.asset";
            var ps = AssetDatabase.LoadAssetAtPath<PanelSettings>(p);
            if (!ps)
            {
                ps = ScriptableObject.CreateInstance<PanelSettings>();
                AssetDatabase.CreateAsset(ps, p);
            }
            ps.themeStyleSheet = AssetDatabase.LoadAssetAtPath<ThemeStyleSheet>("Assets/Resources/UI/Theme.tss");
            ps.scaleMode = PanelScaleMode.ScaleWithScreenSize;
            ps.referenceResolution = new Vector2Int(1920, 1080);
            ps.screenMatchMode = PanelScreenMatchMode.Expand;
            ps.textSettings = ButtonPictures();
            ps.targetTexture = null;
            ps.clearColor = false;
            EditorUtility.SetDirty(ps);
            var g = new GameObject("UI");
            g.SetActive(false);
            var d = g.AddComponent<UIDocument>();
            d.panelSettings = ps;
            g.AddComponent<Ui>().doc = d;
            g.AddComponent<TouchPad>();
            g.SetActive(true);
        }
    }
}
