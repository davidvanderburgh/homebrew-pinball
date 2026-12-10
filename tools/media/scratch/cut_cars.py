"""Cut the picked car candidates out of their magenta backgrounds into machines/jetsons/art.

Only magenta joined to the picture's edge goes: pink seen through a glass dome stays.
"""
import sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = sys.argv[1].rstrip("/\\") + "/"
PICKS = {"car_family": 2, "car_sport": 2, "car_bus": 2, "car_scooter": 1, "car_red": 2}
RED = {"car_red"}      # the style makes every body teal: these have the teal turned to the coral red of the first car

for name, seed in PICKS.items():
    rgb = Image.open("C:/tmp/jetsons-art/cars/%s_%d.png" % (name, seed)).convert("RGB")
    r, g, b = rgb.split()
    keyed = ImageChops.subtract(ImageChops.darker(r, b), g).point(lambda v: 255 if v > 30 else 0)     # magenta: green well under red and blue
    w, h = keyed.size
    for x in range(0, w, 8):
        for y in (0, h - 1):
            if keyed.getpixel((x, y)) == 255:
                ImageDraw.floodfill(keyed, (x, y), 128)
    for y in range(0, h, 8):
        for x in (0, w - 1):
            if keyed.getpixel((x, y)) == 255:
                ImageDraw.floodfill(keyed, (x, y), 128)
    keep = keyed.point(lambda v: 0 if v == 128 else 255)
    alpha = keep.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    if name in RED:
        h, s, v = out.convert("RGB").convert("HSV").split()
        teal = h.point(lambda x: 255 if 100 <= x <= 145 else 0)             # hue is 0 to 255 here; teal sits near 125
        teal = ImageChops.multiply(teal, s.point(lambda x: 255 if x > 120 else 0))      # the body only: the pale glass dome keeps its blue
        h = Image.composite(Image.new("L", h.size, 4), h, teal)             # coral red
        red = Image.merge("HSV", (h, s, v)).convert("RGB").convert("RGBA")
        red.putalpha(out.getchannel("A"))
        out = red
    out = out.crop(keep.getbbox())
    out.thumbnail((420, 420))                       # they are drawn at most 60 pixels tall
    out.save(OUT + name + ".png")
    print(name, out.size)
