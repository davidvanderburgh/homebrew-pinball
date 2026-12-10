"""The BaD Pinball logo: a neon sign whose "a" has worked loose and flickers.

    python tools/media/scratch/make_logo_neon.py <game's art folder> <folder for the preview>

Writes three pictures of the same size, to be laid one on the other:
    bad_logo.png         the sign without its "a"
    bad_logo_a_off.png   the "a" dark, and nothing else
    bad_logo_a.png       the "a" alight, and nothing else
The display hangs the two letters from HANG, swings them, and fades the lit one in and out (machines/<game>/slides/boards.gd). Also a preview, bad_logo.gif.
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
tube(sign, "D", ROUND, 330, (780, 230), PINK)
tube(sign, "PINBALL", DIN, 118, (550, 500), CYAN, gap=36)
tube(sign, "SO BaD IT'S GOOD", DIN, 44, (550, 606), GOLD, gap=9, wide=2)
letter = Image.new("RGBA", SIZE, (0, 0, 0, 0))
tube(letter, "a", ROUND, 330, A_AT, PINK, turn=A_TURN)
dark = Image.new("RGBA", SIZE, (0, 0, 0, 0))
tube(dark, "a", ROUND, 330, A_AT, PINK, lit=False, turn=A_TURN)
HANG = (A_AT[0] + 4, A_AT[1] - 16)                      # the one nail still holding the letter, inside it near the top
for layer in (dark, letter):                             # the nail's head, on both: it turns on the spot
    nail = ImageDraw.Draw(layer)
    nail.ellipse((HANG[0] - 9, HANG[1] - 9, HANG[0] + 9, HANG[1] + 9), fill=(88, 94, 106), outline=(20, 22, 28), width=2)
    nail.ellipse((HANG[0] - 5, HANG[1] - 6, HANG[0] + 1, HANG[1]), fill=(200, 206, 216))

both = Image.alpha_composite(sign, letter)
box = both.getbbox()
box = (max(0, box[0] - 8), max(0, box[1] - 8), min(SIZE[0], box[2] + 8), min(SIZE[1], box[3] + 8))
sign.crop(box).save(ART + "bad_logo.png")
letter.crop(box).save(ART + "bad_logo_a.png")
dark.crop(box).save(ART + "bad_logo_a_off.png")
print("it hangs from", (HANG[0] - box[0], HANG[1] - box[1]), "in the cropped picture")
print("logo", sign.crop(box).size)

print("the a is at", (A_AT[0] - box[0], A_AT[1] - box[1]), "in the cropped picture")

# The preview, as the display plays it: the "a" stutters, goes out and comes back, and throws sparks each time it
# changes. STEPS is the same list boards.gd has: how bright, then for how long.
import random
import subprocess
import tempfile
STEPS = [[1.0, 1.5], [0.0, 0.07], [1.0, 0.09], [0.0, 0.06], [0.45, 0.06], [1.0, 0.9], [0.0, 0.52], [0.45, 0.07],
         [0.0, 0.11], [1.0, 0.08], [0.0, 0.09], [1.0, 2.1], [0.45, 0.06], [0.0, 0.85], [1.0, 0.06], [0.0, 0.06]]
FPS = 30
back = Image.new("RGBA", SIZE, (16, 17, 24, 255))
base = Image.alpha_composite(back, sign)
ax, ay = A_AT[0] - box[0], A_AT[1] - box[1] - 40
rng = random.Random(3)
sparks, frames, level, at, until = [], [], 1.0, 0, STEPS[0][1]
angle, speed, push = 0.0, 0.0, 1.0                          # the letter's swing, degrees and degrees a second
total = sum(s[1] for s in STEPS)
for n in range(int(total * FPS)):
    clock = n / FPS
    while clock >= until and at + 1 < len(STEPS):
        at += 1
        until += STEPS[at][1]
        if (STEPS[at][0] > 0.5) != (level > 0.5):           # it went out or came on: a burst, and a shove
            for _ in range(rng.randint(10, 18)):
                sparks.append([ax + rng.uniform(-50, 50), ay + rng.uniform(-40, 60), rng.uniform(-340, 340), rng.uniform(-520, -60), rng.uniform(0.35, 0.8), 0.0])
            speed += 55.0 * push
            push = -push
        level = STEPS[at][0]
    speed += (-55.0 * angle - 3.2 * speed) / FPS            # it swings back, and dies down
    angle += speed / FPS
    picture = base.copy()
    picture.alpha_composite(dark.rotate(angle, resample=Image.BICUBIC, center=HANG))
    lit_now = letter.rotate(angle, resample=Image.BICUBIC, center=HANG)
    lit_now.putalpha(lit_now.getchannel("A").point(lambda v: int(v * level)))
    picture.alpha_composite(lit_now)
    picture = picture.crop(box).convert("RGB")
    draw = ImageDraw.Draw(picture)
    for s in sparks:
        s[5] += 1.0 / FPS
        s[3] += 1300.0 / FPS                                # they fall
        s[0] += s[2] / FPS
        s[1] += s[3] / FPS
        left = 1.0 - s[5] / s[4]
        if left > 0:
            color = (255, int(180 + 60 * left), int(90 + 150 * left * left))
            draw.line([(s[0], s[1]), (s[0] - s[2] * 0.035, s[1] - s[3] * 0.035)], fill=color, width=4 if left > 0.5 else 2)
    sparks = [s for s in sparks if s[5] < s[4]]
    frames.append(picture)
on = frames[0]
small = [f.resize((f.width // 2, f.height // 2), Image.LANCZOS) for f in frames]
small[0].save(OUT + "bad_logo.gif", save_all=True, append_images=small[1:], duration=int(1000 / FPS), loop=0)
with tempfile.TemporaryDirectory() as tmp:                  # and a video, which plays anywhere
    for n, f in enumerate(frames * 2):
        f.save("%s/%04d.png" % (tmp, n))
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-r", str(FPS), "-i", tmp + "/%04d.png", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                           "-pix_fmt", "yuv420p", OUT + "bad_logo.mp4"])
on.save(OUT + "bad_logo_on.png")
