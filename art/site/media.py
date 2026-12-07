# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow", "fonttools", "brotli"]
# ///
"""Makes the website's pictures, fonts and icons from the game's screenshots and font files.

  uv run art/site/media.py

Reads art/shots/*.png, game/Assets/Resources/Fonts/*.ttf and the Phosphor icon set (fetched once with `npm pack` into
build/phosphor). Writes into site/img and site/fonts. Run it again whenever the screenshots change."""
import os, re, shutil, subprocess

from fontTools import subset
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHOTS, SITE, FONTS = f'{ROOT}/art/shots', f'{ROOT}/site', f'{ROOT}/game/Assets/Resources/Fonts'
IMG = f'{SITE}/img'
os.makedirs(f'{IMG}/shots', exist_ok=True)
os.makedirs(f'{SITE}/fonts', exist_ok=True)

PLUM, PINK, PINK_DARK, CREAM = (59, 40, 88), (255, 143, 199), (217, 87, 155), (255, 247, 236)


def shot(name): return Image.open(f'{SHOTS}/{name}.png').convert('RGB')


def webp(im, path, w, q=82):
    im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(path, quality=q, method=6)


# ---------------- the gallery: a big picture for the lightbox and a small one for the grid ----------------
GALLERY = ['late_net', 'w_mb_sweep', 'late_night', 'v_bertha_side', 'mop1', 'ui/key_locker_tools', 'glitter4', 'late_bug',
           'v_hoover_side', 'ui/key_build', 'fx1', 'w_hb_sweep', 'late_garage', 'ui/key_journal_cards', 'ui/title']
for n in GALLERY:
    out = n.replace('ui/', 'ui_')
    im = shot(n)
    webp(im, f'{IMG}/shots/{out}.webp', 1600)
    webp(im, f'{IMG}/shots/{out}-sm.webp', 720, 78)

# The finale is shown blurred until someone asks to see it.
webp(shot('end_5'), f'{IMG}/shots/end_5.webp', 1600)
webp(shot('end_5').filter(ImageFilter.GaussianBlur(28)), f'{IMG}/shots/end_5-blur.webp', 640, 70)

# The hero: Pompom under glitter, with no HUD.
hero = shot('glitter4')
webp(hero, f'{IMG}/hero.webp', 1600, 80)
webp(hero, f'{IMG}/hero-sm.webp', 900, 76)


