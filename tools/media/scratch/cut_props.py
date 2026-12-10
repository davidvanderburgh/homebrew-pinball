"""Cut the picked video-mode props out of their magenta backgrounds into machines/jetsons/art."""
import sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter
OUT = sys.argv[1].rstrip("/\\") + "/"
PICKS = {"vm_hat": 1, "vm_shoe": 2, "vm_bag": 1, "vm_gift": 1, "vm_bill": 2, "vm_drone": 1, "vm_hurdle": 1, "vm_vacuum": 2, "vm_bone": 2}
for name, seed in PICKS.items():
    rgb = Image.open("C:/tmp/jetsons-art/vm/%s_%d.png" % (name, seed)).convert("RGB")
    r, g, b = rgb.split()
    keyed = ImageChops.subtract(ImageChops.darker(r, b), g).point(lambda v: 255 if v > 30 else 0)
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
    out = rgb.convert("RGBA")
    out.putalpha(keep.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8)))
    out = out.crop(keep.getbbox())
    out.thumbnail((260, 260))
    out.save(OUT + name + ".png")
    print(name, out.size)
