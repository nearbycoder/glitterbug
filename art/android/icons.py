# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""Makes the Android launcher icons from the Mac icon's layers (macos/Glitterbug.icon): a glittery pink tile behind the
mirror ball. Android crops the adaptive icon to the phone's own shape, so the ball is kept well inside the middle two thirds.

    uv run art/android/icons.py
"""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "game/Assets/Art/Android"
S = 1024
TOP, BOTTOM = (255, 174, 217), (255, 111, 181)  # the gradient in macos/Glitterbug.icon/icon.json


def tile():
    im = Image.new("RGB", (S, S))
    px = im.load()
    for y in range(S):
        t = y / (S - 1)
        c = tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM))
        for x in range(S):
            px[x, y] = c
    glitter = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(glitter)
    rnd = random.Random(7)
    for _ in range(900):
        x, y, r = rnd.uniform(0, S), rnd.uniform(0, S), rnd.uniform(.8, 2.2)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, rnd.randint(60, 170)))
    im.paste(glitter, (0, 0), glitter)
    return im.convert("RGBA")


def ball(scale):
    b = Image.open(ROOT / "macos/Glitterbug.icon/Assets/ball.png").convert("RGBA")
    b = b.resize((round(S * scale),) * 2, Image.LANCZOS)
    layer = Image.new("RGBA", (S, S))
    o = (S - b.width) // 2
    # the soft drop shadow the Mac icon has
    sh = Image.new("RGBA", (S, S))
    sh.paste((60, 0, 60, 90), (o, o + S // 40), b.getchannel("A"))
    layer = Image.alpha_composite(layer, sh.filter(ImageFilter.GaussianBlur(S / 60)))
    layer.paste(b, (o, o), b)
    return layer


OUT.mkdir(parents=True, exist_ok=True)
tile().save(OUT / "IconBack.png")
ball(.75).save(OUT / "IconFore.png")  # about the share of the tile it has on the Mac icon
round_icon = Image.alpha_composite(tile(), ball(.95))
mask = Image.new("L", (S, S))
ImageDraw.Draw(mask).ellipse((0, 0, S - 1, S - 1), fill=255)
round_icon.putalpha(mask)
round_icon.save(OUT / "IconRound.png")
print("wrote", *sorted(p.name for p in OUT.glob("*.png")))
