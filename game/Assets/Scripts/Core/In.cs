using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.Controls;

namespace GB
{
    public enum Device
    {
        Keys,
        Pad,
        Touch
    }

    /// One place for keyboard, mouse, controller and touch. It knows which was used last, so every hint on screen names the right
    /// button. The test bot takes over by setting Bot and writing the b* fields.
    public static class In
    {
        /// A menu is open, or a cutscene is playing. Either one takes the controls away from the player.
        public static bool Menu, Scene;
        public static bool Blocked => Menu || Scene;
        public static bool Bot, bFire, bAlt, bJump, bSprint, bInteract, bInteractHeld, bThrow;
        public static Vector2 bMove, bLook;
        public static int bSlot = -1;
        static bool bj;

        public static Device Device = Application.isMobilePlatform ? Device.Touch : Device.Keys;
        public static event System.Action Changed, Unplugged;

        static Keyboard K => Keyboard.current;
        static Mouse M => Mouse.current;
        static Gamepad G => Gamepad.current;
        static bool Held(Key k) => K != null && K[k].isPressed;
        static bool Hit(Key k) => !Bot && K != null && K[k].wasPressedThisFrame;
        static bool Pad(System.Func<Gamepad, ButtonControl> b) => G != null && b(G).isPressed;
        static bool PadHit(System.Func<Gamepad, ButtonControl> b) => !Bot && G != null && b(G).wasPressedThisFrame;
        static bool Touching => Device == Device.Touch;

        // ---------------- which device ----------------
        static bool ready;
        static float mouseT = -9;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void Reset()
        {
            InputSystem.onDeviceChange -= Plug;
            Changed = Unplugged = null;
            ready = hush = Menu = Scene = Bot = false;
        }
        static void Plug(InputDevice d, InputDeviceChange c)
        {
            if ((d is Gamepad || d is Joystick) && (c == InputDeviceChange.Added || c == InputDeviceChange.Removed))
                Debug.Log($"[input] {(c == InputDeviceChange.Added ? "connected" : "disconnected")}: {Describe(d)}");
            if (!(d is Gamepad)) return;
            if (c == InputDeviceChange.Added || c == InputDeviceChange.Reconnected || c == InputDeviceChange.Enabled)
                Pick(Device.Pad);
            else if ((c == InputDeviceChange.Removed || c == InputDeviceChange.Disconnected) && Device == Device.Pad)
            {
                foreach (var g in Gamepad.all)
                    if (g != d && g.added) return;
                Pick(Application.isMobilePlatform ? Device.Touch : Device.Keys);
                Unplugged?.Invoke();
            }
        }
        static string Describe(InputDevice d) => $"{d.description.product} ({d.layout}{(d is Gamepad ? "" : ", not a recognised gamepad")})";
        public static void Pick(Device d)
        {
            if (Device == d) return;
            Device = d;
            Changed?.Invoke();
        }
        static bool PadButton => G != null && (G.buttonSouth.isPressed || G.buttonWest.isPressed || G.buttonEast.isPressed ||
                                               G.buttonNorth.isPressed || G.startButton.isPressed || G.selectButton.isPressed ||
                                               G.rightTrigger.isPressed || G.leftTrigger.isPressed || G.leftShoulder.isPressed ||
                                               G.rightShoulder.isPressed);
        /// Called once a frame before anything reads input. A controller wins as soon as it is plugged in, and keeps the screen
        /// until a key, click or touch says otherwise.
        public static void Track()
        {
            if (!ready)
            {
                ready = true;
                InputSystem.onDeviceChange += Plug;
                // A browser counts clicking its address bar as leaving the game. A controller should keep working regardless.
                if (Application.platform == RuntimePlatform.WebGLPlayer)
                    InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
                foreach (var d in InputSystem.devices)
                    if (d is Gamepad || d is Joystick) Debug.Log($"[input] found: {Describe(d)}");
                if (G != null && !Bot) Pick(Device.Pad);
            }
            RumbleTick();
            if (Bot) return;
            bool touch = Touchscreen.current != null && Touchscreen.current.primaryTouch.press.isPressed,
                 click = M != null && (M.leftButton.isPressed || M.rightButton.isPressed) && !touch;
            if (M != null && (M.delta.ReadValue().sqrMagnitude > 9 || click)) mouseT = Time.unscaledTime;
            if (hush && !click && !touch && !PadButton && !Held(Key.Space) && !Held(Key.E) && !Held(Key.Enter)) hush = false;
            if (Menu && (MenuKeys != Vector2.zero || Hit(Key.Enter))) menuKeyT = Time.unscaledTime;
            if (touch)
                Pick(Device.Touch);
            else if (G != null && (G.leftStick.ReadValue().sqrMagnitude > .1f || G.rightStick.ReadValue().sqrMagnitude > .1f ||
                                   G.dpad.ReadValue().sqrMagnitude > .1f || PadButton))
                Pick(Device.Pad);
            else if (K != null && K.anyKey.wasPressedThisFrame || click && Device != Device.Touch)
                Pick(Device.Keys);
        }
        /// Whether a menu should show the mouse arrow. With a controller it only appears while the mouse moves.
        public static bool Arrow => Device == Device.Keys || Device == Device.Pad && Time.unscaledTime - mouseT < 1.5f;
        /// In menus the arrow keys and Enter work like a controller, until the mouse moves again.
        static float menuKeyT = -10;
        public static bool ByKeys => Device == Device.Keys && menuKeyT > mouseT;
        public static bool PadOrKeys => Device == Device.Pad || ByKeys;
        static bool hush;
        /// The press that closed a menu or a conversation must not also jump or grab, so wait until it is let go.
        public static void Hush() => hush = !Bot;

