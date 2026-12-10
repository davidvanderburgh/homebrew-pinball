"""The BaD Pinball logo: a neon sign whose "a" has worked loose and flickers.

    python tools/media/scratch/make_logo_neon.py <game's art folder> <folder for the preview>

Writes two pictures of the same size, to be laid one on the other:
    bad_logo.png     the sign with the "a" dark
    bad_logo_a.png   the "a" alight, and nothing else
The display fades the second in and out (machines/<game>/slides/boards.gd). Also a preview, bad_logo.gif.
All of it is type: Berlin Sans FB Demi for the name and Bahnschrift for the rest, from this PC.
"""
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ART, OUT = sys.argv[1].rstrip("/\\") + "/", sys.argv[2].rstrip("/\\") + "/"
WIN = "C:/Windows/Fonts/"
ROUND, DIN = WIN + "BRLNSDB.TTF", WIN + "bahnschrift.ttf"
PINK, CYAN, GOLD, DEAD = (255, 62, 130), (60, 230, 255), (255, 200, 70), (70, 40, 55)
SIZE = (1100, 760)


def outline(text, font, size, at, color, wide, gap=0):
    """The text as a tube: its outline only."""
    layer = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    face = ImageFont.truetype(font, size)
    if not gap:
        draw.text(at, text, font=face, fill=(0, 0, 0, 0), anchor="mm", stroke_width=wide, stroke_fill=color)
        return layer
    total = sum(draw.textlength(c, font=face) for c in text) + gap * (len(text) - 1)
    x = at[0] - total / 2
    for c in text:
        draw.text((x, at[1]), c, font=face, fill=(0, 0, 0, 0), anchor="lm", stroke_width=wide, stroke_fill=color)
        x += draw.textlength(c, font=face) + gap
    return layer


def tube(canvas, text, font, size, at, color, lit=True, turn=0.0, gap=0, wide=7):
    layer = outline(text, font, size, at, color if lit else DEAD, wide, gap)
    if turn:
        layer = layer.rotate(turn, resample=Image.BICUBIC, center=at)
    if not lit:
        canvas.alpha_composite(layer)
        return
    for blur in (wide * 4, wide * 1.5):                      # the glow, wide then tight
        glow = layer.filter(ImageFilter.GaussianBlur(blur))
        glow.putalpha(glow.getchannel("A").point(lambda v: int(min(255, v * 2.0))))
        canvas.alpha_composite(glow)
    canvas.alpha_composite(layer)
    core = outline(text, font, size, at, (255, 240, 245), max(1, wide // 3), gap)       # the white-hot middle of the tube
    canvas.alpha_composite(core.rotate(turn, resample=Image.BICUBIC, center=at) if turn else core)


A_AT, A_TURN = (535, 262), -14.0

sign = Image.new("RGBA", SIZE, (0, 0, 0, 0))
tube(sign, "B", ROUND, 330, (300, 230), PINK)
tube(sign, "a", ROUND, 330, A_AT, PINK, lit=False, turn=A_TURN)
tube(sign, "D", ROUND, 330, (780, 230), PINK)
tube(sign, "PINBALL", DIN, 118, (550, 500), CYAN, gap=36)
tube(sign, "SO BaD IT'S GOOD", DIN, 58, (550, 660), GOLD, gap=10, wide=3)
letter = Image.new("RGBA", SIZE, (0, 0, 0, 0))
tube(letter, "a", ROUND, 330, A_AT, PINK, turn=A_TURN)

both = Image.alpha_composite(sign, letter)
box = both.getbbox()
box = (max(0, box[0] - 8), max(0, box[1] - 8), min(SIZE[0], box[2] + 8), min(SIZE[1], box[3] + 8))
sign.crop(box).save(ART + "bad_logo.png")
letter.crop(box).save(ART + "bad_logo_a.png")
print("logo", sign.crop(box).size)

# the preview: on, a stutter, on, out for a while, back
back = Image.new("RGBA", SIZE, (16, 17, 24, 255))
off = Image.alpha_composite(back, sign).crop(box).convert("RGB")
on = Image.alpha_composite(Image.alpha_composite(back, sign), letter).crop(box).convert("RGB")
half = Image.blend(off, on, 0.45)
frames, times = [], []
for picture, ms in ((on, 1500), (off, 70), (on, 90), (off, 60), (half, 60), (on, 900), (off, 520), (half, 70), (off, 110), (on, 80),
                    (off, 90), (on, 2100), (half, 60), (off, 850), (on, 60), (off, 60)):
    frames.append(picture.resize((picture.width // 2, picture.height // 2), Image.LANCZOS))
    times.append(ms)
frames[0].save(OUT + "bad_logo.gif", save_all=True, append_images=frames[1:], duration=times, loop=0)
on.save(OUT + "bad_logo_on.png")
