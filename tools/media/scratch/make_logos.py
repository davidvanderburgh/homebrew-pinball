"""Five BaD Pinball logo candidates: modern and not tied to any one game.

    python tools/media/scratch/make_logos.py <folder of emblem art> <out folder>

The emblems (a crest, a star roundel, a ring, a steel ball) came from the local image generator with no
lettering in them: it cannot letter. The name is typeset here, in display faces on this PC.
"""
import sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

SRC, OUT = sys.argv[1].rstrip("/\\") + "/", sys.argv[2].rstrip("/\\") + "/"
WIN = "C:/Windows/Fonts/"
HEAVY, HEAVY_IT, BLACK, BLACK_IT = WIN + "FRAHV.TTF", WIN + "FRAHVIT.TTF", WIN + "seguibl.ttf", WIN + "seguibli.ttf"
DIN, CONDENSED, ULTRA = WIN + "bahnschrift.ttf", WIN + "AGENCYB.TTF", WIN + "GILSANUB.TTF"
INK, WHITE, RED, GOLD, BLUE, STEEL = (12, 13, 18), (250, 250, 250), (226, 32, 48), (240, 192, 74), (38, 146, 255), (150, 158, 170)


def emblem(name):
    """The emblem cut out of its magenta background: only magenta joined to the picture's edge goes."""
    rgb = Image.open(SRC + name + ".png").convert("RGB")
    h, s, v = rgb.convert("HSV").split()
    keyed = ImageChops.multiply(h.point(lambda x: 255 if 205 <= x <= 242 else 0), s.point(lambda x: 255 if x > 140 else 0))
    w, hh = keyed.size
    for x in range(0, w, 8):
        for y in (0, hh - 1):
            if keyed.getpixel((x, y)) == 255:
                ImageDraw.floodfill(keyed, (x, y), 128)
    for y in range(0, hh, 8):
        for x in (0, w - 1):
            if keyed.getpixel((x, y)) == 255:
                ImageDraw.floodfill(keyed, (x, y), 128)
    shown = keyed.point(lambda x: 0 if x == 128 else 255)
    out = rgb.convert("RGBA")
    out.putalpha(shown.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.0)))
    return out.crop(shown.getbbox())


def ball(size):
    """The steel ball, round, with the studio's green taken out of its reflections."""
    src = Image.open(SRC + "steel_1.png").convert("RGB")
    cx, cy, r = 315, 322, 137
    cut = ImageOps.autocontrast(ImageOps.grayscale(src.crop((cx - r, cy - r, cx + r, cy + r))), cutoff=1)
    cut = ImageOps.colorize(cut, (8, 10, 16), (255, 255, 255), mid=(132, 142, 158)).convert("RGBA")
    mask = Image.new("L", cut.size, 0)
    ImageDraw.Draw(mask).ellipse((2, 2, cut.width - 3, cut.height - 3), fill=255)
    cut.putalpha(mask.filter(ImageFilter.GaussianBlur(1.2)))
    return cut.resize((size, size), Image.LANCZOS)


def words(canvas, text, font, size, at, fill, edge=None, wide=0, anchor="mm", gap=0):
    draw = ImageDraw.Draw(canvas)
    face = ImageFont.truetype(font, size)
    if not gap:
        draw.text(at, text, font=face, fill=fill, anchor=anchor, stroke_width=wide, stroke_fill=edge)
        return draw.textlength(text, font=face)
    total = sum(draw.textlength(c, font=face) for c in text) + gap * (len(text) - 1)
    x = at[0] - total / 2
    for c in text:
        draw.text((x, at[1]), c, font=face, fill=fill, anchor="lm", stroke_width=wide, stroke_fill=edge)
        x += draw.textlength(c, font=face) + gap
    return total


def fit(art, wide):
    return art.resize((wide, int(art.height * wide / art.width)), Image.LANCZOS)


def crest():
    """A crest: the name inside a gold-rimmed shield under a star."""
    art = fit(emblem("shield_3"), 620)
    canvas = Image.new("RGBA", (620, art.height), (0, 0, 0, 0))
    canvas.alpha_composite(art)
    cx = 310
    words(canvas, "BaD", HEAVY_IT, 190, (cx - 6, int(art.height * 0.47)), WHITE)
    ImageDraw.Draw(canvas).rectangle((cx - 150, int(art.height * 0.585), cx + 150, int(art.height * 0.585) + 6), fill=GOLD)
    words(canvas, "PINBALL", DIN, 62, (cx, int(art.height * 0.67)), GOLD, gap=10)
    return canvas


