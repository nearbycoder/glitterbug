# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy", "pillow", "opencv-python-headless"]
# ///
"""Cuts the trailer together: footage, lettering, logo and grade.

  uv run art/trailer/edit.py draft           quick version from build/trailer/draft
  uv run art/trailer/edit.py                 full version from build/trailer/shots
  uv run art/trailer/edit.py draft 26 38     only these seconds

The shots are filmed in the game by Film.cs. The pictures go to build/trailer/cut; mix.py makes the sound and joins
the two. Times are seconds from the start; the drop lands on a bar of the music at 29.0 and the bars are 2.0436 s."""
import math, os, subprocess, sys
from multiprocessing import Pool

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T = f'{ROOT}/build/trailer'
FONTS = f'{ROOT}/game/Assets/Resources/Fonts'
DRAFT = 'draft' in sys.argv
SPAN = [float(a) for a in sys.argv[1:] if a.replace('.', '').isdigit()]
W, H = (960, 540) if DRAFT else (1920, 1080)
U = H / 1080
FPS = 30
BAR = 2.0436
DROP = 29.0
def B(k): return DROP + BAR * k
END = 95.0
SRC = f'{T}/{"draft" if DRAFT else "shots"}'
URL = 'nearbycoder.github.io/glitterbug'

# When it starts, which clip, how far into the clip, and extras: z = punch in, flash = white flash, fade = fade in.
CUTS = [
    # act 1: wonder
    (0, 'A_space', 0, dict(fade=1.6)), (6.4, 'B_descend', 1.0, dict(fade=.4)),
    # act 2: the mess, and the job
    (12.1, 'C_wreck', .3, {}), (15.3, 'D_mop', 0, {}), (22.0, 'E_sign', 0, {}), (25.2, 'F_tooth', .2, {}),
    # act 3: the drop
    (DROP, 'G_sweep', .4, dict(z=.12, flash=1)), (30.1, 'H_pack', .35, dict(z=.08)), (31.15, 'I_fire', .25, dict(z=.1)),
    (33.0, 'J_stripe', .2, dict(z=.04)),
    (39.0, 'K_brush', .3, dict(z=.06)), (40.9, 'L_mega', .2, dict(z=.08)), (42.7, 'M_hover', .3, dict(z=.06)),
    (46.2, 'N_bunbot', .3, {}), (48.0, 'O_bugs', .2, {}),
    (51.4, 'P_fuser', .2, {}), (54.4, 'Q_pad', .2, dict(z=.06)),
    # act 4: night
    (B(14), 'R_balloons', .2, dict(fade=.35)), (60.7, 'S_wreck_night', .2, {}), (62.7, 'T_card', .2, {}),
    (65.4, 'U_confetti', .4, {}), (70.1, 'V_night_base', 2.4, {}),
    # act 5: the party
    (B(21), 'X_clean', .2, dict(flash=.6)), (78.0, 'Y_party', 1.2, {}),
    (B(25), 'Z_title', 2.0, dict(flash=1.3)), (88.4, None, 0, {}),
    # the tag
    (88.9, 'W_tag', .3, dict(fade=.25)), (END, None, 0, {}),
]
# Cinema bars: how far closed at this time.
BARS = [(0, 1), (25.1, 1), (25.35, 0), (99, 0)]
# Lettering that slams in: from, to, text, size, x, y, tilt
WORDS = [
    (DROP + .1, 30.1, 'SWEEP IT!', 230, .5, .3, -4),
    (30.14, 31.15, 'PACK IT!', 230, .5, .3, 3),
    (31.22, 32.6, 'FIRE IT!', 250, .5, .3, -3),
    (39.0, 40.9, 'TOOTHBRUSH...', 120, .5, .2, -3),
    (40.95, 42.7, 'MEGA BROOM!', 150, .5, .2, 3),
    (42.75, 45.6, 'HOOVERCRAFT!', 170, .5, .2, -3),
    (47.2, 48.0, 'BUNBOTS', 140, .5, .22, 3),
    (48.05, 49.5, 'GLITTERBUGS', 140, .5, .22, -3),
    (54.6, 56.6, 'DISCO GEMS!', 170, .5, .24, -3),
    (58.4, 60.6, '120 LOST BALLOONS', 110, .5, .78, -2),
    (60.8, 62.6, '24 PARTY WRECKS', 110, .5, .78, 2),
]
# Camera kicks: time, strength
KICKS = [(12.1, .5), (DROP, 1.3), (30.14, .7), (31.22, .7), (31.7, 1), (39.0, .4), (40.95, .6), (42.75, .7), (54.6, .6), (B(21), .6), (B(25), 1.6)]
CREAM, PINK, PINK_DARK, PLUM, BUTTER = (255, 247, 236), (255, 143, 199), (224, 85, 156), (59, 40, 88), (255, 214, 110)


