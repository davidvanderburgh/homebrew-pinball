import sys
import numpy as np
from PIL import Image, ImageFilter
src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
a = np.asarray(im).astype(int)
r, g, b = a[..., 0], a[..., 1], a[..., 2]
back = (g < np.minimum(r, b) - 35) & (r > 110) & (b > 100)
green = (g > r + 90) & (g > b + 90) & (g > 170)
def grow(mask, n):
    m = Image.fromarray((mask * 255).astype("uint8"))
    for _ in range(n):
        m = m.filter(ImageFilter.MaxFilter(3))
    return np.asarray(m) > 127
clear = grow(back, 2) | grow(green, 2)
alpha = Image.fromarray(((~clear) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.9))
rgba = im.copy(); rgba.putalpha(alpha)
ys, xs = np.where(~clear)
box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
gy, gx = np.where(green)
print("crop", box)
print("screen", gx.min() - box[0], gy.min() - box[1], gx.max() - box[0], gy.max() - box[1])
cream = (r > 210) & (g > 205) & (b > 160) & (r - b < 80)
cy, cx = np.where(cream & (np.arange(a.shape[0])[:, None] > gy.max() + 10))
rows = np.bincount(cy, minlength=a.shape[0]); cols = np.bincount(cx, minlength=a.shape[1])
py = np.where(rows > rows.max() * 0.6)[0]; px = np.where(cols > cols.max() * 0.6)[0]
print("plate", px.min() - box[0], py.min() - box[1], px.max() - box[0], py.max() - box[1])
rgba.crop(box).save(out)
print("size", rgba.crop(box).size)