"""Third round of BaD Pinball logos: more takes on the crest and the streak, and other directions to compare.

    python tools/media/scratch/make_logos3.py <emblems round 2> <emblems round 3> <out folder>

Emblems are generated art with no lettering; everything written is set here in real type.
"""
import math
import random
import sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

E3, OUT = sys.argv[2].rstrip("/\\") + "/", sys.argv[3].rstrip("/\\") + "/"
sys.argv = [sys.argv[0], sys.argv[1], sys.argv[3]]
from make_logos import words, fit, ball, HEAVY, HEAVY_IT, BLACK, BLACK_IT, DIN, CONDENSED, ULTRA, INK, WHITE, RED, GOLD, BLUE, STEEL, WIN
import make_logos
from make_logos2 import ribbon, crest, streak, NAVY

HAND, ROUND = WIN + "Inkfree.ttf", WIN + "BRLNSDB.TTF"
YELLOW, PINK, CYAN = (255, 208, 40), (255, 62, 130), (60, 230, 255)


def green(name):
    """A round-3 emblem cut out of its green background: only green joined to the picture's edge goes."""
    rgb = Image.open(E3 + name + ".png").convert("RGB")
    r, g, b = rgb.split()
    keyed = ImageChops.subtract(g, ImageChops.lighter(r, b)).point(lambda v: 255 if v > 45 else 0)
    w, h = keyed.size
    for x in range(0, w, 8):
        for y in (0, h - 1):
            if keyed.getpixel((x, y)) == 255:
                ImageDraw.floodfill(keyed, (x, y), 128)
    for y in range(0, h, 8):
        for x in (0, w - 1):
            if keyed.getpixel((x, y)) == 255:
                ImageDraw.floodfill(keyed, (x, y), 128)
    shown = keyed.point(lambda v: 0 if v == 128 else 255)
    out = rgb.convert("RGBA")
    out.putalpha(shown.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.0)))
    return out.crop(shown.getbbox())


def star(draw, at, r, fill=None, outline=None, width=0):
    pts = []
    for n in range(10):
        a = -math.pi / 2 + n * math.pi / 5
        k = r if n % 2 == 0 else r * 0.42
        pts.append((at[0] + k * math.cos(a), at[1] + k * math.sin(a)))
    draw.polygon(pts, fill=fill, outline=outline, width=width)


def round_text(canvas, text, font, size, centre, radius, fill, spread, under=False):
    """Set text round a circle, centred on the top of it, or along the bottom (`under`), `spread` degrees a letter."""
    face = ImageFont.truetype(font, size)
    for n, c in enumerate(text):
        off = spread * (n - (len(text) - 1) / 2.0)
        angle = 180.0 - off if under else off                 # where the letter sits, clockwise from the top
        turn = angle - 180.0 if under else angle              # and how it is turned, so it stays upright to the reader
        glyph = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
        ImageDraw.Draw(glyph).text((size, size), c, font=face, fill=fill, anchor="mm")
        glyph = glyph.rotate(-turn, resample=Image.BICUBIC)
        rad = math.radians(angle)
        x, y = centre[0] + radius * math.sin(rad), centre[1] - radius * math.cos(rad)
        canvas.alpha_composite(glyph, (int(x - size), int(y - size)))


# ---- other directions, type only ------------------------------------------------------------------------
def hazard():
    """A warning plate."""
    canvas = Image.new("RGBA", (1000, 600), (0, 0, 0, 0))
    plate = Image.new("RGBA", (1000, 600), (0, 0, 0, 0))
    draw = ImageDraw.Draw(plate)
    draw.rounded_rectangle((0, 0, 999, 599), 40, fill=YELLOW)
    stripes = Image.new("RGBA", (1000, 600), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stripes)
    for x in range(-200, 1200, 90):
        sd.polygon([(x, 0), (x + 45, 0), (x - 15, 84), (x - 60, 84)], fill=INK)
        sd.polygon([(x, 516), (x + 45, 516), (x - 15, 600), (x - 60, 600)], fill=INK)
    mask = Image.new("L", (1000, 600), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 999, 599), 40, fill=255)
    plate.paste(stripes, (0, 0), ImageChops.multiply(mask, stripes.getchannel("A")))
    canvas.alpha_composite(plate)
    words(canvas, "BaD", BLACK, 250, (500, 235), INK)
    words(canvas, "PINBALL", DIN, 96, (500, 400), INK, gap=34)
    words(canvas, "CAUTION: MAY CAUSE TILTING", DIN, 36, (500, 476), INK, gap=4)
    return canvas


