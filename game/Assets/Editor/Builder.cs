using System;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace GB.EditorTools
{
    /// Builds the game for every platform. From the command line:
    /// Unity -batchmode -quit -projectPath game -executeMethod GB.EditorTools.Builder.Mac   (or Windows, Linux, Web, Android)
    public static class Builder
    {
        const string Scene = "Assets/Scenes/Game.unity";

        /// Rebuilds the scene from code first, then the Mac app.
        public static void Cli()
        {
            SceneBuilder.BuildGame();
            Mac();
        }

        [MenuItem("Glitterbug/Build/Mac")]
        public static void Mac() => Player(BuildTarget.StandaloneOSX, "Glitterbug.app");
        [MenuItem("Glitterbug/Build/Windows")]
        public static void Windows() => Player(BuildTarget.StandaloneWindows64, "Windows/Glitterbug.exe");
        [MenuItem("Glitterbug/Build/Linux")]
        public static void Linux() => Player(BuildTarget.StandaloneLinux64, "Linux/Glitterbug.x86_64");

        [MenuItem("Glitterbug/Build/Web")]
        public static void Web()
        {
            PlayerSettings.WebGL.template = "PROJECT:Glitterbug";
            PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Gzip;
            PlayerSettings.WebGL.decompressionFallback = true; // plain file hosts such as GitHub Pages send no headers for it
            PlayerSettings.WebGL.threadsSupport = false;
            PlayerSettings.WebGL.dataCaching = true;
            PlayerSettings.WebGL.initialMemorySize = 256;
            PlayerSettings.WebGL.powerPreference = WebGLPowerPreference.HighPerformance;
            Player(BuildTarget.WebGL, "Web");
        }

        /// Makes the Xcode project. Set GB_SIM=1 for the simulator, and GB_TEAM to your Apple team to sign it.
        [MenuItem("Glitterbug/Build/iPhone and iPad")]
        public static void Ios()
        {
            bool sim = Environment.GetEnvironmentVariable("GB_SIM") == "1";
            var ios = NamedBuildTarget.iOS;
            PlayerSettings.SetApplicationIdentifier(ios, "com.nearbycoder.glitterbug");
            PlayerSettings.SetScriptingBackend(ios, ScriptingImplementation.IL2CPP);
            PlayerSettings.iOS.sdkVersion = sim ? iOSSdkVersion.SimulatorSDK : iOSSdkVersion.DeviceSDK;
            PlayerSettings.iOS.simulatorSdkArchitecture = AppleMobileArchitectureSimulator.ARM64;
            PlayerSettings.iOS.targetDevice = iOSTargetDevice.iPhoneAndiPad;
            PlayerSettings.iOS.appleDeveloperTeamID = Environment.GetEnvironmentVariable("GB_TEAM") ?? "";
            PlayerSettings.iOS.appleEnableAutomaticSigning = true;
            PlayerSettings.iOS.buildNumber = Environment.GetEnvironmentVariable("GB_BUILD") ?? "1";
            // Apple's icons are square and solid. They round the corners themselves.
            var square = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Art/AppIconSquare.png");
            foreach (var kind in PlayerSettings.GetSupportedIconKinds(ios))
            {
                var icons = PlayerSettings.GetPlatformIcons(ios, kind);
                foreach (var icon in icons) icon.SetTextures(square);
                PlayerSettings.SetPlatformIcons(ios, kind, icons);
            }
            // Lets the game fill both screens of a folding iPhone, and any window on an iPad.
            PlayerSettings.iOS.requiresFullScreen = false;
            // A thumb near the edge shouldn't leave the game.
            PlayerSettings.iOS.deferSystemGesturesMode = UnityEngine.iOS.SystemGestureDeferMode.All;
            PlayerSettings.iOS.hideHomeButton = true;
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation;
            PlayerSettings.allowedAutorotateToPortrait = PlayerSettings.allowedAutorotateToPortraitUpsideDown =
                false; // Lite turns these on for tablets and folding phones
            PlayerSettings.allowedAutorotateToLandscapeLeft = PlayerSettings.allowedAutorotateToLandscapeRight = true;
            // Unity would drop to 30 frames a second when the phone gets warm. The game draws a smaller picture instead.
            var ps = new SerializedObject(Unsupported.GetSerializedAssetInterfaceSingleton("PlayerSettings"));
            ps.FindProperty("adjustIOSFPSUsingThermalState").boolValue = false;
            ps.ApplyModifiedPropertiesWithoutUndo();
            Player(BuildTarget.iOS, sim ? "iOS-Simulator" : "iOS");
        }

        /// Makes Builds/Android/Glitterbug.apk for sideloading. Signed with GB_KEYSTORE (password GB_KEYSTORE_PASS, alias
        /// GB_KEY_ALIAS or "glitterbug", or GameCI's ANDROID_KEYSTORE_* names) when set, otherwise with the debug key.
        /// Phones only install an update signed with the same key, so keep the release keystore safe. GB_BUILD is the
        /// version code; raise it for every new APK.
        [MenuItem("Glitterbug/Build/Android")]
        public static void Android()
        {
            var android = NamedBuildTarget.Android;
            PlayerSettings.SetApplicationIdentifier(android, "com.nearbycoder.glitterbug");
            PlayerSettings.SetScriptingBackend(android, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.Android.bundleVersionCode = int.TryParse(Environment.GetEnvironmentVariable("GB_BUILD"), out int code) ? code : 1;
            EditorUserBuildSettings.buildAppBundle = false;
            EditorUserBuildSettings.exportAsGoogleAndroidProject = false;
            // Fills the whole screen, camera hole and all: the HUD keeps itself clear of it (Ui.Fit). Turned off, Android 15
            // and later also keep the status bar on screen.
            PlayerSettings.Android.renderOutsideSafeArea = true;
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation;
            PlayerSettings.allowedAutorotateToPortrait = PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
            PlayerSettings.allowedAutorotateToLandscapeLeft = PlayerSettings.allowedAutorotateToLandscapeRight = true;

            // Made by art/android/icons.py. The launcher crops the two-layer icon to the phone's own shape.
            Texture2D Art(string n) => AssetDatabase.LoadAssetAtPath<Texture2D>($"Assets/Art/Android/{n}.png");
            Texture2D back = Art("IconBack"), fore = Art("IconFore"), round = Art("IconRound"),
                      legacy = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Art/AppIcon.png");
            foreach (var kind in PlayerSettings.GetSupportedIconKinds(android))
            {
                var icons = PlayerSettings.GetPlatformIcons(android, kind);
                foreach (var icon in icons)
                    if (icon.maxLayerCount > 1) icon.SetTextures(back, fore);
                    else icon.SetTextures(kind.ToString().Contains("Round") ? round : legacy);
                PlayerSettings.SetPlatformIcons(android, kind, icons);
            }

            string Env(string a, string b) => Environment.GetEnvironmentVariable(a) is { Length: > 0 } v ? v : Environment.GetEnvironmentVariable(b);
            string keystore = Env("GB_KEYSTORE", "ANDROID_KEYSTORE_NAME");
            bool signed = !string.IsNullOrEmpty(keystore) && File.Exists(keystore);
            PlayerSettings.Android.useCustomKeystore = signed;
            if (signed)
            {
                PlayerSettings.Android.keystoreName = keystore;
                PlayerSettings.Android.keystorePass = PlayerSettings.Android.keyaliasPass =
                    Env("GB_KEYSTORE_PASS", "ANDROID_KEYSTORE_PASS");
                PlayerSettings.Android.keyaliasName = Env("GB_KEY_ALIAS", "ANDROID_KEYALIAS_NAME") ?? "glitterbug";
            }
            else Debug.LogWarning("GB Android: no keystore, so the APK is signed with the debug key");
            Player(BuildTarget.Android, "Android/Glitterbug.apk");
            // The keystore's path is personal: don't leave it in the project settings.
            PlayerSettings.Android.useCustomKeystore = false;
            PlayerSettings.Android.keystoreName = PlayerSettings.Android.keyaliasName = "";
            AssetDatabase.SaveAssets();
        }

#if UNITY_IOS
        [UnityEditor.Callbacks.PostProcessBuild]
        public static void IosInfo(BuildTarget target, string path)
        {
            if (target != BuildTarget.iOS) return;
            string file = Path.Combine(path, "Info.plist");
            var info = new UnityEditor.iOS.Xcode.PlistDocument();
            info.ReadFromFile(file);
            var r = info.root;
            r.SetBoolean("ITSAppUsesNonExemptEncryption", false);
            r.SetBoolean("GCSupportsControllerUserInteraction", true);
            r.CreateArray("GCSupportedGameControllers").AddDict().SetString("ProfileName", "ExtendedGamepad");
            r.SetString("LSApplicationCategoryType", "public.app-category.games");
            // A regular iPhone is always held sideways. An iPad window can be any shape.
            var phone = r.CreateArray("UISupportedInterfaceOrientations");
            var pad = r.CreateArray("UISupportedInterfaceOrientations~ipad");
            foreach (string o in new[] { "LandscapeLeft", "LandscapeRight", "Portrait", "PortraitUpsideDown" })
            {
                if (o[0] == 'L') phone.AddString("UIInterfaceOrientation" + o);
                pad.AddString("UIInterfaceOrientation" + o);
            }
            info.WriteToFile(file);
        }
#endif

        static void Player(BuildTarget target, string name)
        {
            ProjectSetup.Identity();
            AlwaysInclude("GB/Toon", "GB/Ground", "GB/Sky", "GB/Particle", "GB/Fx", "GB/Glass");
            var group = BuildPipeline.GetBuildTargetGroup(target);
            if (group == BuildTargetGroup.Standalone)
                PlayerSettings.SetScriptingBackend(NamedBuildTarget.Standalone, ScriptingImplementation.Mono2x);
            // Joining the scenery into big meshes saves little on a modern card and makes the download far larger.
            typeof(PlayerSettings)
                .GetMethod("SetBatchingForPlatform", BindingFlags.Static | BindingFlags.NonPublic)
                ?.Invoke(null, new object[] { target, 0, 0 });
            AssetDatabase.SaveAssets();

            string path = Path.Combine(Environment.GetEnvironmentVariable("GB_OUT") ??
                                           Path.GetFullPath(Path.Combine(Application.dataPath, "../../Builds")),
                                       name);
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            var r = BuildPipeline.BuildPlayer(new BuildPlayerOptions { scenes = new[] { Scene }, locationPathName = path,
                                                                       target = target, targetGroup = group });
            Debug.Log(
                $"GB BUILD {target} {r.summary.result} {r.summary.totalSize / 1000000}MB errors {r.summary.totalErrors} time {r.summary.totalTime}");
            if (r.summary.result != BuildResult.Succeeded && Application.isBatchMode) EditorApplication.Exit(3);
            if (target == BuildTarget.StandaloneOSX && r.summary.result == BuildResult.Succeeded) MacIcon(path);
        }

        /// Unity only knows plain .icns icons, which macOS 26 and later shrink onto a grey tile, so every Mac build gets the
        /// full-size one from macos/icon.sh (needs Xcode 26+).
        static void MacIcon(string app)
        {
            var script = Path.GetFullPath(Path.Combine(Application.dataPath, "../../macos/icon.sh"));
            try
            {
                var p = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("/bin/bash", $"\"{script}\" \"{app}\"")
                                                         { UseShellExecute = false, RedirectStandardError = true });
                string err = p.StandardError.ReadToEnd();
                p.WaitForExit();
                if (p.ExitCode != 0) Debug.LogWarning("GB macOS icon failed: " + err);
                else Debug.Log("GB macOS icon added");
            }
            catch (Exception e)
            {
                Debug.LogWarning("GB macOS icon skipped: " + e.Message);
            }
        }

        /// These are only ever found by name while the game runs, so Unity can't tell they are needed.
        static void AlwaysInclude(params string[] names)
        {
            var so = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/GraphicsSettings.asset")[0]);
            var list = so.FindProperty("m_AlwaysIncludedShaders");
            foreach (var sh in names.Select(Shader.Find).Where(s => s))
            {
                if (Enumerable.Range(0, list.arraySize).Any(i => list.GetArrayElementAtIndex(i).objectReferenceValue == sh))
                    continue;
                list.InsertArrayElementAtIndex(list.arraySize);
                list.GetArrayElementAtIndex(list.arraySize - 1).objectReferenceValue = sh;
            }
            so.ApplyModifiedPropertiesWithoutUndo();
        }
    }
}