# ---------------- the wordmark, drawn the way the title screen draws it ----------------
def wordmark(size):
    """GLITTER in cream over a pink shadow, BUG in pink over a plum shadow, plum outlines, tilted 4 degrees."""
    f1 = ImageFont.truetype(f'{FONTS}/Fredoka-Bold.ttf', size)
    f2 = ImageFont.truetype(f'{FONTS}/Fredoka-Bold.ttf', int(size * 1.27))
    stroke, drop = max(2, size // 40), max(4, size // 12)
    pad = size
    layer = Image.new('RGBA', (int(size * 6.2) + pad * 2, int(size * 2.6) + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    def word(xy, text, font, fill, shadow, spacing):
        x, y = xy
        for ch in text:
            for dy, col in ((drop, shadow), (0, fill)):
                d.text((x, y + dy), ch, font=font, fill=col, stroke_width=stroke, stroke_fill=PLUM)
            x += font.getlength(ch) + spacing

    word((pad, pad), 'GLITTER', f1, CREAM, PINK_DARK, size * .03)
    word((pad + size * .93, pad + size * .78), 'BUG', f2, PINK, PLUM, size * .055)
    layer = layer.rotate(4, resample=Image.BICUBIC, expand=True)
    return layer.crop(layer.getbbox())


def soft_left(im, strength=.55):
    """Darkens the left side a little so the wordmark reads on a bright picture."""
    g = Image.linear_gradient('L').rotate(90).resize(im.size)
    shade = Image.new('RGB', im.size, (40, 22, 70))
    return Image.composite(im, shade, g.point(lambda v: int(255 - (255 - v) * strength)))


def card(src, size, mark_w, at):
    im = shot(src)
    w, h = size
    scale = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    left, top = (im.width - w) // 2, (im.height - h) // 2
    im = soft_left(im.crop((left, top, left + w, top + h)))
    mark = wordmark(160)
    mark = mark.resize((mark_w, round(mark.height * mark_w / mark.width)), Image.LANCZOS)
    im.paste(mark, at, mark)
    return im


# The picture shown when someone shares a link (1200x630), and the trailer's poster.
social = card('fx1', (1200, 630), 640, (60, 70))
d = ImageDraw.Draw(social)
tag = ImageFont.truetype(f'{FONTS}/Nunito-Black.ttf', 38)
d.text((74, 470), 'A tiny planet. A big party.', font=tag, fill=CREAM, stroke_width=3, stroke_fill=PLUM)
d.text((74, 518), 'A lot of glitter.  Free to play.', font=tag, fill=CREAM, stroke_width=3, stroke_fill=PLUM)
social.save(f'{IMG}/card.jpg', quality=86, optimize=True, progressive=True)
card('late_garage', (1600, 900), 760, (80, 90)).save(f'{IMG}/poster.jpg', quality=82, optimize=True, progressive=True)


# ---------------- app icons: a bubblegum tile with a cream sparkle ----------------
def icon(px):
    s = 4  # draw big, shrink for smooth edges
    n = px * s
    im = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = n * .24
    d.rounded_rectangle((0, 0, n - 1, n - 1), r, fill=PLUM)
    d.rounded_rectangle((n * .05, n * .05, n * .95, n * .89), r * .8, fill=PINK_DARK)
    d.rounded_rectangle((n * .05, n * .05, n * .95, n * .84), r * .8, fill=PINK)

    def star(cx, cy, R, k, col):
        pts = []
        for i in range(8):
            import math
            a = math.pi / 4 * i - math.pi / 2
            rr = R if i % 2 == 0 else R * k
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=col)
    star(n * .47, n * .47, n * .33, .3, PLUM)
    star(n * .47, n * .45, n * .29, .27, CREAM)
    star(n * .76, n * .24, n * .1, .32, (255, 216, 107))
    return im.resize((px, px), Image.LANCZOS)


icon(180).save(f'{IMG}/icon-180.png', optimize=True)
icon(512).save(f'{IMG}/icon-512.png', optimize=True)
icon(64).save(f'{IMG}/icon-64.png', optimize=True)
with open(f'{IMG}/favicon.svg', 'w') as f:
    f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<rect width="64" height="64" rx="15" fill="#3b2858"/>'
            '<rect x="3" y="3" width="58" height="54" rx="12" fill="#d9579b"/><rect x="3" y="3" width="58" height="51" rx="12" fill="#ff8fc7"/>'
            '<path d="M30 9 Q31 29 51 30 Q31 31 30 51 Q29 31 9 30 Q29 29 30 9Z" fill="#fff7ec" stroke="#3b2858" stroke-width="2.5" stroke-linejoin="round"/>'
            '<path d="M49 9 Q49.5 14.5 55 15 Q49.5 15.5 49 21 Q48.5 15.5 43 15 Q48.5 14.5 49 9Z" fill="#ffd86b"/></svg>\n')

# ---------------- fonts: Latin subsets as WOFF2 (they are OFL, which allows web use) ----------------
for name in ['Fredoka-Bold', 'Fredoka-SemiBold', 'Nunito-Bold', 'Nunito-Black']:
    opts = subset.Options()
    opts.flavor = 'woff2'
    opts.layout_features = ['*']
    font = subset.load_font(f'{FONTS}/{name}.ttf', opts)
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=list(range(0x20, 0x7f)) + list(range(0xa0, 0x180)) + [0x2013, 0x2014, 0x2018, 0x2019, 0x201c, 0x201d,
                                                                                0x2022, 0x2026, 0x2032, 0x2122, 0x2192, 0x00d7])
    sub.subset(font)
    subset.save_font(font, f'{SITE}/fonts/{name}.woff2', opts)
for lic in ['Fredoka-OFL.txt', 'Nunito-OFL.txt']:
    shutil.copy(f'{ROOT}/docs/licenses/{lic}', f'{SITE}/fonts/{lic}')

# ---------------- icons: one SVG sprite of Phosphor (MIT) fill icons ----------------
PH = f'{ROOT}/build/phosphor'
if not os.path.isdir(f'{PH}/package'):
    os.makedirs(PH, exist_ok=True)
    subprocess.run(['npm', 'pack', '@phosphor-icons/core@2.1.1', '--pack-destination', PH], check=True, cwd=PH)
    subprocess.run(['tar', 'xzf', 'phosphor-icons-core-2.1.1.tgz'], check=True, cwd=PH)
ICONS = ['play', 'apple-logo', 'windows-logo', 'linux-logo', 'download-simple', 'broom', 'package', 'rocket-launch', 'shopping-bag',
         'rabbit', 'bug', 'sun', 'funnel', 'diamond', 'truck', 'steering-wheel', 'balloon', 'cards', 'medal', 'disco-ball', 'keyboard',
         'game-controller', 'hand-tap', 'sparkle', 'star-four', 'github-logo', 'x', 'caret-left', 'caret-right', 'eye', 'moon-stars',
         'confetti', 'heart', 'plus', 'flower', 'map-trifold']
syms = []
for n in ICONS:
    svg = open(f'{PH}/package/assets/fill/{n}-fill.svg').read()
    body = re.search(r'<svg[^>]*>(.*)</svg>', svg, re.S).group(1)
    syms.append(f'<symbol id="{n}" viewBox="0 0 256 256">{body}</symbol>')
with open(f'{IMG}/icons.svg', 'w') as f:
    f.write('<svg xmlns="http://www.w3.org/2000/svg">\n<!-- Phosphor Icons, MIT licence, https://phosphoricons.com -->\n' +
            '\n'.join(syms) + '\n</svg>\n')

print('done:', len(GALLERY), 'shots,', len(ICONS), 'icons')