def stamp():
    """An inspector's rubber stamp, not quite straight and not quite inked."""
    size = 760
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    c = size // 2
    draw.ellipse((20, 20, size - 20, size - 20), outline=RED, width=16)
    draw.ellipse((120, 120, size - 120, size - 120), outline=RED, width=8)
    round_text(canvas, "BaD PINBALL", DIN, 74, (c, c), 304, RED, 11.5)
    round_text(canvas, "QUALITY CONTROL", DIN, 56, (c, c), 306, RED, 9.0, under=True)
    for side in (-1, 1):
        star(draw, (c + side * 300, c), 26, fill=RED)
    draw.rounded_rectangle((60, c - 92, size - 60, c + 92), 18, fill=(0, 0, 0, 0), outline=RED, width=12)
    box = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(box).rounded_rectangle((66, c - 86, size - 66, c + 86), 14, fill=(16, 17, 24, 255))
    canvas.alpha_composite(box)
    ImageDraw.Draw(canvas).rounded_rectangle((60, c - 92, size - 60, c + 92), 18, outline=RED, width=12)
    words(canvas, "GOOD ENOUGH", BLACK, 86, (c, c - 4), RED)
    rng = random.Random(4)                                  # ink that did not take everywhere
    worn = Image.new("L", (size, size), 255)
    wd = ImageDraw.Draw(worn)
    for _ in range(2600):
        x, y, r = rng.randrange(size), rng.randrange(size), rng.choice((1, 1, 2, 2, 3, 5))
        wd.ellipse((x - r, y - r, x + r, y + r), fill=0)
    canvas.putalpha(ImageChops.multiply(canvas.getchannel("A"), worn.filter(ImageFilter.GaussianBlur(0.7))))
    return canvas.rotate(11, resample=Image.BICUBIC, expand=True)


def neon():
    """A neon sign with one letter out and hanging off its fixing."""
    canvas = Image.new("RGBA", (1100, 640), (0, 0, 0, 0))

    def tube(text, font, size, at, color, lit=True, turn=0.0, gap=0):
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        edge = color if lit else (70, 40, 55)
        words(layer, text, font, size, at, (0, 0, 0, 0), edge, 7, gap=gap)
        if turn:
            layer = layer.rotate(turn, resample=Image.BICUBIC, center=at)
        if lit:
            for blur, strength in ((26, 0.9), (10, 0.9)):
                glow = layer.filter(ImageFilter.GaussianBlur(blur))
                glow.putalpha(glow.getchannel("A").point(lambda v: int(min(255, v * 2.2 * strength))))
                canvas.alpha_composite(glow)
            core = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            words(core, text, font, size, at, (0, 0, 0, 0), (255, 240, 245), 2, gap=gap)
            canvas.alpha_composite(layer)
            canvas.alpha_composite(core.rotate(turn, resample=Image.BICUBIC, center=at) if turn else core)
        else:
            canvas.alpha_composite(layer)
    tube("B", ROUND, 330, (300, 230), PINK)
    tube("a", ROUND, 330, (535, 262), PINK, lit=False, turn=-14.0)
    tube("D", ROUND, 330, (780, 230), PINK)
    tube("PINBALL", DIN, 118, (550, 500), CYAN, gap=36)
    return canvas