def ease(k):
    k = min(1, max(0, k))
    return k * k * (3 - 2 * k)


def out(k, p=3):
    return 1 - (1 - min(1, max(0, k))) ** p


def curve(points, t):
    for (a, x), (b, y) in zip(points, points[1:]):
        if a <= t <= b: return x + (y - x) * ease((t - a) / max(1e-6, b - a))
    return points[-1][1]


# ---------------- lettering ----------------
def big(text, size, fill=CREAM, drop=PINK_DARK):
    """Chunky cream letters with a plum edge and a candy-coloured drop, like the game's logo."""
    s = int(size * U)
    font = ImageFont.truetype(f'{FONTS}/Fredoka-Bold.ttf', s)
    edge, pad = max(2, s // 12), s // 2
    x0, y0, x1, y1 = ImageDraw.Draw(Image.new('L', (8, 8))).textbbox((0, 0), text, font=font, stroke_width=edge)
    w, h = x1 - x0 + pad * 2, y1 - y0 + pad * 2

    def mask(stroke, down=0):
        m = Image.new('L', (w, h))
        ImageDraw.Draw(m).text((pad - x0, pad - y0 + down), text, font=font, fill=255, stroke_width=stroke, stroke_fill=255)
        return m

    im = Image.new('RGBA', (w, h))
    shadow = mask(edge, s // 7).filter(ImageFilter.GaussianBlur(s / 12))
    im.paste((40, 20, 70, 255), (0, 0), shadow.point(lambda v: int(v * .5)))
    depth = s // 11
    for k in range(depth, 0, -1): im.paste((*PLUM, 255), (0, 0), mask(edge, k))
    for k in range(depth, 0, -1): im.paste((*drop, 255), (0, 0), mask(0, k))
    im.paste((*PLUM, 255), (0, 0), mask(edge))
    im.paste((*fill, 255), (0, 0), mask(0))
    face = np.array(mask(0)).astype(float)
    shine = np.clip(face - np.roll(face, max(1, s // 30), 0), 0, 255) * .55
    im.paste((255, 255, 255, 255), (0, 0), Image.fromarray(shine.astype(np.uint8)))
    return np.array(im).astype(np.float32) / 255


def small(text, size, colour=CREAM, track=0):
    font = ImageFont.truetype(f'{FONTS}/Nunito-Black.ttf', int(size * U))
    gap = track * U
    w, h = int(sum(font.getlength(c) + gap for c in text)) + 80, int(size * U * 1.9)
    im, shadow = Image.new('RGBA', (w, h)), Image.new('L', (w, h))

    def write(on, down, fill):
        x = 40
        for c in text:
            ImageDraw.Draw(on).text((x, h * .2 + down), c, font=font, fill=fill)
            x += font.getlength(c) + gap

    write(shadow, 4 * U, 255)
    im.paste((40, 20, 70, 255), (0, 0), shadow.filter(ImageFilter.GaussianBlur(6 * U)).point(lambda v: min(255, int(v * 1.5))))
    write(im, 0, (*colour, 255))
    return np.array(im).astype(np.float32) / 255


def logo():
    """GLITTER over BUG, tilted, as on the title screen."""
    a = big('GLITTER', 190)
    b = big('BUG', 240, fill=PINK, drop=PLUM)
    w = max(a.shape[1], b.shape[1] + int(150 * U))
    h = a.shape[0] + b.shape[0] - int(170 * U)
    im = np.zeros((h, w, 4), np.float32)

    def over(src, x, y):
        hh, ww = src.shape[:2]
        dst = im[y:y + hh, x:x + ww]
        al = src[..., 3:]
        dst[..., :3] = src[..., :3] * al + dst[..., :3] * (1 - al)
        dst[..., 3:] = al + dst[..., 3:] * (1 - al)

    over(a, 0, 0)
    over(b, w - b.shape[1], h - b.shape[0])
    m = cv2.getRotationMatrix2D((w / 2, h / 2), 4, 1)
    return cv2.warpAffine(im, m, (w, h), flags=cv2.INTER_LINEAR)


def put(fr, im, x, y, scale=1, tilt=0, a=1):
    """Lays a picture over the frame, centred, scaled and tilted."""
    if a <= 0: return fr
    h, w = im.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), tilt, scale)
    m[0, 2] += x * W - w / 2
    m[1, 2] += y * H - h / 2
    pre = im.copy()
    pre[..., :3] *= pre[..., 3:]
    q = cv2.warpAffine(pre, m, (W, H), flags=cv2.INTER_AREA if scale < .7 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    return fr * (1 - q[..., 3:] * a) + q[..., :3] * a


cache = {}


def art(key, make):
    if key not in cache: cache[key] = make()
    return cache[key]


# ---------------- look ----------------
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
VIGNETTE = np.clip(1.04 - .3 * (((XX / W - .5) * 1.12) ** 2 + ((YY / H - .5) * 1.05) ** 2) * 1.9, 0, 1)[..., None]


def pool(x, y, rx, ry):
    """A soft dark pool behind lettering."""
    return np.exp(-(((XX / W - x) / rx) ** 2 + ((YY / H - y) / ry) ** 2))[..., None]


def look(fr):
    """A soft pastel bloom, a little more contrast and colour, a gentle vignette."""
    s = cv2.resize(fr, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    b = np.clip(s.max(2, keepdims=True) - .8, 0, 1) * s * 4
    glow = cv2.GaussianBlur(b, (0, 0), 16 * U) * .22
    fr = np.clip(fr + cv2.resize(glow.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC), 0, 1)
    fr = fr * .86 + (fr * fr * (3 - 2 * fr)) * .14
    grey = fr.mean(2, keepdims=True)
    return (grey + (fr - grey) * 1.1) * VIGNETTE


def title(fr, t):
    """The logo lands on the mirror ball, then the price and the platforms."""
    dt = t - B(25)
    fr = fr * (1 - .45 * ease(dt / .6) * pool(.5, .42, .42, .36))
    mark = art('logo', logo)
    k = out(dt / .22, 4)
    size = 2.4 - 1.4 * k + dt * .01
    y = .4 - .04 * ease((t - (B(25) + 2.2)) / .5)
    if dt < .2:
        for q in range(4): fr = put(fr, mark, .5, y, size * (1 + (3 - q) * .06 * (1 - k)), 0, .4)
    else: fr = put(fr, mark, .5, y, size)
    g = (dt - .7) / .9
    if 0 < g < 1:  # a glint runs over the letters
        h, w = mark.shape[:2]
        x = np.linspace(0, 1, w)[None, :] + np.linspace(0, .3, h)[:, None]
        shine = np.zeros_like(mark)
        shine[..., :3] = 1
        shine[..., 3] = np.exp(-((x - g * 1.5) / .045) ** 2) * mark[..., 3] * .7
        fr = put(fr, shine, .5, y, size)
    a = t - 82.55
    if a > 0: fr = put(fr, art('free', lambda: big('FREE FOR EVERYONE', 96, fill=BUTTER, drop=PINK_DARK)), .5, .75, 1.5 - .5 * out(a / .18, 4), -2, min(1, a / .06))
    a = t - 83.9
    if a > 0: fr = put(fr, art('where', lambda: small('Play in your browser   ·   Windows   ·   Mac   ·   Linux', 40)), .5, .845, 1, 0, ease(a / .25))
    a = t - 85.0
    if a > 0: fr = put(fr, art('url', lambda: small(URL, 34, colour=PINK, track=2)), .5, .91, 1, 0, ease(a / .3))
    return fr * (1 - ease((t - 87.9) / .5))


def tag(fr, t):
    """A small logo in the corner for the button at the end."""
    a = ease((t - 89.6) / .4) * (1 - ease((t - (END - .7)) / .5))
    return put(fr, art('logo_small', lambda: cv2.resize(logo(), None, fx=.32, fy=.32, interpolation=cv2.INTER_AREA)), .13, .14, 1, 0, a)


def frame(fr, t, start, stop, clip, o):
    dt = t - start
    kick = sum(a * math.exp(-(t - k) * 7) for k, a in KICKS if 0 <= t - k < 1)
    zoom = 1 + o.get('z', 0) * (1 - out(dt / .35)) + kick * .012
    if zoom > 1.001:
        n = lambda k: math.sin(t * 71 * (1 + k * .31) + k * 2) * kick * 9 * U
        m = np.float32([[zoom, 0, W / 2 * (1 - zoom) + n(1)], [0, zoom, H / 2 * (1 - zoom) + n(2)]])
        fr = cv2.warpAffine(fr, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if clip: fr = look(fr)
    if clip == 'Z_title': fr = title(fr, t)
    if clip == 'W_tag': fr = tag(fr, t)
    for a, b, text, size, x, y, tilt in WORDS:
        if a <= t < b:
            k = out((t - a) / .16, 4)
            scale = 1.8 - .8 * k + (t - a) * .04
            fr = put(fr, art(text, lambda: big(text, size)), x, y, scale, tilt * (.4 + .6 * k), min(1, (t - a) / .05 + .34) * min(1, (b - t) / .08))
    if 'fade' in o: fr = fr * ease(dt / o['fade'])
    flash = o.get('flash', 0) * math.exp(-dt * 8)
    if flash > .01: fr = fr + flash * np.array([1, .93, .97], np.float32)
    if clip == 'W_tag': fr = fr * (1 - ease((t - (END - .6)) / .55))
    bar = int(curve(BARS, t) * H * (1 - 16 / 9 / 2.39) / 2)
    if bar > 0: fr[:bar] = fr[H - bar:] = 0
    return np.clip(fr, 0, 1)


def part(i): return f'{T}/cut/{"d" if DRAFT else "f"}{i:02d}.mp4'


def render(i):
    start, clip, skip, o = CUTS[i]
    stop = CUTS[i + 1][0]
    if SPAN and (stop < SPAN[0] or start > SPAN[1]) and os.path.exists(part(i)): return
    cv2.setNumThreads(2)
    first, last = round(start * FPS), round(stop * FPS)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264',
                           '-preset', 'veryfast' if DRAFT else 'slow', '-crf', '22' if DRAFT else '14', '-pix_fmt', 'yuv420p', part(i)], stdin=subprocess.PIPE)
    tape = cv2.VideoCapture(f'{SRC}/{clip}.mp4') if clip else None
    for _ in range(round(skip * FPS) if tape else 0): tape.grab()
    now = np.zeros((H, W, 3), np.float32)
    for f in range(first, last):
        if tape:
            ok, im = tape.read()
            if ok:
                if im.shape[0] != H: im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA)
                now = im[..., ::-1].astype(np.float32) / 255
            elif f == last - 1: print(f'{clip} is too short for {start}')
        fr = frame(now.copy(), f / FPS, start, stop, clip, o)
        ff.stdin.write((fr[..., ::-1] * 255 + np.random.rand(H, W, 1) * .9).clip(0, 255).astype(np.uint8).tobytes())
    ff.stdin.close()
    ff.wait()


if __name__ == '__main__':
    os.makedirs(f'{T}/cut', exist_ok=True)
    with Pool(8) as p: p.map(render, range(len(CUTS) - 1), chunksize=1)
    name = f'{T}/cut/{"draft" if DRAFT else "full"}'
    open(f'{name}.txt', 'w').write(''.join(f"file '{part(i)}'\n" for i in range(len(CUTS) - 1)))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{name}.txt', '-c', 'copy', f'{name}.mp4'])
    print(f'{name}.mp4')
