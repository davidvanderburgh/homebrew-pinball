"""Second round of BaD Pinball logos: the crest and the streak, playing on the name.

    python tools/media/scratch/make_logos2.py <folder of emblem art> <out folder>

Builds on make_logos.py (same emblems, same type). Each one carries a line that owns up to being bad.
"""
import sys
from PIL import Image, ImageDraw, ImageFont

sys.argv = sys.argv[:3]
import make_logos as base
from make_logos import words, fit, emblem, ball, HEAVY_IT, DIN, INK, WHITE, RED, GOLD, STEEL

OUT = sys.argv[2].rstrip("/\\") + "/"
NAVY = (8, 20, 62)


def ribbon(canvas, text, at, wide, tall=76, fill=GOLD, ink=NAVY, size=44, gap=5):
    """A banner with notched ends and a line of type on it, centred at `at`."""
    x, y = at
    draw = ImageDraw.Draw(canvas)
    half, h, tail = wide // 2, tall // 2, 34
    for side in (-1, 1):                                    # the folded tails behind, a shade darker
        edge = x + side * half
        draw.polygon([(edge - side * 10, y - h + 14), (edge + side * tail, y - h + 14), (edge + side * (tail - 16), y + 14),
                      (edge + side * tail, y + h + 14), (edge - side * 10, y + h + 14)], fill=tuple(int(c * 0.62) for c in fill))
    draw.rectangle((x - half, y - h, x + half, y + h), fill=fill)
    words(canvas, text, DIN, size, (x, y + 1), ink, gap=gap)


def crest(shield, line, tilt=0.0, small=""):
    art = fit(emblem(shield), 620)
    canvas = Image.new("RGBA", (900, art.height + 150), (0, 0, 0, 0))
    canvas.alpha_composite(art, (140, 0))
    cx = 450
    mid = 0.47 if shield == "shield_3" else 0.50
    words(canvas, "BaD", HEAVY_IT, 190, (cx - 6, int(art.height * mid)), WHITE)
    ImageDraw.Draw(canvas).rectangle((cx - 150, int(art.height * (mid + 0.115)), cx + 150, int(art.height * (mid + 0.115)) + 6), fill=GOLD)
    words(canvas, "PINBALL", DIN, 62, (cx, int(art.height * (mid + 0.20))), GOLD, gap=10)
    if small:
        words(canvas, small, DIN, 24, (cx, int(art.height * (mid + 0.29))), WHITE, gap=2)
    ribbon(canvas, line, (cx, art.height + 40), 640)
    return canvas.rotate(tilt, resample=Image.BICUBIC, expand=True) if tilt else canvas


def crest_good():
    return crest("shield_3", "SO BaD IT'S GOOD")


def crest_tilt():
    """The whole crest hangs crooked."""
    return crest("shield_3", "TILT HAPPENS", tilt=-9.0)


def crest_ish():
    return crest("shield_2", "BaD IDEAS, WELL BUILT", small="QUALITY-ISH")


def streak(line, wrong_way=False, drain=False):
    canvas = Image.new("RGBA", (1400, 560), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    if drain:                                               # the ball has gone down the middle, under the line
        words(canvas, "BaD", HEAVY_IT, 300, (60, 170), WHITE, anchor="lm")
        draw.rectangle((40, 300, 700, 312), fill=RED)       # the line has a gap where the ball went through
        draw.rectangle((900, 300, 1340, 312), fill=RED)
        for dx, long, color in ((-44, 250, RED), (0, 330, GOLD), (44, 220, RED)):
            draw.polygon([(800 + dx - 8, 400), (800 + dx, 400 - long), (800 + dx + 8, 400)], fill=color)
        canvas.alpha_composite(ball(170), (715, 350))
        words(canvas, "PINBALL", DIN, 84, (370, 372), STEEL, gap=40)
        words(canvas, line, DIN, 44, (1120, 372), GOLD, gap=6)
        return canvas
    side = -1 if wrong_way else 1
    bx = 1060 if wrong_way else 300                         # where the ball is
    for y, long, color in ((120, 330, RED), (175, 420, GOLD), (230, 300, RED)):
        tip = bx + 115 - side * 55
        draw.polygon([(tip - side * long, y + 9), (tip, y), (tip, y + 18)], fill=color)
    canvas.alpha_composite(ball(230), (bx, 60))
    words(canvas, "BaD", HEAVY_IT, 300, (300 if wrong_way else 560, 170), WHITE, anchor="lm")
    draw.rectangle((40, 300, 1320, 312), fill=RED)
    words(canvas, "PINBALL", DIN, 84, (680, 372), STEEL, gap=58)
    words(canvas, line, DIN, 40, (680, 470), GOLD, gap=6)
    return canvas


def streak_good():
    return streak("SO BaD IT'S GOOD")


def streak_wrong():
    """The ball is leaving the way it should not."""
    return streak("WE MEANT TO DO THAT", wrong_way=True)


def streak_drain():
    return streak("NO REFUNDS", drain=True)


if __name__ == "__main__":
    made = []
    for n, build in enumerate((crest_good, crest_tilt, crest_ish, streak_good, streak_wrong, streak_drain), 1):
        logo = build()
        logo = logo.crop(logo.getbbox())
        logo.save(OUT + "bad2_%d.png" % n)
        made.append(logo)
        print(n, build.__name__, logo.size)
    cell = (1240, 760)
    sheet = Image.new("RGB", (cell[0] * 3, cell[1] * 2), (16, 17, 24))
    number = ImageFont.truetype(DIN, 70)
    for n, logo in enumerate(made):
        box = (n % 3 * cell[0], n // 3 * cell[1])
        small = logo.copy()
        small.thumbnail((cell[0] - 160, cell[1] - 120))
        sheet.paste(small, (box[0] + (cell[0] - small.width) // 2, box[1] + (cell[1] - small.height) // 2 + 20), small)
        ImageDraw.Draw(sheet).text((box[0] + 36, box[1] + 26), "ABCDEF"[n], font=number, fill=(120, 128, 140))
    sheet.thumbnail((2000, 1300))
    sheet.save(OUT + "bad_logos2.jpg", quality=88)
