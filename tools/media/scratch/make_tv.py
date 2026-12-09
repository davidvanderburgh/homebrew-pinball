"""One-off: turn the cut-out television (art/tvframe.png, as make_art3.py leaves it) into a border that can be
stretched to any size: the antennas come off as their own picture, and the rest is halved in size.
Prints the numbers the scene needs."""
import sys
import numpy as np
from PIL import Image

OUT = sys.argv[1].rstrip("/\\") + "/"
HOLE = (0.1042, 0.2491, 0.8958, 0.8176)        # the screen, as fractions of the uncut picture
SCALE = 0.5

im = Image.open(OUT + "tvframe.png").convert("RGBA")
a = np.asarray(im).copy()
solid = a[..., 3] > 128
wide = solid.sum(axis=1)
top = int(np.argmax(wide > 0.3 * im.width))            # the first row of the cabinet itself
antenna = Image.fromarray(a[:top])
antenna = antenna.crop(antenna.getbbox())
antenna.resize((int(antenna.width * SCALE), int(antenna.height * SCALE)), Image.LANCZOS).save(OUT + "antenna.png")

body = Image.fromarray(a[top:])
wd, ht = body.size
hole = (HOLE[0] * im.width, HOLE[1] * im.height - top, HOLE[2] * im.width, HOLE[3] * im.height - top)
body = body.resize((int(wd * SCALE), int(ht * SCALE)), Image.LANCZOS)
body.save(OUT + "tvframe.png")
left, up, right, down = hole[0] * SCALE, hole[1] * SCALE, (wd - hole[2]) * SCALE, (ht - hole[3]) * SCALE
print("frame %dx%d  antenna %dx%d  cabinet top row %d" % (body.width, body.height, antenna.width * SCALE, antenna.height * SCALE, top))
print("border left %.0f top %.0f right %.0f bottom %.0f" % (left, up, right, down))
