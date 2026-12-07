using System;

namespace GB
{
    /// Number formatting for the interface.
    public static class Num
    {
        static readonly string[] S = { "", "k", "m", "b", "t", "qa", "qi" };
        static readonly System.Globalization.CultureInfo C = System.Globalization.CultureInfo.InvariantCulture;
        public static string Short(double v)
        {
            if (v < 0) return "-" + Short(-v);
            if (v < 1000) return v < 100 && v % 1 > .004 ? v.ToString("0.##", C) : v.ToString("0", C);
            int i = 0;
            while (v >= 1000 && i < S.Length - 1)
            {
                v /= 1000;
                i++;
            }
            return (v < 10 ? v.ToString("0.00", C) : v < 100 ? v.ToString("0.0", C) : v.ToString("0", C)) + S[i];
        }
        public static string Money(double v) => "$" + Short(Math.Floor(v));
        public static string Full(long v) => v.ToString("#,0", C);
        public static string Kg(double kg)
        {
            if (kg < 10) return kg.ToString("0.0", C) + " kg";
            if (kg < 1000) return kg.ToString("0", C) + " kg";
            return Short(kg / 1000) + " t";
        }
        public static string Time(double s)
        {
            int t = (int)s;
            int h = t / 3600, m = t / 60 % 60, c = t % 60;
            return h > 0 ? $"{h}:{m:00}:{c:00}" : $"{m}:{c:00}";
        }
        public static string Pct(double v)
        {
            v *= 100;
            if (v >= 99.95 && v < 100) return "99.9%";
            return (Math.Abs(v) >= 10 ? v.ToString("0", C) : v.ToString("0.#", C)) + "%";
        }
    }
}
