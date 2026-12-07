using System;
using System.Collections.Generic;
using UnityEngine;

namespace GB
{
    /// Every speck of glitter on Pompom. Each plot owns a 32x32 tile in one big R8 atlas: 255 is a full drift, 0 is clean.
    /// Sweeping stamps a footprint into the tiles under it and reports how many kilograms came up. Tiles that change are
    /// copied to the GPU a few at a time, nearest first, and a small per-plot texture tells the far ground how clean each plot is.
    [DefaultExecutionOrder(-80)]
    public class Glitter : MonoBehaviour
    {
        public static Glitter I;
        public const float KgPerPlot = 16, CleanAt = .99f;
        const int T = Planet.Tile, TT = T * T;

        public byte[] mask;          // Count * 1024
        public int[] left, full;     // mass left and starting mass per plot, in mask units (inside texels only)
        public bool[] clean;
        public int Cleaned { get; private set; }
        public int Count => P.Count;
        public float Fraction => Cleaned / (float)P.Count;
        byte[] rowMin, rowMax;       // inside range per tile row (convex plots)
        Texture2D atlas, frac, stage;
        byte[] fracData, stageData;
        bool[] dirty;
        readonly List<int> dirtyList = new List<int>();
        bool fracDirty = true, copyOk;
        public static event Action<int, int> Cleared; // plot, who (0 player, 1 robot, 2 other)
        static Planet P => Planet.I;
        public static readonly int AtlasId = Shader.PropertyToID("_GB_Glitter"), FracId = Shader.PropertyToID("_GB_Frac"),
                                   AtlasSize = Shader.PropertyToID("_GB_GlitterSize");
        const int StageSlots = 64;

        void Awake()
        {
            I = this;
            var t = Time.realtimeSinceStartup;
            int n = P.Count;
            mask = new byte[n * TT];
            for (int i = 0; i < mask.Length; i++) mask[i] = 255;
            left = new int[n];
            full = new int[n];
            clean = new bool[n];
            dirty = new bool[n];
            rowMin = new byte[n * T];
            rowMax = new byte[n * T];
            for (int i = 0; i < n; i++)
            {
                int cnt = 0;
                for (int y = 0; y < T; y++)
                {
                    float v = TexToLocal(i, y);
                    float lo = float.MaxValue, hi = float.MinValue;
                    var c = P.local[i];
                    for (int k = 0; k < c.Length; k++)
                    {
                        var a = c[k];
                        var b = c[(k + 1) % c.Length];
                        if ((a.y - v) * (b.y - v) > 0 || Mathf.Approximately(a.y, b.y)) continue;
                        float x = a.x + (v - a.y) / (b.y - a.y) * (b.x - a.x);
                        lo = Mathf.Min(lo, x);
                        hi = Mathf.Max(hi, x);
                    }
                    int x0 = 1, x1 = 0;
                    if (hi > lo)
                    {
                        x0 = Mathf.CeilToInt(LocalToTex(i, lo));
                        x1 = Mathf.FloorToInt(LocalToTex(i, hi));
                        x0 = Mathf.Clamp(x0, 0, T - 1);
                        x1 = Mathf.Clamp(x1, 0, T - 1);
                    }
                    rowMin[i * T + y] = (byte)x0;
                    rowMax[i * T + y] = (byte)x1;
                    if (x1 >= x0) cnt += x1 - x0 + 1;
                }
                full[i] = left[i] = Mathf.Max(1, cnt) * 255;
            }
            int w = Planet.TilesX * T, h = P.TilesY * T;
            copyOk = (SystemInfo.copyTextureSupport & UnityEngine.Rendering.CopyTextureSupport.Basic) != 0 && !ForceSlow;
            atlas = new Texture2D(w, h, TextureFormat.R8, false, true) { name = "Glitter", filterMode = FilterMode.Bilinear,
                                                                          wrapMode = TextureWrapMode.Clamp };
            var fill = new byte[w * h];
            for (int i = 0; i < fill.Length; i++) fill[i] = 255;
            atlas.SetPixelData(fill, 0);
            atlas.Apply(false, copyOk);
            frac = new Texture2D(Planet.TilesX, P.TilesY, TextureFormat.RGBA32, false, true) { name = "GlitterFrac", filterMode = FilterMode.Point,
                                                                                               wrapMode = TextureWrapMode.Clamp };
            fracData = new byte[Planet.TilesX * P.TilesY * 4];
            stage = new Texture2D(T, T * StageSlots, TextureFormat.R8, false, true) { filterMode = FilterMode.Point };
            stageData = new byte[TT * StageSlots];
            Shader.SetGlobalTexture(AtlasId, atlas);
            Shader.SetGlobalTexture(FracId, frac);
            Shader.SetGlobalVector(AtlasSize, new Vector4(w, h, 1f / w, 1f / h));
            Debug.Log($"[glitter] atlas {w}x{h}, copy {(copyOk ? "gpu" : "full upload")}, {(Time.realtimeSinceStartup - t) * 1000:0} ms");
        }
        public static bool ForceSlow;
        void OnDestroy()
        {
            Destroy(atlas);
            Destroy(frac);
            Destroy(stage);
        }

