using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace GB.EditorTools
{
    /// One-shot, re-runnable project configuration (URP asset, player settings, quality).
    public static class ProjectSetup
    {
        public const string RpPath = "Assets/Settings/GB_URP.asset";
        public const string RendererPath = "Assets/Settings/GB_Renderer.asset";

        public static void Identity()
        {
            PlayerSettings.companyName = "nearbycoder";
            PlayerSettings.productName = "Glitterbug";
            PlayerSettings.bundleVersion = "1.0";
            PlayerSettings.SetApplicationIdentifier(UnityEditor.Build.NamedBuildTarget.Standalone,
                                                    "com.nearbycoder.glitterbug");
            PlayerSettings.colorSpace = ColorSpace.Linear;
            PlayerSettings.runInBackground = false;
            PlayerSettings.defaultScreenWidth = 1920;
            PlayerSettings.defaultScreenHeight = 1080;
            PlayerSettings.resizableWindow = true;
            PlayerSettings.fullScreenMode = FullScreenMode.FullScreenWindow;
            PlayerSettings.SplashScreen.show = false;
            var icon = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Art/AppIcon.png");
            if (icon) PlayerSettings.SetIcons(UnityEditor.Build.NamedBuildTarget.Unknown, new[] { icon }, IconKind.Any);
        }

        [MenuItem("Glitterbug/Set up project")]
        public static void Run()
        {
            Identity();

            var renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(RendererPath);
            if (!renderer)
            {
                renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
                AssetDatabase.CreateAsset(renderer, RendererPath);
                ResourceReloader.TryReloadAllNullIn(renderer, UniversalRenderPipelineAsset.packagePath);
            }
            var so = new SerializedObject(renderer);
            SetEnum(so, "m_RenderingMode", (int)RenderingMode.ForwardPlus);
            SetEnum(so, "m_DepthPrimingMode", (int)DepthPrimingMode.Disabled);
            // Without this every post effect is silently skipped.
            so.FindProperty("postProcessData").objectReferenceValue = AssetDatabase.LoadAssetAtPath<PostProcessData>(
                "Packages/com.unity.render-pipelines.universal/Runtime/Data/PostProcessData.asset");
            so.ApplyModifiedPropertiesWithoutUndo();
            EnsureFeature<ScreenSpaceAmbientOcclusion>(renderer, f =>
                                                                 {
                                                                     var fo = new SerializedObject(f);
                                                                     var st = fo.FindProperty("m_Settings");
                                                                     Set(st, "Intensity", 1.35f);
                                                                     Set(st, "Radius", 0.35f);
                                                                     Set(st, "DirectLightingStrength", 0.35f);
                                                                     Set(st, "Falloff", 70f);
                                                                     SetI(st, "Source", 1);
                                                                     SetI(st, "NormalSamples", 1);
                                                                     SetI(st, "Samples", 0);
                                                                     SetI(st, "BlurQuality", 0);
                                                                     SetB(st, "Downsample", false);
                                                                     SetB(st, "AfterOpaque", false);
                                                                     fo.ApplyModifiedPropertiesWithoutUndo();
                                                                 });

            var rp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(RpPath);
            if (!rp)
            {
                rp = UniversalRenderPipelineAsset.Create(renderer);
                AssetDatabase.CreateAsset(rp, RpPath);
            }
            rp.supportsHDR = true;
            rp.hdrColorBufferPrecision = HDRColorBufferPrecision._64Bits;
            rp.msaaSampleCount = 1;
            rp.renderScale = 1f;
            rp.shadowDistance = 60f;
            rp.shadowCascadeCount = 4;
            rp.cascade4Split = new Vector3(0.06f, 0.18f, 0.45f);
            rp.mainLightShadowmapResolution = 4096;
            rp.additionalLightsShadowmapResolution = 4096;
            rp.maxAdditionalLightsCount = 8;
            rp.supportsCameraDepthTexture = true;
            rp.supportsCameraOpaqueTexture = true;
            rp.useSRPBatcher = true;
            rp.gpuResidentDrawerMode = GPUResidentDrawerMode.Disabled;
            var rpo = new SerializedObject(rp);
            SetP(rpo, "m_SoftShadowsSupported", true);
            SetP(rpo, "m_AdditionalLightShadowsSupported", true);
            SetP(rpo, "m_ReflectionProbeBlending", true);
            SetP(rpo, "m_ReflectionProbeBoxProjection", true);
            SetP(rpo, "m_SupportsLightCookies", true);
            var q = rpo.FindProperty("m_SoftShadowQuality");
            if (q != null) q.intValue = 3;
            var lps = rpo.FindProperty("m_LightProbeSystem");
            if (lps != null) lps.intValue = 0;
            rpo.ApplyModifiedPropertiesWithoutUndo();
            GraphicsSettings.defaultRenderPipeline = rp;
            var web = Lighter();
            Levels(rp, web, Lightest(web));

            // New input system only
            var ps = new SerializedObject(Unsupported.GetSerializedAssetInterfaceSingleton("PlayerSettings"));
            var ih = ps.FindProperty("activeInputHandler");
            if (ih != null)
            {
                ih.intValue = 1;
                ps.ApplyModifiedPropertiesWithoutUndo();
            }
            EditorSettings.serializationMode = SerializationMode.ForceText;
            AssetDatabase.SaveAssets();
            Debug.Log("GB setup complete");
        }

        /// The same look for browsers and phones, with the slow parts turned down.
        static UniversalRenderPipelineAsset Lighter()
        {
            const string rendererPath = "Assets/Settings/Web_Renderer.asset", rpPath = "Assets/Settings/Web_URP.asset";
            AssetDatabase.DeleteAsset(rendererPath);
            AssetDatabase.DeleteAsset(rpPath);
            AssetDatabase.SaveAssets();
            AssetDatabase.CopyAsset(RendererPath, rendererPath);
            AssetDatabase.CopyAsset(RpPath, rpPath);
            var renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(rendererPath);
            foreach (var f in renderer.rendererFeatures) f.SetActive(false);
            EditorUtility.SetDirty(renderer);

            var rp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(rpPath);
            rp.hdrColorBufferPrecision = HDRColorBufferPrecision._32Bits;
            rp.shadowDistance = 34;
            rp.shadowCascadeCount = 2;
            rp.cascade2Split = .28f;
            rp.mainLightShadowmapResolution = 2048;
            rp.supportsCameraOpaqueTexture = false;
            var so = new SerializedObject(rp);
            so.FindProperty("m_RendererDataList").GetArrayElementAtIndex(0).objectReferenceValue = renderer;
            SetP(so, "m_AdditionalLightShadowsSupported", false);
            var q = so.FindProperty("m_SoftShadowQuality");
            if (q != null) q.intValue = 1;
            so.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(rp);
            return rp;
        }

        /// For phones and tablets. One set of shadows, no second look at the depth of the scene, and smooth edges from the
        /// chip itself, which phone chips do almost for free.
        static UniversalRenderPipelineAsset Lightest(UniversalRenderPipelineAsset web)
        {
            const string rpPath = "Assets/Settings/Phone_URP.asset";
            AssetDatabase.DeleteAsset(rpPath);
            AssetDatabase.CopyAsset(AssetDatabase.GetAssetPath(web), rpPath);
            var rp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(rpPath);
            rp.msaaSampleCount = 4;
            rp.shadowDistance = 24;
            rp.shadowCascadeCount = 1;
            rp.mainLightShadowmapResolution = 2048;
            rp.supportsCameraDepthTexture = false;
            var so = new SerializedObject(rp);
            SetP(so, "m_ReflectionProbeBlending", false);
            so.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(rp);
            return rp;
        }

        /// Three quality levels: desktop, desktop browsers, and phones.
        static void Levels(params RenderPipelineAsset[] looks)
        {
            string[] names = { "Desktop", "Web", "Phone" };
            string[][] skip = { new[] { "WebGL", "Android", "iPhone" }, new[] { "Standalone", "Android", "iPhone" },
                                new[] { "Standalone" } };
            var so = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/QualitySettings.asset")[0]);
            var list = so.FindProperty("m_QualitySettings");
            list.arraySize = names.Length;
            for (int i = 0; i < names.Length; i++)
            {
                var l = list.GetArrayElementAtIndex(i);
                l.FindPropertyRelative("name").stringValue = names[i];
                l.FindPropertyRelative("customRenderPipeline").objectReferenceValue = looks[i];
                l.FindPropertyRelative("vSyncCount").intValue = 1;
                l.FindPropertyRelative("realtimeReflectionProbes").boolValue = true;
                l.FindPropertyRelative("globalTextureMipmapLimit").intValue = 0;
                l.FindPropertyRelative("skinWeights").intValue = i == 2 ? 2 : 4;
                l.FindPropertyRelative("shadows").intValue = 2;
                l.FindPropertyRelative("lodBias").floatValue = i == 0 ? 2 : 1.2f;
                l.FindPropertyRelative("anisotropicTextures").intValue = i == 0 ? 2 : 1;
                var not = l.FindPropertyRelative("excludedTargetPlatforms");
                not.arraySize = skip[i].Length;
                for (int k = 0; k < skip[i].Length; k++) not.GetArrayElementAtIndex(k).stringValue = skip[i][k];
            }
            so.FindProperty("m_CurrentQuality").intValue = 0;
            var per = so.FindProperty("m_PerPlatformDefaultQuality");
            for (int i = 0; i < per.arraySize; i++)
            {
                var e = per.GetArrayElementAtIndex(i);
                string n = e.FindPropertyRelative("first").stringValue;
                e.FindPropertyRelative("second").intValue = n == "WebGL" ? 1 : n == "Android" || n == "iPhone" ? 2 : 0;
            }
            so.ApplyModifiedPropertiesWithoutUndo();
        }

        static void EnsureFeature<T>(UniversalRendererData data, System.Action<T> cfg)
            where T : ScriptableRendererFeature
        {
            T f = null;
            foreach (var x in data.rendererFeatures)
                if (x is T t) f = t;
            if (!f)
            {
                f = ScriptableObject.CreateInstance<T>();
                f.name = typeof(T).Name;
                AssetDatabase.AddObjectToAsset(f, data);
                AssetDatabase.TryGetGUIDAndLocalFileIdentifier(f, out _, out long id);
                var so = new SerializedObject(data);
                var arr = so.FindProperty("m_RendererFeatures");
                arr.arraySize++;
                arr.GetArrayElementAtIndex(arr.arraySize - 1).objectReferenceValue = f;
                var map = so.FindProperty("m_RendererFeatureMap");
                map.arraySize++;
                map.GetArrayElementAtIndex(map.arraySize - 1).longValue = id;
                so.ApplyModifiedPropertiesWithoutUndo();
            }
            cfg(f);
            EditorUtility.SetDirty(f);
            EditorUtility.SetDirty(data);
            data.SetDirty();
        }
        static void Set(SerializedProperty p, string n, float v)
        {
            var x = p?.FindPropertyRelative(n);
            if (x != null)
                x.floatValue = v;
            else
                Debug.LogWarning("no prop " + n);
        }
        static void SetI(SerializedProperty p, string n, int v)
        {
            var x = p?.FindPropertyRelative(n);
            if (x != null)
                x.intValue = v;
            else
                Debug.LogWarning("no prop " + n);
        }
        static void SetB(SerializedProperty p, string n, bool v)
        {
            var x = p?.FindPropertyRelative(n);
            if (x != null)
                x.boolValue = v;
            else
                Debug.LogWarning("no prop " + n);
        }
        static void SetEnum(SerializedObject o, string n, int v)
        {
            var x = o.FindProperty(n);
            if (x != null)
                x.intValue = v;
            else
                Debug.LogWarning("no prop " + n);
        }
        static void SetP(SerializedObject o, string n, bool v)
        {
            var x = o.FindProperty(n);
            if (x != null)
                x.boolValue = v;
            else
                Debug.LogWarning("no prop " + n);
        }
    }
}
