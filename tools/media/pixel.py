"""Make a game's props into pixel art, to go with a character from an old console game's sprite sheet.

    python tools/media/pixel.py <game>

machines/<game>/pixel.yaml lists them. Each is one of the game's own pictures (machines/<game>/art) made
small, cut to a few colours, given the black outline those sprites have, and made big again pixel for pixel:

    px_vacuum: {from: vm_vacuum, tall: 12}        # tall: its height in the small pixels
    px_sprocket: {made: sprocket, tall: 13}       # or one this draws itself: a sprocket

They are written to machines/<game>/art/<name>.png, `times` (4) as big as their small pixels.
"""
import math
import pathlib
import sys

from PIL import Image
from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[2]
TIMES = 4
INK = (0, 0, 0, 255)


def sprocket(tall):
    """A gold sprocket: a ring with eight teeth and a hole."""
    made = Image.new("RGBA", (tall, tall), (0, 0, 0, 0))
    middle = (tall - 1) / 2.0
    for y in range(tall):
        for x in range(tall):
            far = math.hypot(x - middle, y - middle)
            tooth = math.cos(8 * math.atan2(y - middle, x - middle)) > 0.1
            if tall * 0.14 < far <= tall * (0.47 if tooth else 0.36):
                light = (x - middle) + (y - middle) < -tall * 0.2
                made.putpixel((x, y), (252, 224, 168, 255) if light else (240, 176, 48, 255))
    return made


MADE = {"sprocket": sprocket}


def outlined(small):
    """The picture on a canvas one pixel bigger all round, with black wherever it meets nothing."""
    out = Image.new("RGBA", (small.width + 2, small.height + 2), (0, 0, 0, 0))
    out.paste(small, (1, 1))
    solid = out.getchannel("A").point(lambda v: 255 if v > 127 else 0)
    edge = out.copy()
    for y in range(out.height):
        for x in range(out.width):
            if solid.getpixel((x, y)):
                continue
            near = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            if any(0 <= a < out.width and 0 <= b < out.height and solid.getpixel((a, b)) for a, b in near):
                edge.putpixel((x, y), INK)
    return edge


def pixelled(picture, tall, colours):
    picture = picture.crop(picture.getchannel("A").getbbox())
    small = picture.resize((max(1, round(picture.width * tall / picture.height)), tall), Image.LANCZOS)
    alpha = small.getchannel("A").point(lambda v: 255 if v > 127 else 0)
    flat = small.convert("RGB").quantize(colours, method=Image.MEDIANCUT).convert("RGBA")
    flat.putalpha(alpha)
    return flat


def main(argv):
    game = argv[0] if argv else "jetsons"
    art = ROOT / "machines" / game / "art"
    for name, spec in YAML(typ="safe").load((ROOT / "machines" / game / "pixel.yaml").read_text(encoding="utf-8")).items():
        tall = int(spec.get("tall", 12))
        if spec.get("made"):
            small = MADE[spec["made"]](tall)
        else:
            small = pixelled(Image.open(art / (spec["from"] + ".png")).convert("RGBA"), tall, int(spec.get("colours", 5)))
        small = outlined(small)
        small.resize((small.width * TIMES, small.height * TIMES), Image.NEAREST).save(art / (name + ".png"))
        print(name, small.size)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
