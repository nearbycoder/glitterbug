using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.TextCore;
using UnityEngine.TextCore.Text;
using UnityEngine.UIElements;

namespace GB.EditorTools
{
    public static partial class SceneBuilder
    {
        [Serializable]
        class Sheet
        {
            [Serializable]
            public class R
            {
                public string name;
                public int x, y, w, h;
            }
            public R[] rects;
        }
        /// <summary>Lets text show pictures of keys and controller buttons, drawn by art/ui/buttons.py.</summary>
        static PanelTextSettings ButtonPictures()
        {
            const string png = "Assets/UI/Buttons.png", at = "Assets/UI/Buttons.asset", st = "Assets/UI/Text.asset";
            var im = (TextureImporter)AssetImporter.GetAtPath(png);
            string was = EditorJsonUtility.ToJson(im);
            im.alphaIsTransparency = im.mipmapEnabled = true;
            im.wrapMode = TextureWrapMode.Clamp;
            im.npotScale = TextureImporterNPOTScale.None;
            im.textureCompression = TextureImporterCompression.Uncompressed;
            im.maxTextureSize = 2048;
            if (EditorJsonUtility.ToJson(im) != was) im.SaveAndReimport();
            var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(png);
            var a = AssetDatabase.LoadAssetAtPath<SpriteAsset>(at);
            if (!a)
            {
                a = ScriptableObject.CreateInstance<SpriteAsset>();
                AssetDatabase.CreateAsset(a, at);
            }
            void Set(string n, object v)
            {
                const BindingFlags F = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
                for (var t = typeof(SpriteAsset); t != null; t = t.BaseType)
                    if (t.GetProperty(n, F | BindingFlags.DeclaredOnly) is PropertyInfo p && p.GetSetMethod(true) != null)
                    {
                        p.GetSetMethod(true).Invoke(a, new[] { v });
                        return;
                    }
                throw new Exception("no setter " + n);
            }
            var face = new FaceInfo { pointSize = 86,    scale = 1,    lineHeight = 100, ascentLine = 80,
                                      descentLine = -24, capLine = 58, baseline = 0 };
            var glyphs = new List<SpriteGlyph>();
            var chars = new List<SpriteCharacter>();
            foreach (var r in JsonUtility.FromJson<Sheet>(File.ReadAllText("Assets/UI/Buttons.json")).rects)
            {
                var g = new SpriteGlyph((uint)glyphs.Count, new GlyphMetrics(r.w, r.h, 7, 95, r.w + 14),
                                        new GlyphRect(r.x, r.y, r.w, r.h), 1, 0);
                glyphs.Add(g);
                chars.Add(new SpriteCharacter(0xFFFE, g) { name = r.name, scale = 1 });
            }
            Set("version", "1.1.0");
            Set("faceInfo", face);
            Set("spriteSheet", tex);
            Set("spriteGlyphTable", glyphs);
            Set("spriteCharacterTable", chars);
            var m = AssetDatabase.LoadAllAssetsAtPath(at).OfType<Material>().FirstOrDefault();
            if (!m)
            {
                m = new Material(Shader.Find("Text/Sprite") ? Shader.Find("Text/Sprite")
                                                            : Shader.Find("Hidden/TextCore/Sprite")) { name = "Buttons" };
                AssetDatabase.AddObjectToAsset(m, a);
            }
            m.SetTexture("_MainTex", tex);
            Set("material", m);
            a.UpdateLookupTables();
            EditorUtility.SetDirty(a);
            var s = AssetDatabase.LoadAssetAtPath<PanelTextSettings>(st);
            if (!s)
            {
                s = ScriptableObject.CreateInstance<PanelTextSettings>();
                AssetDatabase.CreateAsset(s, st);
            }
            s.defaultSpriteAsset = a;
            EditorUtility.SetDirty(s);
            return s;
        }
    }
}
