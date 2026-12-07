# Rasterises the Phosphor icons (MIT) the game uses into white PNGs. Run: uv run --with resvg-py --with pillow art/ui/icons.py <phosphor assets/fill dir> <names.txt>
import sys, os, io, resvg_py
from PIL import Image
src, names = sys.argv[1], open(sys.argv[2]).read().split(); out = os.path.join(os.path.dirname(__file__), '../../game/Assets/Resources/Icons'); os.makedirs(out, exist_ok=True)
def render(svg, name):
    svg = svg.replace('currentColor', '#ffffff') if 'currentColor' in svg else svg.replace('<svg ', '<svg fill="#ffffff" ')
    b = resvg_py.svg_to_bytes(svg_string=svg, width=128, height=128); im = Image.open(io.BytesIO(bytes(b))).convert('RGBA'); a = im.getchannel('A'); Image.merge('RGBA', (Image.new('L', a.size, 255),) * 3 + (a,)).save(f'{out}/{name}.png')
BOLD = {'plus', 'minus', 'x', 'arrows-out-line-horizontal', 'arrows-vertical'}  # these are boxes in the filled style
for n in names:
    k = 'bold' if n in BOLD else 'fill'
    render(open(f'{src}/../{k}/{n}-{k}.svg').read(), n)
for n in ('vacuum', 'pail'): render(open(os.path.join(os.path.dirname(__file__), n + '.svg')).read(), n)
