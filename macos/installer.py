# /// script
# requires-python = ">=3.10"
# dependencies = ["dmgbuild==1.6.7", "Pillow>=11,<13"]
# ///
"""Builds the Mac installer window: Pompom as a mirror ball at night, and a neon sign saying where to sweep the game.

  uv run macos/installer.py "Builds/Glitterbug.app" Glitterbug-Mac.dmg      or a .png, to see only the picture"""
import argparse, plistlib, tempfile
from pathlib import Path

import dmgbuild
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / 'game/Assets/Resources/Fonts'
WINDOW = (820, 520)
GAME, FOLDER = (170, 300), (650, 300)
CREAM = (255, 247, 236)


def font(name, size): return ImageFont.truetype(str(FONTS / name), size)


def plate(d, x, y, w, h=30):
    """A label holder, so the names under the icons read in light and dark mode."""
    d.rounded_rectangle([2 * (x - w / 2) - 5, 2 * (y - h / 2) - 5, 2 * (x + w / 2) + 5, 2 * (y + h / 2) + 5], 34, fill=(255, 120, 196))
    d.rounded_rectangle([2 * (x - w / 2), 2 * (y - h / 2), 2 * (x + w / 2), 2 * (y + h / 2)], 30, fill=CREAM)


def neon(size, draw, colour, core=(255, 246, 252), width=1.0):
    """Draws a neon tube: a wide coloured glow, the coloured tube, and a pale hot core. draw(d, fill, w) paints the shape."""
    W, H = size
    tube = Image.new('RGBA', size); draw(ImageDraw.Draw(tube), (*colour, 255), int(9 * width))
    out = Image.new('RGBA', size)
    glow = tube.filter(ImageFilter.GaussianBlur(22)); out.alpha_composite(glow); out.alpha_composite(glow)
    out.alpha_composite(tube.filter(ImageFilter.GaussianBlur(5)))
    out.alpha_composite(tube)
    hot = Image.new('RGBA', size); draw(ImageDraw.Draw(hot), (*core, 255), max(2, int(3.5 * width)))
    out.alpha_composite(hot.filter(ImageFilter.GaussianBlur(.8)))
    return out


def bloom(im, threshold=246, radius=18, amount=.3):
    """Lets the brightest bits (stars, neon, mirror glints) bleed light, as a camera would."""
    lum = im.convert('L').point(lambda v: 255 if v > threshold else 0)
    bright = Image.composite(im, Image.new('RGBA', im.size, (0, 0, 0, 255)), lum)
    halo = bright.filter(ImageFilter.GaussianBlur(radius))
    return ImageChops.add(im.convert('RGB'), ImageEnhance.Brightness(halo.convert('RGB')).enhance(amount)).convert('RGBA')


def picture():
    W, H = WINDOW[0] * 2, WINDOW[1] * 2
    im = Image.open(Path(__file__).with_name('art') / 'backdrop.png').convert('RGBA').resize((W, H), Image.LANCZOS)
    im = bloom(im)

    # the neon sign between the two icons: SWEEP IT IN, and an arrow from the game into the folder
    f = font('Fredoka-SemiBold.ttf', 76)
    def words(d, fill, w):
        d.text((W / 2, 2 * GAME[1] - 70), 'sweep it in', font=f, anchor='mm', fill=(0, 0, 0, 0), stroke_width=w // 3, stroke_fill=fill)
    im.alpha_composite(neon((W, H), words, (255, 92, 184)))
    x0, x1, y = 2 * GAME[0] + 140, 2 * FOLDER[0] - 140, 2 * GAME[1] + 26
    def arrow(d, fill, w):
        n = 9
        for i in range(n):
            a, b = x0 + (x1 - x0 - 40) * i / n, x0 + (x1 - x0 - 40) * (i + .55) / n
            d.line([(a, y), (b, y)], fill=fill, width=w)
        d.line([(x1 - 46, y - 30), (x1, y), (x1 - 46, y + 30)], fill=fill, width=w, joint='curve')
    im.alpha_composite(neon((W, H), arrow, (110, 236, 255), width=.9))

    d = ImageDraw.Draw(im)
    plate(d, GAME[0], GAME[1] + 75, 128, 26)
    plate(d, FOLDER[0], FOLDER[1] + 75, 128, 26)
    return im.convert('RGB')


def build(app, output):
    with (app / 'Contents/Info.plist').open('rb') as file: icon = plistlib.load(file)['CFBundleIconFile']
    if not icon.endswith('.icns'): icon += '.icns'
    with tempfile.TemporaryDirectory() as tmp:
        im = picture()
        im.resize(WINDOW, Image.LANCZOS).save(f'{tmp}/bg.png', dpi=(72, 72))
        im.save(f'{tmp}/bg@2x.png', dpi=(144, 144))
        dmgbuild.build_dmg(str(output), 'Glitterbug', settings={
            'format': 'UDZO', 'filesystem': 'HFS+', 'files': [str(app)], 'symlinks': {'Applications': '/Applications'},
            'icon': str(app / 'Contents/Resources' / icon), 'icon_locations': {app.name: GAME, 'Applications': FOLDER},
            'window_rect': ((180, 120), WINDOW), 'background': f'{tmp}/bg.png', 'default_view': 'icon-view', 'icon_size': 112,
            'text_size': 14, 'show_toolbar': False, 'show_sidebar': False, 'show_status_bar': False, 'show_pathbar': False})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.suffix == '.png': picture().save(args.output)
    else: build(args.app.resolve(), args.output.resolve())