        // ---- tile coordinates ----
        static float TexToLocal(int i, float tex) => (tex / (T - 1) - .5f) * 2 * P.scale[i];
        static float LocalToTex(int i, float loc) => (loc / P.scale[i] * .5f + .5f) * (T - 1);
        public float Remaining(int i) => left[i] / (float)full[i];
        public float KgLeft(int i) => clean[i] ? 0 : left[i] / (float)full[i] * KgPerPlot;
        public static float KgPerUnit(int i) => KgPerPlot / I.full[i];
        public bool Dirty(int i) => !clean[i];

        // ---- sweeping ----
        static readonly List<int> near = new List<int>(32);
        /// Clears a soft-edged rectangle on the ground. centre is any point above it; fwd points along the rectangle's depth.
        /// Returns kilograms picked up, never much more than maxKg. who: 0 player, 1 robot.
        public float Sweep(Vector3 centre, Vector3 fwd, float halfW, float halfD, float maxKg, int who = 0, float soft = .18f)
        {
            if (maxKg <= 0) return 0;
            var up = centre.normalized;
            fwd = Vector3.ProjectOnPlane(fwd, up).normalized;
            if (fwd.sqrMagnitude < .5f) return 0;
            var right = Vector3.Cross(up, fwd);
            var c = up * Planet.R;
            float reach = Mathf.Sqrt(halfW * halfW + halfD * halfD) + soft;
            P.Near(up, reach, near);
            float got = 0;
            foreach (var i in near)
            {
                if (clean[i]) continue;
                float s = P.scale[i], kpu = KgPerUnit(i);
                // affine map from plot-local metres to footprint metres
                var o = P.dir[i] * Planet.R - c;
                Vector3 e = P.east[i], nn = P.north[i];
                float ax = Vector3.Dot(e, right), ay = Vector3.Dot(nn, right), a0 = Vector3.Dot(o, right);
                float bx = Vector3.Dot(e, fwd), by = Vector3.Dot(nn, fwd), b0 = Vector3.Dot(o, fwd);
                // footprint centre in plot-local coordinates (the inverse of a near-rotation is its transpose)
                float cu = -(ax * a0 + bx * b0), cv = -(ay * a0 + by * b0);
                float step = 2 * s / (T - 1);
                int x0 = Mathf.Max(0, Mathf.FloorToInt(LocalToTex(i, cu - reach))), x1 = Mathf.Min(T - 1, Mathf.CeilToInt(LocalToTex(i, cu + reach)));
                int y0 = Mathf.Max(0, Mathf.FloorToInt(LocalToTex(i, cv - reach))), y1 = Mathf.Min(T - 1, Mathf.CeilToInt(LocalToTex(i, cv + reach)));
                if (x0 > x1 || y0 > y1) continue;
                int baseIdx = i * TT, removed = 0;
                bool any = false;
                for (int y = y0; y <= y1; y++)
                {
                    float v = -s + y * step;
                    int rmn = rowMin[i * T + y], rmx = rowMax[i * T + y];
                    for (int x = x0; x <= x1; x++)
                    {
                        int idx = baseIdx + y * T + x;
                        int old = mask[idx];
                        if (old == 0) continue;
                        float u = -s + x * step;
                        float a = a0 + u * ax + v * ay, b = b0 + u * bx + v * by;
                        float edge = Mathf.Min(halfW - Mathf.Abs(a), halfD - Mathf.Abs(b));
                        if (edge < -soft) continue;
                        int nv = edge >= 0 ? 0 : (int)(old * (-edge / soft));
                        if (nv >= old) continue;
                        mask[idx] = (byte)nv;
                        any = true;
                        if (x >= rmn && x <= rmx) removed += old - nv;
                    }
                }
                if (!any) continue;
                MarkDirty(i);
                if (removed > 0)
                {
                    left[i] -= removed;
                    got += removed * kpu;
                    if (left[i] <= full[i] * (1 - CleanAt)) Finish(i, who);
                }
                if (got >= maxKg) break;
            }
            return got;
        }
        /// Cleans a whole plot at once (the ending, debug keys, and a few scripted moments).
        public float Finish(int i, int who)
        {
            if (clean[i]) return 0;
            float kg = left[i] * KgPerUnit(i);
            left[i] = 0;
            clean[i] = true;
            Array.Clear(mask, i * TT, TT);
            Cleaned++;
            MarkDirty(i);
            Cleared?.Invoke(i, who);
            return kg;
        }
        /// Fills a plot back up (Encore mode).
        public void Refill(int i)
        {
            if (clean[i]) Cleaned--;
            clean[i] = false;
            left[i] = full[i];
            for (int k = 0; k < TT; k++) mask[i * TT + k] = 255;
            MarkDirty(i);
        }
        void MarkDirty(int i)
        {
            fracDirty = true;
            if (dirty[i]) return;
            dirty[i] = true;
            dirtyList.Add(i);
        }