        // ---------------- naming the buttons ----------------
        static string Pic(string n) => $"<sprite name=\"{n}\">";
        static readonly Dictionary<string, string> keys = new Dictionary<string, string> {
            ["[USE]"] = Pic("key_e"),     ["[FIRE]"] = Pic("mouse_l"),    ["[SIG]"] = Pic("mouse_r"),
            ["[MOVE]"] = Pic("key_wasd"), ["[LOOK]"] = Pic("mouse_move"), ["[JUMP]"] = Pic("key_space"),
            ["[RUN]"] = Pic("key_shift"), ["[THROW]"] = Pic("key_f"),     ["[SWAP]"] = Pic("mouse_wheel"),
            ["[SHOP]"] = Pic("key_tab"),  ["[MAP]"] = Pic("key_m"),       ["[JOURNAL]"] = Pic("key_j"),
            ["[PAUSE]"] = Pic("key_esc"), ["[NEXT]"] = Pic("mouse_l"),   ["[BACK]"] = Pic("key_esc"),
        };
        static readonly Dictionary<string, string> pad = new Dictionary<string, string> {
            ["[USE]"] = Pic("pad_x"),
            ["[FIRE]"] = Pic("pad_rt"),
            ["[SIG]"] = Pic("pad_lt"),
            ["[MOVE]"] = Pic("pad_ls"),
            ["[LOOK]"] = Pic("pad_rs"),
            ["[JUMP]"] = Pic("pad_a"),
            ["[RUN]"] = Pic("pad_l3"),
            ["[THROW]"] = Pic("pad_b"),
            ["[SWAP]"] = Pic("pad_lb") + Pic("pad_rb"),
            ["[SHOP]"] = Pic("pad_y"),
            ["[MAP]"] = Pic("pad_view"),
            ["[JOURNAL]"] = Pic("pad_up"),
            ["[PAUSE]"] = Pic("pad_menu"),
            ["[NEXT]"] = Pic("pad_a"),
            ["[OK]"] = Pic("pad_a"),
            ["[BACK]"] = Pic("pad_b"),
            ["[MANY]"] = Pic("pad_x"),
            ["[ALL]"] = Pic("pad_y"),
            ["[PAGE]"] = Pic("pad_lb") + Pic("pad_rb"),
            ["[CAT]"] = Pic("pad_lt") + Pic("pad_rt"),
            ["[SCROLL]"] = Pic("pad_rs"),
            ["[ADJUST]"] = Pic("pad_dpad"),
        };
        static readonly Dictionary<string, string> touch = new Dictionary<string, string> {
            ["[USE]"] = Pic("tap_use"),
            ["[FIRE]"] = Pic("tap_fire"),
            ["[SIG]"] = Pic("tap_alt"),
            ["[MOVE]"] = "with your left thumb",
            ["[LOOK]"] = "with your right thumb",
            ["[JUMP]"] = Pic("tap_jump"),
            ["[RUN]"] = "(push the stick further)",
            ["[THROW]"] = Pic("tap_alt"),
            ["[SWAP]"] = "the tool icons",
            ["[SHOP]"] = Pic("tap_shop"),
            ["[MAP]"] = "Map",
            ["[JOURNAL]"] = "Journal",
            ["[PAUSE]"] = Pic("tap_pause"),
            ["[NEXT]"] = Pic("tap_next"),
        };
        /// Swaps names like [USE] for a picture of the button on whatever the player is holding.
        public static string Say(string s)
        {
            if (string.IsNullOrEmpty(s) || s.IndexOf('[') < 0) return s;
            foreach (var k in Device == Device.Pad ? pad : Touching ? touch : keys) s = s.Replace(k.Key, k.Value);
            return s;
        }
        public static string PadSay(string s)
        {
            foreach (var k in pad) s = s.Replace(k.Key, k.Value);
            return s;
        }

