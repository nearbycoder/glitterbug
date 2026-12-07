"""Draws the button pictures (Xbox controller, keyboard and mouse) that sit inside on-screen text.
Run:  uv run --with pillow --with resvg-py python art/ui/buttons.py"""
import io, json, os
from PIL import Image
import resvg_py

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '../../game/Assets/UI/')
FONT = os.path.join(HERE, '../../game/Assets/Resources/Fonts/Fredoka-Bold.ttf')
H, PAD, W = 128, 6, 1024


def text(x, y, s, size, fill='#fff'):
    return f'<text x="{x}" y="{y + size * .35}" font-family="Fredoka" font-size="{size}" text-anchor="middle" fill="{fill}">{s}</text>'


def face(ch, c, dark):
    return 100, (f'<circle cx="50" cy="50" r="48" fill="{dark}"/><circle cx="50" cy="48" r="43" fill="{c}"/>'
                 f'<path d="M12 40a39 39 0 0 1 76 0c-12-9-64-9-76 0z" fill="#fff" opacity=".22"/>' + text(50, 49, ch, 62))


BODY, RIM = '#2c2a3a', '#f7f2e6'


def bumper(ch):
    left = ch[0] == 'L'
    d = 'M34 20H112a14 14 0 0 1 14 14V66a14 14 0 0 1-14 14H18A14 14 0 0 1 4 66V50C4 32 16 20 34 20z'
    t = '' if left else ' transform="translate(130 0) scale(-1 1)"'
    return 130, f'<g{t}><path d="{d}" fill="{BODY}" stroke="{RIM}" stroke-width="6"/></g>' + text(65, 50, ch, 44)


def trigger(ch):
    left = ch[0] == 'L'
    d = 'M52 4H74a18 18 0 0 1 18 18V82a14 14 0 0 1-14 14H22A14 14 0 0 1 8 82V58C8 26 24 4 52 4z'
    t = '' if left else ' transform="translate(100 0) scale(-1 1)"'
    return 100, f'<g{t}><path d="{d}" fill="{BODY}" stroke="{RIM}" stroke-width="6"/></g>' + text(50, 58, ch, 44)


def stick(ch, extra=''):
    return 100, (f'<circle cx="50" cy="50" r="46" fill="{BODY}" stroke="{RIM}" stroke-width="6"/>' + text(50, 50, ch, 54) + extra)


ARROWS = ''.join(f'<path d="M50 8l9 10H41z" fill="#ffc83c" transform="rotate({a} 50 50)"/>' for a in (0, 90, 180, 270))
PRESS = '<path d="M50 20l8-10H42zM50 80l8 10H42z" fill="#fff"/>'


def small(inner):
    return 100, f'<circle cx="50" cy="50" r="45" fill="{BODY}" stroke="{RIM}" stroke-width="6"/>' + inner


def dpad(up):
    arm = 'M36 8h28v28h28v28H64v28H36V64H8V36h28z'
    return 100, (f'<path d="{arm}" fill="{BODY}" stroke="{RIM}" stroke-width="6" stroke-linejoin="round"/>' +
                 ('<path d="M39 11h22v25l-11 10-11-10z" fill="#fff"/>' if up else ''))


def cap(s, w=100, size=56):
    return w, (f'<rect x="4" y="6" width="{w - 8}" height="90" rx="20" fill="#2a1d44"/>'
               f'<rect x="9" y="10" width="{w - 18}" height="74" rx="15" fill="#fff3d9"/>' + text(w / 2, 47, s, size, '#2a1d44'))


def mouse(inner):
    return 78, ('<rect x="8" y="4" width="62" height="92" rx="31" fill="#fff3d9" stroke="#2a1d44" stroke-width="7"/>' + inner +
                '<path d="M8 43h62M39 6v37" stroke="#2a1d44" stroke-width="5"/>')