def one_star():
    """A review."""
    canvas = Image.new("RGBA", (1200, 520), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    words(canvas, "BaD", HEAVY_IT, 290, (40, 150), WHITE, anchor="lm")
    words(canvas, "PINBALL", DIN, 118, (640, 196), RED, anchor="lm", gap=0)
    for n in range(5):
        star(draw, (696 + n * 104, 78), 46, fill=GOLD if n == 0 else None, outline=GOLD if n == 0 else STEEL, width=5)
    draw.rectangle((40, 300, 1160, 310), fill=STEEL)
    words(canvas, "ONE STAR.  WOULD PLAY AGAIN.", DIN, 60, (600, 380), WHITE, gap=6)
    return canvas


def note():
    """The clean wordmark, marked by a teacher."""
    canvas = Image.new("RGBA", (1200, 560), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    words(canvas, "BaD", HEAVY, 300, (60, 170), WHITE, anchor="lm")
    words(canvas, "PINBALL", DIN, 110, (66, 380), STEEL, anchor="lm", gap=0)
    pen = (255, 70, 70)
    draw.arc((30, 20, 700, 330), 8, 352, fill=pen, width=9)          # ringed in red pen, not quite closed
    draw.line([(700, 190), (800, 150)], fill=pen, width=8)
    note = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    words(note, "see me", HAND, 110, (980, 130), pen)
    words(note, "(it's actually", HAND, 62, (960, 300), pen)
    words(note, "pretty good)", HAND, 62, (960, 372), pen)
    canvas.alpha_composite(note.rotate(6, resample=Image.BICUBIC, center=(960, 250)))
    return canvas


# ---- with the new emblems ---------------------------------------------------------------------------------
def jolly():
    """A ball and crossed bones."""
    art = fit(green("jolly_2"), 420)
    canvas = Image.new("RGBA", (1000, art.height + 420), (0, 0, 0, 0))
    canvas.alpha_composite(art, (290, 0))
    words(canvas, "BaD", BLACK_IT, 200, (500, art.height + 110), WHITE)
    words(canvas, "PINBALL", DIN, 90, (500, art.height + 270), RED, gap=30)
    words(canvas, "NO BALL SAVED", DIN, 40, (500, art.height + 360), STEEL, gap=10)
    return canvas


def rosette():
    """A prize for turning up."""
    art = fit(green("rosette_2"), 560)
    canvas = Image.new("RGBA", (1000, art.height + 150), (0, 0, 0, 0))
    canvas.alpha_composite(art, (220, 0))
    cx, cy = 500, int(art.height * 0.385)
    words(canvas, "BaD", HEAVY_IT, 150, (cx - 4, cy - 26), WHITE)
    words(canvas, "PINBALL", DIN, 44, (cx, cy + 66), GOLD, gap=8)
    words(canvas, "PARTICIPATION AWARD", DIN, 54, (500, art.height + 80), WHITE, gap=8)
    return canvas


def patched():
    """The crest, cracked and mended."""
    art = fit(green("cracked_3"), 620)
    canvas = Image.new("RGBA", (900, art.height + 150), (0, 0, 0, 0))
    canvas.alpha_composite(art, (140, 0))
    words(canvas, "BaD", HEAVY_IT, 150, (450, int(art.height * 0.27)), WHITE, NAVY, 8)
    words(canvas, "PINBALL", DIN, 46, (450, int(art.height * 0.72)), GOLD, NAVY, 6, gap=6)
    ribbon(canvas, "IT'LL HOLD", (450, art.height + 40), 520)
    return canvas


def crest_ball():
    """The crest with a ball where its star was."""
    canvas = crest("shield_3", "WE LOST THE BALL")
    canvas.alpha_composite(ball(150), (450 - 75, 0))
    return canvas


def crest_red():
    """The crest in black and red."""
    canvas = crest("shield_3", "PROUDLY BaD")
    h, s, v = canvas.convert("RGB").convert("HSV").split()
    blue = ImageChops.multiply(h.point(lambda x: 255 if 140 <= x <= 185 else 0), s.point(lambda x: 255 if x > 90 else 0))
    h = Image.composite(Image.new("L", h.size, 252), h, blue)                 # the navy field goes to a deep red
    v = Image.composite(v.point(lambda x: min(255, int(x * 1.9))), v, blue)
    red = Image.merge("HSV", (h, s, v)).convert("RGB").convert("RGBA")
    red.putalpha(canvas.getchannel("A"))
    return red


def streak_red():
    """The streak with the name in red."""
    canvas = Image.new("RGBA", (1400, 560), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    for y, long, color in ((120, 330, WHITE), (175, 420, GOLD), (230, 300, WHITE)):
        draw.polygon([(360 - long, y + 9), (360, y), (360, y + 18)], fill=color)
    canvas.alpha_composite(ball(230), (300, 60))
    words(canvas, "BaD", HEAVY_IT, 300, (560, 170), RED, WHITE, 7, anchor="lm")
    draw.rectangle((40, 300, 1320, 312), fill=WHITE)
    words(canvas, "PINBALL", DIN, 84, (680, 372), WHITE, gap=58)
    words(canvas, "PROUDLY BaD SINCE LAST TUESDAY", DIN, 40, (680, 470), GOLD, gap=6)
    return canvas


def streak_bounce():
    """The ball comes in, hits the name and goes somewhere it was not meant to."""
    canvas = Image.new("RGBA", (1400, 600), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    words(canvas, "BaD", HEAVY_IT, 300, (300, 200), WHITE, anchor="lm")
    path = [(40, 60), (300, 190), (180, 400), (640, 470), (1010, 410), (1200, 500)]          # in from the left, off the B, away
    for n in range(len(path) - 1):
        (x0, y0), (x1, y1) = path[n], path[n + 1]
        for k in range(0, 100, 9):                                                       # a dotted trail, growing toward the ball
            t0 = k / 100.0
            r = 4 + 7 * (n + t0) / (len(path) - 1)
            x, y = x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0
            draw.ellipse((x - r, y - r, x + r, y + r), fill=RED if (n + k // 9) % 2 else GOLD)
    canvas.alpha_composite(ball(150), (1200 - 60, 500 - 75))
    words(canvas, "PINBALL", DIN, 84, (800, 330), STEEL, anchor="lm", gap=0)
    words(canvas, "WHAT COULD GO WRONG", DIN, 44, (620, 560), GOLD, gap=8)
    return canvas


ALL = (crest_ball, crest_red, patched, streak_red, streak_bounce, jolly, rosette, hazard, stamp, neon, one_star, note)

if __name__ == "__main__":
    which = ALL
    made = []
    for n, build in enumerate(which, 1):
        logo = build()
        logo = logo.crop(logo.getbbox())
        logo.save(OUT + "bad3_%d.png" % n)
        made.append(logo)
        print(n, build.__name__, logo.size)
    cols = 4
    cell = (1240, 760)
    rows = -(-len(made) // cols)
    sheet = Image.new("RGB", (cell[0] * cols, cell[1] * rows), (16, 17, 24))
    number = ImageFont.truetype(DIN, 70)
    for n, logo in enumerate(made):
        box = (n % cols * cell[0], n // cols * cell[1])
        small = logo.copy()
        small.thumbnail((cell[0] - 200, cell[1] - 150))
        sheet.paste(small, (box[0] + (cell[0] - small.width) // 2, box[1] + (cell[1] - small.height) // 2 + 24), small)
        ImageDraw.Draw(sheet).text((box[0] + 36, box[1] + 26), str(n + 1), font=number, fill=(120, 128, 140))
    sheet.thumbnail((2400, 2400))
    sheet.thumbnail((2000, 2400))
    sheet.save(OUT + "bad_logos3.jpg", quality=88)
