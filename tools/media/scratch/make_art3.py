"""One-off: cut the video frame, the saucer car and the sign banner out into machines/jetsons/art."""
import sys
import numpy as np
from PIL import Image, ImageFilter

SRC = "C:/tmp/jetsons-art/"
OUT = sys.argv[1].rstrip("/\\") + "/"


def cut(src, name, screen=False):
    a = np.asarray(Image.open(SRC + src).convert("RGB")).astype(np.int32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    gone = g < np.minimum(r, b) - 30                       # magenta
    green = (g > r + 50) & (g > b + 50)
    if screen:
        gone = gone | green
    keep = ~gone
    alpha = Image.fromarray((keep * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    ys, xs = np.nonzero(keep)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    Image.fromarray(np.dstack([a, np.asarray(alpha)]).astype(np.uint8), "RGBA").crop(box).save(OUT + name + ".png")
    wd, ht = box[2] - box[0], box[3] - box[1]
    line = "%s: %dx%d" % (name, wd, ht)
    if screen:
        # the screen is the rows and columns that are mostly green, so stray green specks don't count
        cols = np.nonzero(green.sum(axis=0) > 0.3 * green.sum(axis=0).max())[0]
        rows = np.nonzero(green.sum(axis=1) > 0.3 * green.sum(axis=1).max())[0]
        hole = ((cols.min() - box[0]) / wd, (rows.min() - box[1]) / ht, (cols.max() + 1 - box[0]) / wd, (rows.max() + 1 - box[1]) / ht)
        line += ", screen %s, screen aspect %.3f" % (", ".join("%.4f" % v for v in hole),
                                                     (cols.max() - cols.min()) / (rows.max() - rows.min()))
    print(line)


cut("gen8/tvframe_6.png", "tvframe", True)