HOT = '#ff6353'
B = dict(
    pad_a=face('A', '#5fb336', '#2f6b17'), pad_b=face('B', '#e2473a', '#861d15'), pad_x=face('X', '#2f86dd', '#124a83'),
    pad_y=face('Y', '#f2b51d', '#8f6503'), pad_lb=bumper('LB'), pad_rb=bumper('RB'), pad_lt=trigger('LT'), pad_rt=trigger('RT'),
    pad_ls=stick('L', ARROWS), pad_rs=stick('R', ARROWS), pad_l3=stick('L', PRESS), pad_dpad=dpad(False), pad_up=dpad(True),
    pad_view=small('<path d="M27 30h30v22H27z" fill="none" stroke="#fff" stroke-width="6" stroke-linejoin="round"/><path d="M43 46h30v24H43z" fill="#2c2a3a" stroke="#fff" stroke-width="6" stroke-linejoin="round"/>'),
    pad_menu=small('<path d="M27 34h46M27 50h46M27 66h46" stroke="#fff" stroke-width="8" stroke-linecap="round"/>'),
    pad_r3=stick('R', PRESS), pad_right=(100, dpad(True)[1].replace('fill="#fff"/>', 'fill="#fff" transform="rotate(90 50 50)"/>')), tap_stick=stick('', ARROWS),
    **{'key_' + c.lower(): cap(c) for c in 'EQIFMJ'}, key_tab=cap('Tab', 136, 48), key_shift=cap('Shift', 168, 48), key_ctrl=cap('Ctrl', 140, 48),
    key_space=cap('Space', 184, 48), key_esc=cap('Esc', 136, 48), key_wasd=cap('W A S D', 232, 48),
    mouse_l=mouse(f'<path d="M39 8v35H11V35C11 19 23 8 39 8z" fill="{HOT}"/>'),
    mouse_r=mouse(f'<path d="M39 8v35h28V35C67 19 55 8 39 8z" fill="{HOT}"/>'),
    mouse_move=(120, '<rect x="33" y="10" width="54" height="80" rx="27" fill="#fff3d9" stroke="#2a1d44" stroke-width="7"/><path d="M33 44h54M60 12v32" stroke="#2a1d44" stroke-width="5"/>'
                f'<path d="M4 50l16-13v26zM116 50l-16-13v26z" fill="{HOT}" stroke="#2a1d44" stroke-width="4" stroke-linejoin="round"/>'),
    mouse_wheel=(78, '<rect x="8" y="4" width="62" height="92" rx="31" fill="#fff3d9" stroke="#2a1d44" stroke-width="7"/>'
                 f'<rect x="30" y="20" width="18" height="34" rx="9" fill="{HOT}" stroke="#2a1d44" stroke-width="5"/>'),
)

sheet = Image.new('RGBA', (W, W), (0, 0, 0, 0))
x = y = PAD
rects = []
for n, (w, s) in B.items():
    pw = round(w * H / 100)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 100" width="{pw}" height="{H}">{s}</svg>'
    im = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=svg, font_files=[FONT])))).convert('RGBA')
    if x + pw + PAD > W:
        x, y = PAD, y + H + PAD * 2
    sheet.paste(im, (x, y))
    rects.append(dict(name=n, x=x, y=W - y - H, w=pw, h=H))
    x += pw + PAD * 2
for n, ic, c in (('tap_fire', 'hand-grabbing', '#e4483a'), ('tap_use', 'hand-pointing', '#1f8f62'), ('tap_alt', 'star-four', '#7b4ec7'), ('tap_jump', 'arrow-fat-up', '#3b2b5c'),
                 ('tap_crouch', 'caret-double-down', '#3b2b5c'), ('tap_shop', 'shopping-bag', '#3b2b5c'), ('tap_knacks', 'sparkle', '#3b2b5c'), ('tap_pause', 'pause', '#3b2b5c'), ('tap_next', 'hand-tap', '#9b5a10')):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="{H}" height="{H}"><circle cx="50" cy="50" r="45" fill="{c}" stroke="#fff" stroke-width="5"/></svg>'
    im = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=svg)))).convert('RGBA')
    ico = Image.open(os.path.join(HERE, '../../game/Assets/Resources/Icons', ic + '.png')).convert('RGBA').resize((76, 76), Image.LANCZOS)
    im.alpha_composite(ico, (26, 26))
    if x + H + PAD > W:
        x, y = PAD, y + H + PAD * 2
    sheet.paste(im, (x, y))
    rects.append(dict(name=n, x=x, y=W - y - H, w=H, h=H))
    x += H + PAD * 2
sheet.save(OUT + 'Buttons.png')
json.dump(dict(rects=rects), open(OUT + 'Buttons.json', 'w'), indent=1)
bg = Image.new('RGBA', sheet.size, (36, 26, 61, 255)); bg.paste((255, 243, 217, 255), (0, 0, 512, W))
bg.alpha_composite(sheet)
bg.crop((0, 0, W, y + H + PAD)).convert('RGB').save(os.environ.get('PREVIEW', '/dev/null'), 'PNG') if os.environ.get('PREVIEW') else None
print(len(rects), 'buttons')
