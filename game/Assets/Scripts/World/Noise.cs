using UnityEngine;

namespace GB
{
    /// Classic 3D gradient noise, seeded once. Used for the terrain, biomes and glitter drifts.
    public static class Noise
    {
        static readonly int[] p = new int[512];
        static readonly Vector3[] g = new Vector3[16];
        static Noise()
        {
            var r = new System.Random(1381);
            var perm = new int[256];
            for (int i = 0; i < 256; i++) perm[i] = i;
            for (int i = 255; i > 0; i--)
            {
                int j = r.Next(i + 1);
                (perm[i], perm[j]) = (perm[j], perm[i]);
            }
            for (int i = 0; i < 512; i++) p[i] = perm[i & 255];
            for (int i = 0; i < 16; i++)
            {
                float a = (float)(r.NextDouble() * Mathf.PI * 2), z = (float)(r.NextDouble() * 2 - 1), s = Mathf.Sqrt(1 - z * z);
                g[i] = new Vector3(Mathf.Cos(a) * s, Mathf.Sin(a) * s, z);
            }
        }
        static float Fade(float t) => t * t * t * (t * (t * 6 - 15) + 10);
        static float Dot(int h, float x, float y, float z)
        {
            var v = g[h & 15];
            return v.x * x + v.y * y + v.z * z;
        }
        /// About -1..1.
        public static float N(float x, float y, float z)
        {
            int X = Mathf.FloorToInt(x), Y = Mathf.FloorToInt(y), Z = Mathf.FloorToInt(z);
            x -= X; y -= Y; z -= Z;
            X &= 255; Y &= 255; Z &= 255;
            float u = Fade(x), v = Fade(y), w = Fade(z);
            int A = p[X] + Y, AA = p[A] + Z, AB = p[A + 1] + Z, B = p[X + 1] + Y, BA = p[B] + Z, BB = p[B + 1] + Z;
            float r = Mathf.Lerp(Mathf.Lerp(Mathf.Lerp(Dot(p[AA], x, y, z), Dot(p[BA], x - 1, y, z), u),
                                            Mathf.Lerp(Dot(p[AB], x, y - 1, z), Dot(p[BB], x - 1, y - 1, z), u), v),
                                 Mathf.Lerp(Mathf.Lerp(Dot(p[AA + 1], x, y, z - 1), Dot(p[BA + 1], x - 1, y, z - 1), u),
                                            Mathf.Lerp(Dot(p[AB + 1], x, y - 1, z - 1), Dot(p[BB + 1], x - 1, y - 1, z - 1), u), v), w);
            return r * 1.6f;
        }
        public static float N(Vector3 v) => N(v.x, v.y, v.z);
        public static float Fbm(Vector3 v, int oct, float lac = 2.03f, float gain = .5f)
        {
            float s = 0, a = 1, n = 0;
            for (int i = 0; i < oct; i++)
            {
                s += N(v) * a;
                n += a;
                a *= gain;
                v = v * lac + new Vector3(19.1f, 7.3f, 3.7f);
            }
            return s / n;
        }
        /// Cheap stable hash to 0..1.
        public static float Hash(int i)
        {
            uint h = (uint)i * 747796405u + 2891336453u;
            h = ((h >> (int)((h >> 28) + 4u)) ^ h) * 277803737u;
            h = (h >> 22) ^ h;
            return (h & 0xffffff) / 16777216f;
        }
    }
}