        // ---------------- playing ----------------
        public static Vector2 Move
        {
            get {
                if (Blocked) return default;
                if (Bot) return bMove;
                var v = new Vector2((Held(Key.D) || Held(Key.RightArrow) ? 1 : 0) - (Held(Key.A) || Held(Key.LeftArrow) ? 1 : 0),
                                    (Held(Key.W) || Held(Key.UpArrow) ? 1 : 0) - (Held(Key.S) || Held(Key.DownArrow) ? 1 : 0));
                if (G != null) v += G.leftStick.ReadValue();
                if (Touching) v += TouchPad.Move;
                return Vector2.ClampMagnitude(v, 1);
            }
        }
        public static Vector2 Look
        {
            get {
                if (Blocked) return default;
                if (Bot)
                {
                    var l = bLook;
                    bLook = default;
                    return l;
                }
                var v = M != null && !Touching && Cursor.lockState == CursorLockMode.Locked
                            ? M.delta.ReadValue() * (.085f * Settings.Sens)
                            : default;
                if (G != null)
                {
                    var r = G.rightStick.ReadValue();
                    v += r * (r.magnitude * 190 * Time.deltaTime * Settings.Sens * 1);
                }
                if (Touching) v += TouchPad.Look * Settings.Sens;
                if (Settings.InvertY) v.y = -v.y;
                return v;
            }
        }
        static bool Mouse1 => M != null && !Touching && M.leftButton.isPressed;
        static bool Off => Blocked || hush;
        public static bool Fire =>
            !Blocked && (Bot ? bFire : !hush && (Mouse1 || Pad(g => g.rightTrigger) || TouchPad.Held("fire")));
        public static bool FireDown
        {
            get {
                if (Blocked) return false;
                if (Bot) return bFire;
                return !hush &&
                       (Mouse1 && M.leftButton.wasPressedThisFrame || PadHit(g => g.rightTrigger) || TouchPad.Down("fire"));
            }
        }
        public static bool Alt => !Blocked && (Bot ? bAlt
                                                   : !hush && (M != null && !Touching && M.rightButton.isPressed ||
                                                               Pad(g => g.leftTrigger) || TouchPad.Held("alt")));
        public static bool AltDown
        {
            get {
                if (Blocked) return false;
                if (Bot) return bAlt;
                return !hush && (M != null && !Touching && M.rightButton.wasPressedThisFrame || PadHit(g => g.leftTrigger) ||
                                 TouchPad.Down("alt"));
            }
        }
        public static bool Jump =>
            !Blocked && (Bot ? bJump : !hush && (Held(Key.Space) || Pad(g => g.buttonSouth) || TouchPad.Held("jump")));
        public static bool JumpDown
        {
            get {
                if (Blocked) return false;
                if (Bot)
                {
                    bool d = bJump && !bj;
                    bj = bJump;
                    return d;
                }
                return !hush && (Hit(Key.Space) || PadHit(g => g.buttonSouth) || TouchPad.Down("jump"));
            }
        }
        /// Holding a stick button down is tiring, so a full push on the stick also counts as running.
        public static bool Sprint =>
            !Blocked &&
            (Bot ? bSprint
                 : Held(Key.LeftShift) || Pad(g => g.leftStickButton) ||
                       Device == Device.Pad && G != null && G.leftStick.ReadValue().magnitude > .97f || Touching && TouchPad.Run);
        /// Held to aim a throw, let go to throw.
        public static bool Throw => !Off && (Bot ? bThrow : Held(Key.F) || Pad(g => g.buttonEast) || TouchPad.Held("throw"));
        public static bool InteractHeld => !Blocked && (Bot ? bInteractHeld : !hush && (Held(Key.E) || Pad(g => g.buttonWest) || TouchPad.Held("use")));
        public static bool Interact
        {
            get {
                if (Blocked) return false;
                if (Bot)
                {
                    bool d = bInteract;
                    bInteract = false;
                    return d;
                }
                return !hush && (Hit(Key.E) || PadHit(g => g.buttonWest) || TouchPad.Down("use"));
            }
        }
        /// Requested slot 0-7, or -1. The shoulder buttons and wheel are reported through Cycle.
        public static int Slot
        {
            get {
                if (Blocked) return -1;
                if (Bot)
                {
                    int s = bSlot;
                    bSlot = -1;
                    return s;
                }
                for (int i = 0; i < 8; i++)
                    if (Hit(Key.Digit1 + i)) return i;
                return TouchPad.Slot;
            }
        }
        public static int Cycle
        {
            get {
                if (Blocked || Bot) return 0;
                float s = M != null ? M.scroll.ReadValue().y : 0;
                return s > .1f || PadHit(g => g.leftShoulder)? -1 : s < -.1f || PadHit(g => g.rightShoulder)? 1 : 0;
            }
        }