def roundel():
    """A star roundel beside a bold slanted wordmark."""
    art = fit(emblem("bumper_1"), 400)
    canvas = Image.new("RGBA", (1280, 420), (0, 0, 0, 0))
    canvas.alpha_composite(art, (0, 10))
    words(canvas, "BaD", BLACK_IT, 250, (440, 150), RED, WHITE, 6, anchor="lm")
    words(canvas, "PINBALL", DIN, 96, (452 + 388, 340), WHITE, gap=26)
    return canvas


def orbit():
    """The name in a ring, a ball riding the ring."""
    art = fit(emblem("ring_2"), 640)
    canvas = Image.new("RGBA", (640, art.height + 150), (0, 0, 0, 0))
    canvas.alpha_composite(art)
    cx, cy = int(art.width * 0.47), int(art.height * 0.53)
    words(canvas, "BaD", CONDENSED, 250, (cx, cy - 8), WHITE)
    words(canvas, "PINBALL", DIN, 96, (320, art.height + 76), BLUE, gap=24)
    return canvas


def streak():
    """A wordmark at speed: the ball with its streaks, the name slanted after it."""
    canvas = Image.new("RGBA", (1320, 430), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    for n, (y, long, color) in enumerate(((120, 330, RED), (175, 420, GOLD), (230, 300, RED))):      # three tapering streaks
        draw.polygon([(360 - long, y + 9), (360, y), (360, y + 18)], fill=color)
    canvas.alpha_composite(ball(230), (300, 60))
    words(canvas, "BaD", HEAVY_IT, 300, (560, 170), WHITE, anchor="lm")
    draw.rectangle((40, 300, 1280, 312), fill=RED)
    words(canvas, "PINBALL", DIN, 84, (660, 372), STEEL, gap=58)
    return canvas


def letter():
    """The ball is the middle letter: B, a ball with the a on it, D."""
    canvas = Image.new("RGBA", (1100, 560), (0, 0, 0, 0))
    face = ImageFont.truetype(ULTRA, 330)
    draw = ImageDraw.Draw(canvas)
    wb = draw.textlength("B", font=face)
    words(canvas, "B", ULTRA, 330, (40, 200), WHITE, anchor="lm")
    size = 250
    canvas.alpha_composite(ball(size), (int(40 + wb + 14), 200 - size // 2 + 22))
    words(canvas, "a", ULTRA, 170, (int(40 + wb + 14 + size / 2), 200 + 14), INK)
    words(canvas, "D", ULTRA, 330, (int(40 + wb + 14 + size + 14), 200), WHITE, anchor="lm")
    wide = int(40 + wb + 28 + size + draw.textlength("D", font=face))
    draw.rectangle((40, 400, wide, 412), fill=RED)
    words(canvas, "PINBALL", DIN, 96, ((40 + wide) // 2, 480), RED, gap=(wide - 40 - 480) // 6)
    return canvas


if __name__ == "__main__":
    made = []
    for n, build in enumerate((crest, roundel, orbit, streak, letter), 1):
        logo = build()
        logo = logo.crop(logo.getbbox())
        logo.save(OUT + "bad_%d.png" % n)
        made.append(logo)
        print(n, build.__name__, logo.size)
    cell = (1240, 700)                                 # a sheet of all five on near-black, numbered
    sheet = Image.new("RGB", (cell[0] * 2, cell[1] * 3), (16, 17, 24))
    number = ImageFont.truetype(DIN, 70)
    for n, logo in enumerate(made):
        box = (n % 2 * cell[0], n // 2 * cell[1])
        small = logo.copy()
        small.thumbnail((cell[0] - 220, cell[1] - 140))
        sheet.paste(small, (box[0] + (cell[0] - small.width) // 2 + 30, box[1] + (cell[1] - small.height) // 2), small)
        ImageDraw.Draw(sheet).text((box[0] + 36, box[1] + 26), str(n + 1), font=number, fill=(120, 128, 140))
    sheet.thumbnail((1600, 1400))
    sheet.save(OUT + "bad_logos.jpg", quality=88)
