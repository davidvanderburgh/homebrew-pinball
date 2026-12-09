"""One-off: cut the one-piece score console out into machines/jetsons/art/scorebar.png and print where its four screens are."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

im = Image.open(sys.argv[1]).convert("RGB")
a = np.asarray(im).astype(np.int32)
r, g, b = a[..., 0], a[..., 1], a[..., 2]
green = (g > r + 50) & (g > b + 50)

# white outside the console goes clear, filled in from the edges
flood = im.copy()
for x in range(0, im.width, 8):
    for y in (0, im.height - 1):
        if min(flood.getpixel((x, y))) > 225:
            ImageDraw.floodfill(flood, (x, y), (255, 0, 255), thresh=45)
for y in range(0, im.height, 8):
    for x in (0, im.width - 1):
        if min(flood.getpixel((x, y))) > 225:
            ImageDraw.floodfill(flood, (x, y), (255, 0, 255), thresh=45)
f = np.asarray(flood).astype(np.int32)
outside = (f[..., 0] == 255) & (f[..., 1] == 0) & (f[..., 2] == 255)
keep = ~(outside | green)
alpha = Image.fromarray((keep * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
Image.fromarray(np.dstack([np.asarray(im), np.asarray(alpha)]).astype(np.uint8), "RGBA").save(sys.argv[2])

cols = green.sum(axis=0) > 20
runs, start = [], None
for x, on in enumerate(list(cols) + [False]):
    if on and start is None:
        start = x
    elif not on and start is not None:
        if x - start > 60:
            runs.append((start, x))
        start = None
print("size", im.size, "screens", len(runs))
for x0, x1 in runs:
    rows = np.nonzero(green[:, x0:x1].sum(axis=1) > 20)[0]
    print("(%d, %d, %d, %d)," % (x0, rows.min(), x1, rows.max() + 1))