        // ---------------- menus ----------------
        public static bool Shop => Hit(Key.Tab) || PadHit(g => g.buttonNorth) || TouchPad.Down("shop");
        public static bool MapKey => Hit(Key.M) || PadHit(g => g.selectButton) || TouchPad.Down("map");
        public static bool Journal => Hit(Key.J) || PadHit(g => g.dpad.up) || TouchPad.Down("journal");
        public static bool Esc => Hit(Key.Escape) || PadHit(g => g.startButton) || TouchPad.Down("pause");
        /// Spinning the globe on the map: drag with the mouse, either stick, or a finger.
        public static Vector2 MapSpin
        {
            get {
                if (Bot) return default;
                var v = M != null && (M.leftButton.isPressed || M.rightButton.isPressed) ? M.delta.ReadValue() * .25f : default;
                if (G != null) v += (G.leftStick.ReadValue() + G.rightStick.ReadValue()) * 160 * Time.unscaledDeltaTime;
                v += (MenuKeys + new Vector2((Held(Key.D) ? 1 : 0) - (Held(Key.A) ? 1 : 0), (Held(Key.W) ? 1 : 0) - (Held(Key.S) ? 1 : 0))) * 120 * Time.unscaledDeltaTime;
                if (Touchscreen.current != null && Touchscreen.current.primaryTouch.press.isPressed) v += Touchscreen.current.primaryTouch.delta.ReadValue() * .25f;
                return v;
            }
        }
        public static float Zoom => Bot ? 0 : (M != null ? Mathf.Clamp(M.scroll.ReadValue().y, -1, 1) : 0) +
                                             (G != null ? (G.rightTrigger.ReadValue() - G.leftTrigger.ReadValue()) * Time.unscaledDeltaTime * 3 : 0);
        public static bool Back => PadHit(g => g.buttonEast);
        public static bool Submit => PadHit(g => g.buttonSouth) || Hit(Key.Enter);
        public static bool Many => PadHit(g => g.buttonWest);
        public static bool All => PadHit(g => g.buttonNorth);
        public static int Page => (PadHit(g => g.rightShoulder) ? 1 : 0) - (PadHit(g => g.leftShoulder) ? 1 : 0);
        public static int Category => (PadHit(g => g.rightTrigger) ? 1 : 0) - (PadHit(g => g.leftTrigger) ? 1 : 0);
        public static float Reel => Bot || G == null ? 0 : G.rightStick.ReadValue().y;
        public static bool Next =>
            Hit(Key.Enter) || Hit(Key.Space) || Hit(Key.E) || !Bot && M != null && M.leftButton.wasPressedThisFrame ||
            PadHit(g => g.buttonSouth) || PadHit(g => g.rightTrigger) ||
            !Bot && Touchscreen.current != null && Touchscreen.current.primaryTouch.press.wasPressedThisFrame;
        static Vector2 MenuKeys => new Vector2((Held(Key.RightArrow) ? 1 : 0) - (Held(Key.LeftArrow) ? 1 : 0),
                                               (Held(Key.UpArrow) ? 1 : 0) - (Held(Key.DownArrow) ? 1 : 0));
        static float navT;
        static Vector2Int navD;
        /// Menu movement from the stick or d-pad: one step per push, then repeating while held.
        public static Vector2Int Nav
        {
            get {
                if (Bot) return default;
                var v = MenuKeys + (G == null ? default : G.leftStick.ReadValue() + G.dpad.ReadValue());
                if (v.magnitude < .5f)
                {
                    navT = 0;
                    return default;
                }
                var d = Mathf.Abs(v.x) > Mathf.Abs(v.y)? new Vector2Int(v.x > 0 ? 1 : -1, 0)
                    : new Vector2Int(0, v.y > 0 ? 1 : -1);
                if (d != navD) navT = 0;
                if (Time.unscaledTime < navT) return default;
                navT = Time.unscaledTime + (navT == 0 ? .34f : .12f);
                return navD = d;
            }
        }

