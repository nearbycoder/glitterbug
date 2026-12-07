using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace GB
{
    /// What a menu element does. The same entry serves mouse, touch and controller.
    public class Nav
    {
        public Action act, many, hover;
        public Action<int> adjust;
    }

    /// Shared UI Toolkit helpers.
    public static class X
    {
        static readonly Dictionary<string, Texture2D> icons = new Dictionary<string, Texture2D>();
        public static T Cls<T>(this T e, string c)
            where T : VisualElement
        {
            foreach (var s in c.Split(' '))
                if (s.Length > 0) e.AddToClassList(s);
            return e;
        }
        public static VisualElement E(this VisualElement p, string c = "", bool pick = false)
        {
            var e = new VisualElement { pickingMode = pick ? PickingMode.Position : PickingMode.Ignore }.Cls(c);
            p.Add(e);
            return e;
        }
        public static Label L(this VisualElement p, string t, string c = "")
        {
            var e = new Label(t) { pickingMode = PickingMode.Ignore }.Cls(c);
            p.Add(e);
            return e;
        }
        public static Texture2D Tex(string n)
        {
            if (n == null) return null;
            if (icons.TryGetValue(n, out var t) && t) return t;
            t = Resources.Load<Texture2D>(n.Contains("/") ? n : "Icons/" + n);
            if (!t) Debug.LogWarning("missing icon " + n);
            return icons[n] = t;
        }
        public static VisualElement Ic(this VisualElement p, string n, string c = "")
        {
            var e = p.E("icon " + c);
            e.style.backgroundImage = Tex(n);
            return e;
        }
        public static VisualElement Pic(this VisualElement p, string n, string c = "")
        {
            var e = p.E(c);
            var t = Resources.Load<Texture2D>(n);
            if (t) e.style.backgroundImage = t;
            return e;
        }
        public static void SetIcon(this VisualElement e, string n) => e.style.backgroundImage = Tex(n);
        public static void On(this VisualElement e, string c, bool v) => e.EnableInClassList(c, v);
        public static void Show(this VisualElement e, bool v) => e.EnableInClassList("hide", !v);
        public static void Set(this Label l, string s)
        {
            if (l.text != s) l.text = s;
        }
        public static (VisualElement r, VisualElement f) Bar(this VisualElement p, string c = "")
        {
            var r = p.E("bar " + c);
            return (r, r.E("f"));
        }
        public static void Frac(this VisualElement f, float v) => f.style.width = Length.Percent(Mathf.Clamp01(v) * 100);

        /// Makes any element work with a click, a tap and the controller.
        public static T Go<T>(this T e, Action act, Action hover = null, Action many = null, Action<int> adjust = null)
            where T : VisualElement
        {
            e.AddToClassList("nav");
            e.pickingMode = PickingMode.Position;
            e.userData = new Nav { act = act, hover = hover, many = many, adjust = adjust };
            e.RegisterCallback<ClickEvent>(v =>
                                           {
                                               if (act != null)
                                               {
                                                   v.StopPropagation();
                                                   act();
                                               }
                                           });
            if (many != null)
                e.RegisterCallback<PointerDownEvent>(v =>
                                                     {
                                                         if (v.button == 1) many();
                                                     });
            e.RegisterCallback<PointerEnterEvent>(
                _ =>
                {
                    if (In.Device != Device.Keys) return;
                    Sfx.Play("hover", .3f);
                    hover?.Invoke();
                });
            return e;
        }
        public static VisualElement B(this VisualElement p, string t, Action a, string c = "", string icon = null)
        {
            var b = p.E("btn " + c, true);
            b.E("gloss");
            if (icon != null) b.Ic(icon);
            b.L(t, "h bt");
            return b.Go(() =>
                        {
                            Sfx.Play("click", .7f);
                            a();
                        });
        }
        public static void Text(this VisualElement b, string t) => b.Q<Label>(null, "bt").Set(t);
    }
}
