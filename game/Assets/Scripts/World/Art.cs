using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace GB
{
    /// Every model in the game, by name. SceneBuilder fills the list from Assets/Art/Models. Also turns a model into a single
    /// mesh with one submesh per material, for drawing it thousands of times.
    [DefaultExecutionOrder(-200)]
    public class Art : MonoBehaviour
    {
        public static Art I;
        public GameObject[] models;
        public Material toon, glass, fx, particle;
        public Texture2D dot, star, ring, confetti;
        readonly Dictionary<string, GameObject> map = new Dictionary<string, GameObject>();

        void Awake()
        {
            I = this;
            if (models != null)
                foreach (var m in models)
                    if (m) map[m.name] = m;
        }
        public static bool Has(string n) => I.map.ContainsKey(n);
        public static GameObject Model(string n) => I.map.TryGetValue(n, out var g) ? g : null;
        public static GameObject Spawn(string n, Transform parent = null)
        {
            var m = Model(n);
            GameObject g;
            if (m) g = Instantiate(m, parent, false);
            else
            {
                Debug.LogWarning("missing model " + n);
                g = GameObject.CreatePrimitive(PrimitiveType.Cube);
                Destroy(g.GetComponent<Collider>());
                g.GetComponent<MeshRenderer>().sharedMaterial = I.toon;
                g.transform.SetParent(parent, false);
                g.transform.localScale = Vector3.one * 1.5f;
            }
            g.name = n;
            foreach (var c in g.GetComponentsInChildren<Collider>()) Destroy(c);
            return g;
        }
        public static Transform Find(Transform root, string n)
        {
            if (!root) return null;
            if (root.name == n) return root;
            foreach (Transform c in root)
            {
                var r = Find(c, n);
                if (r) return r;
            }
            return null;
        }
        public static void Show(Transform root, string n, bool on)
        {
            var t = Find(root, n);
            if (t) t.gameObject.SetActive(on);
        }

        // ---- instancing ----
        public class Batch
        {
            public Mesh mesh;
            public Material[] mats;
            public RenderParams[] rp;
        }
        readonly Dictionary<string, Batch> batches = new Dictionary<string, Batch>();
        /// The model (or some of its parts) baked into one mesh in model space, a submesh per material.
        /// parts: only these child names; skip: leave these out.
        public static Batch Combined(string n, string[] parts = null, string[] skip = null, bool shadows = true)
        {
            string key = n + "|" + (parts == null ? "" : string.Join(",", parts)) + "|" + (skip == null ? "" : string.Join(",", skip));
            if (I.batches.TryGetValue(key, out var b)) return b;
            var m = Model(n);
            var byMat = new Dictionary<Material, List<CombineInstance>>();
            if (m)
            {
                var inv = m.transform.worldToLocalMatrix;
                foreach (var mf in m.GetComponentsInChildren<MeshFilter>(true))
                {
                    if (parts != null && System.Array.IndexOf(parts, mf.name) < 0 && !Under(mf.transform, parts)) continue;
                    if (skip != null && (System.Array.IndexOf(skip, mf.name) >= 0 || Under(mf.transform, skip))) continue;
                    var mr = mf.GetComponent<MeshRenderer>();
                    if (!mr || !mf.sharedMesh) continue;
                    // relative to the part's own pivot when drawing a single part, else to the model root
                    var mat = parts != null && parts.Length == 1 ? Matrix4x4.identity : inv * mf.transform.localToWorldMatrix;
                    if (parts != null && parts.Length == 1 && mf.name != parts[0])
                    {
                        var root = Find(m.transform, parts[0]);
                        mat = root.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                    }
                    for (int s = 0; s < mf.sharedMesh.subMeshCount; s++)
                    {
                        var mt = mr.sharedMaterials[Mathf.Min(s, mr.sharedMaterials.Length - 1)];
                        if (!byMat.TryGetValue(mt, out var l)) byMat[mt] = l = new List<CombineInstance>();
                        l.Add(new CombineInstance { mesh = mf.sharedMesh, subMeshIndex = s, transform = mat });
                    }
                }
            }
            b = new Batch();
            var subs = new List<CombineInstance>();
            var mats = new List<Material>();
            foreach (var kv in byMat)
            {
                var part = new Mesh { indexFormat = IndexFormat.UInt32 };
                part.CombineMeshes(kv.Value.ToArray(), true, true);
                subs.Add(new CombineInstance { mesh = part, transform = Matrix4x4.identity });
                mats.Add(kv.Key);
            }
            b.mesh = new Mesh { name = key, indexFormat = IndexFormat.UInt32 };
            if (subs.Count > 0) b.mesh.CombineMeshes(subs.ToArray(), false, false);
            else
            {
                var tmp = GameObject.CreatePrimitive(PrimitiveType.Cube);
                b.mesh = tmp.GetComponent<MeshFilter>().sharedMesh;
                Destroy(tmp);
                mats.Add(I.toon);
            }
            b.mats = mats.ToArray();
            b.rp = new RenderParams[b.mats.Length];
            for (int i = 0; i < b.mats.Length; i++)
                b.rp[i] = new RenderParams(b.mats[i]) { shadowCastingMode = shadows ? ShadowCastingMode.On : ShadowCastingMode.Off, receiveShadows = true,
                                                        worldBounds = new Bounds(Vector3.zero, Vector3.one * 2000) };
            I.batches[key] = b;
            return b;
        }
        static bool Under(Transform t, string[] names)
        {
            for (var p = t.parent; p; p = p.parent)
                if (System.Array.IndexOf(names, p.name) >= 0) return true;
            return false;
        }
        /// Draws a batch at many places. mats holds up to 1023 matrices per call; longer lists are split.
        public static void Draw(Batch b, List<Matrix4x4> mats, MaterialPropertyBlock mpb = null)
        {
            if (mats.Count == 0) return;
            for (int s = 0; s < b.mats.Length; s++)
            {
                var rp = b.rp[s];
                if (mpb != null) rp.matProps = mpb;
                for (int i = 0; i < mats.Count; i += 1023)
                    Graphics.RenderMeshInstanced(rp, b.mesh, s, mats, Mathf.Min(1023, mats.Count - i), i);
            }
        }
        /// The jar's glitter level and colour.
        public static readonly Color[] GoodsTint = { new Color(1f, .7f, .92f), new Color(.6f, .9f, 1f), new Color(1f, .9f, .45f) };
        public static void SetFill(GameObject jar, float kg, int goods)
        {
            var f = Find(jar.transform, "Fill");
            if (!f) return;
            float lvl = Mathf.Clamp(.25f + kg / 40f, .25f, 1);
            f.localScale = new Vector3(1, lvl, 1); // the Fill pivot is its bottom; Blender Z became Unity Y
            var mr = f.GetComponent<Renderer>();
            if (mr)
            {
                var mpb = new MaterialPropertyBlock();
                mpb.SetVector("_Tint", (Vector4)GoodsTint[goods] + new Vector4(0, 0, 0, 1));
                mpb.SetVector("_Glow", (Vector4)(GoodsTint[goods] * .25f));
                mr.SetPropertyBlock(mpb);
            }
        }
        /// Puts a transform on the ground at a direction, upright, facing a bearing or a point.
        public static void Plant(Transform t, Vector3 dir, Vector3 lookAt, float sink = 0)
        {
            var g = Planet.Ground(dir);
            t.position = g - g.normalized * sink;
            t.rotation = World.Facing(g, lookAt);
        }
    }
}