        // ---------------- rumble ----------------
        static float rumT, rumLow, rumHigh;
        static bool rumbling;
        public static void Rumble(float low, float high, float time)
        {
            if (Bot || Device != Device.Pad || !Settings.Rumble || G == null) return;
            rumLow = Mathf.Max(rumLow, low);
            rumHigh = Mathf.Max(rumHigh, high);
            rumT = Mathf.Max(rumT, time);
        }
        static void RumbleTick()
        {
            if (G == null) return;
            if (rumT > 0 && Time.timeScale > 0)
            {
                rumT -= Time.unscaledDeltaTime;
                rumbling = true;
                G.SetMotorSpeeds(rumLow, rumHigh);
                rumLow = Mathf.MoveTowards(rumLow, 0, Time.unscaledDeltaTime * 1.5f);
                rumHigh = Mathf.MoveTowards(rumHigh, 0, Time.unscaledDeltaTime * 2);
            }
            else if (rumbling)
            {
                rumbling = false;
                rumT = rumLow = rumHigh = 0;
                G.SetMotorSpeeds(0, 0);
            }
        }
        public static void StopRumble()
        {
            rumT = 0;
            if (G != null) G.SetMotorSpeeds(0, 0);
            rumbling = false;
        }
    }

    public static class Settings
    {
        static float F(string k, float d) => PlayerPrefs.GetFloat(k, d);
        static void S(string k, float v) => PlayerPrefs.SetFloat(k, v);
        public static float Sens
        {
            get => F("sens", 1);
            set => S("sens", value);
        }
        public static float Fov
        {
            get => F("fov", 75);
            set => S("fov", value);
        }
        public static float Sfx
        {
            get => F("sfx", .9f);
            set => S("sfx", value);
        }
        public static float Music
        {
            get => F("music", .5f);
            set => S("music", value);
        }
        public static float Voice
        {
            get => F("voice", 1);
            set => S("voice", value);
        }
        public static float Quality
        {
            get => F("quality", Application.platform == RuntimePlatform.WebGLPlayer && !Lite.On ? .8f : 1);
            set => S("quality", value);
        }
        public static float Ui
        {
            get => F("ui", 1);
            set => S("ui", value);
        }
        public static float Shake
        {
            get => F("shake", 1);
            set => S("shake", value);
        }
        static bool B(string k, bool d) => F(k, d? 1: 0) > .5f;
        public static bool Bob
        {
            get => B("bob", true);
            set => S("bob", value? 1: 0);
        }
        public static bool InvertY
        {
            get => B("invert", false);
            set => S("invert", value? 1: 0);
        }
        public static bool Rumble
        {
            get => B("rumble", true);
            set => S("rumble", value? 1: 0);
        }
    }
}
