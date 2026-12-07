using System.IO;
using UnityEditor;
using UnityEngine;

namespace GB.EditorTools
{
    /// Turns art/blender palette entries into GB/Toon materials and remaps every imported FBX onto them.
    public class Palette : AssetPostprocessor
    {
        [System.Serializable]
        public class Item
        {
            public string name, hex;
            public float metal, smooth, emit;
        }
        [System.Serializable]
        public class Set
        {
            public Item[] items;
        }
        const string Dir = "Assets/Art/Materials/";
        public static Set Load() => JsonUtility.FromJson<Set>(File.ReadAllText("Assets/Art/palette.json"));

                public static void Cli()
        {
            Build();
            Debug.Log("GB palette " + Load().items.Length);
        }
        [MenuItem("Glitterbug/Rebuild Palette")]
        public static void Build()
        {
            Directory.CreateDirectory(Dir);
            foreach (var it in Load().items)
            {
                var m = AssetDatabase.LoadAssetAtPath<Material>(Dir + it.name + ".mat");
                bool isNew = !m;
                bool glass = it.name == "Glass" || it.name == "Visor";
                var sh = Shader.Find(glass ? "GB/Glass" : "GB/Toon");
                if (isNew) m = new Material(sh);
                m.shader = sh;
                m.enableInstancing = true;
                ColorUtility.TryParseHtmlString(it.hex, out var c);
                m.SetColor("_Color", c);
                m.SetFloat("_Metallic", it.metal);
                m.SetFloat("_Smooth", it.smooth);
                m.SetColor("_Emission", it.emit > 0 ? c.linear * it.emit : Color.black);
                // soft materials get a gentle sheen at the rim instead of a sharp highlight
                bool soft = it.name.StartsWith("Fabric") || it.name.StartsWith("Felt") || it.name.StartsWith("Bristle") ||
                            it.name.StartsWith("Suit") || it.name == "Turf" || it.name.StartsWith("Petal") || it.name.StartsWith("Leaf");
                m.SetFloat("_Sheen", soft ? .6f : .25f);
                if (isNew)
                    AssetDatabase.CreateAsset(m, Dir + it.name + ".mat");
                else
                    EditorUtility.SetDirty(m);
            }
            AssetDatabase.SaveAssets();
            foreach (var g in AssetDatabase.FindAssets("t:Model", new[] { "Assets/Art/Models" }))
                AssetDatabase.ImportAsset(AssetDatabase.GUIDToAssetPath(g), ImportAssetOptions.ForceUpdate);
        }
        /// Models bake their contact shadow into vertex colour. A mesh without colours gets plain white, so it is fully lit.
        void OnPostprocessModel(GameObject g)
        {
            if (!assetPath.StartsWith("Assets/Art/Models")) return;
            foreach (var f in g.GetComponentsInChildren<MeshFilter>(true))
            {
                var m = f.sharedMesh;
                if (!m || m.colors32.Length == m.vertexCount) continue;
                var c = new Color32[m.vertexCount];
                for (int i = 0; i < c.Length; i++) c[i] = new Color32(255, 255, 255, 255);
                m.colors32 = c;
            }
        }
        void OnPreprocessModel()
        {
            var mi = (ModelImporter)assetImporter;
            if (!assetPath.StartsWith("Assets/Art/Models")) return;
            mi.importCameras = mi.importLights = false;
            mi.isReadable = true;
            mi.importNormals = ModelImporterNormals.Import;
            mi.importTangents = ModelImporterTangents.None;
            mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
            mi.importBlendShapes = true;
            mi.meshCompression = ModelImporterMeshCompression.Off;
            if (!assetPath.Contains("Rig_"))
                mi.animationType = ModelImporterAnimationType.None;
            else
                mi.animationType = ModelImporterAnimationType.Generic;
            foreach (var it in Load().items)
            {
                var m = AssetDatabase.LoadAssetAtPath<Material>(Dir + it.name + ".mat");
                if (m) mi.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), it.name), m);
            }
        }
    }
}