        // ---- uploading ----
        public int UploadBudget = 48;
        float slowT;
        void LateUpdate()
        {
            if (fracDirty)
            {
                fracDirty = false;
                for (int i = 0; i < P.Count; i++)
                {
                    int k = i * 4;
                    fracData[k] = (byte)(clean[i] ? 0 : Mathf.Clamp(Mathf.CeilToInt(left[i] / (float)full[i] * 255), 1, 255));
                    fracData[k + 1] = (byte)(clean[i] ? 255 : 0);
                }
                frac.SetPixelData(fracData, 0);
                frac.Apply(false);
            }
            if (dirtyList.Count == 0) return;
            if (!copyOk)
            {
                slowT -= Time.unscaledDeltaTime;
                if (slowT > 0) return;
                slowT = .12f;
                UploadAll();
                return;
            }
            // nearest tiles first
            var cam = Camera.main;
            if (cam && dirtyList.Count > UploadBudget)
            {
                var cd = cam.transform.position.normalized;
                dirtyList.Sort((a, b) => Vector3.Dot(P.dir[b], cd).CompareTo(Vector3.Dot(P.dir[a], cd)));
            }
            int nUp = Mathf.Min(UploadBudget, dirtyList.Count, StageSlots);
            for (int s = 0; s < nUp; s++) Buffer.BlockCopy(mask, dirtyList[s] * TT, stageData, s * TT, TT);
            stage.SetPixelData(stageData, 0);
            stage.Apply(false);
            for (int s = 0; s < nUp; s++)
            {
                int i = dirtyList[s];
                Graphics.CopyTexture(stage, 0, 0, 0, s * T, T, T, atlas, 0, 0, i % Planet.TilesX * T, i / Planet.TilesX * T);
                dirty[i] = false;
            }
            dirtyList.RemoveRange(0, nUp);
        }
        /// Sends the whole atlas (after loading, and on machines that can't copy part of a texture).
        public void UploadAll()
        {
            int w = Planet.TilesX * T, h = P.TilesY * T;
            if (copyOk)
            {
                // rebuild the GPU texture from scratch
                var t2 = new Texture2D(w, h, TextureFormat.R8, false, true) { name = "Glitter", filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
                t2.SetPixelData(Layout(), 0);
                t2.Apply(false, true);
                Destroy(atlas);
                atlas = t2;
                Shader.SetGlobalTexture(AtlasId, atlas);
            }
            else
            {
                atlas.SetPixelData(Layout(), 0);
                atlas.Apply(false);
            }
            foreach (var i in dirtyList) dirty[i] = false;
            dirtyList.Clear();
            fracDirty = true;
        }
        byte[] layout;
        byte[] Layout()
        {
            int w = Planet.TilesX * T, h = P.TilesY * T;
            if (layout == null) layout = new byte[w * h];
            for (int i = 0; i < P.Count; i++)
            {
                int ox = i % Planet.TilesX * T, oy = i / Planet.TilesX * T;
                for (int y = 0; y < T; y++) Buffer.BlockCopy(mask, i * TT + y * T, layout, (oy + y) * w + ox, T);
            }
            return layout;
        }

        // ---- saving: one byte for clean or untouched plots, the full tile for the rest ----
        public byte[] Save()
        {
            var ms = new System.IO.MemoryStream();
            var bw = new System.IO.BinaryWriter(ms);
            bw.Write(P.Count);
            for (int i = 0; i < P.Count; i++)
            {
                if (clean[i]) bw.Write((byte)0);
                else if (left[i] == full[i] && Untouched(i)) bw.Write((byte)1);
                else
                {
                    bw.Write((byte)2);
                    bw.Write(mask, i * TT, TT);
                }
            }
            return ms.ToArray();
        }
        bool Untouched(int i)
        {
            for (int k = i * TT, e = k + TT; k < e; k++)
                if (mask[k] != 255) return false;
            return true;
        }
        public void Load(byte[] data)
        {
            var br = new System.IO.BinaryReader(new System.IO.MemoryStream(data));
            int n = br.ReadInt32();
            if (n != P.Count) throw new Exception("planet size changed");
            Cleaned = 0;
            for (int i = 0; i < n; i++)
            {
                byte k = br.ReadByte();
                clean[i] = k == 0;
                if (k == 0)
                {
                    Array.Clear(mask, i * TT, TT);
                    left[i] = 0;
                    Cleaned++;
                }
                else if (k == 1)
                {
                    for (int j = 0; j < TT; j++) mask[i * TT + j] = 255;
                    left[i] = full[i];
                }
                else
                {
                    br.Read(mask, i * TT, TT);
                    int sum = 0;
                    for (int y = 0; y < T; y++)
                        for (int x = rowMin[i * T + y]; x <= rowMax[i * T + y]; x++) sum += mask[i * TT + y * T + x];
                    left[i] = sum;
                }
            }
            UploadAll();
        }
        public void ResetAll()
        {
            for (int i = 0; i < mask.Length; i++) mask[i] = 255;
            for (int i = 0; i < P.Count; i++)
            {
                left[i] = full[i];
                clean[i] = false;
            }
            Cleaned = 0;
            UploadAll();
        }
    }
}
