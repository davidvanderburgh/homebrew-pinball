"""Cut the show's own title lettering out of the 1962 opening.

The lettering holds still for about two seconds while the sky and the car move
behind it, so the middle value of each pixel across those frames is the
lettering with the film grain and the moving things averaged away.
    python real_logo.py <folder of frames> <out.png> <check.jpg>
"""
import glob
import sys

import numpy as np
from PIL import Image, ImageFilter

frames = np.stack([np.asarray(Image.open(f).convert("RGB")).astype(np.float32)
                   for f in sorted(glob.glob(sys.argv[1] + "/*.png"))])
print(len(frames), "frames")
Image.fromarray(np.median(frames, axis=0).astype(np.uint8)).crop((70, 70, 580, 272)).resize((1020, 404), Image.LANCZOS).save(sys.argv[3].replace(".jpg", "_src.jpg"), quality=92)
med = np.median(frames, axis=0)
luma = med[70:272, 70:580] @ np.array([0.3, 0.59, 0.11], dtype=np.float32)
print('luma percentiles 5 25 50 75 85 95 99:', np.percentile(luma, [5, 25, 50, 75, 85, 95, 99]).round())
sky, ink = np.percentile(luma, 50), np.percentile(luma, 97)
warm = np.zeros(med.shape[:2], dtype=np.float32)
warm[70:272, 70:580] = np.clip((luma - sky) / (ink - sky), 0, 1)       # the letters are the brightest thing there
small = Image.fromarray((warm * 255).astype(np.uint8)).crop((70, 70, 580, 272))

SCALE = 4
big = small.resize((small.width * SCALE, small.height * SCALE), Image.BICUBIC)
big = big.filter(ImageFilter.GaussianBlur(2.0)).point(lambda v: min(255, max(0, (v - 118) * 7)))
# drop specks: keep only what is near a solid part
solid = big.point(lambda v: 255 if v > 200 else 0).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(41))
mask = Image.fromarray(np.minimum(np.asarray(big), np.asarray(solid)))

pad = 40
size = (mask.width + 2 * pad, mask.height + 2 * pad)
logo = Image.new("RGBA", size, (0, 0, 0, 0))
logo.paste(Image.new("RGBA", mask.size, (10, 28, 86, 255)), (pad - 14, pad + 16), mask)     # the navy shadow
logo.paste(Image.new("RGBA", mask.size, (255, 247, 214, 255)), (pad, pad), mask)
box = logo.getbbox()
logo = logo.crop(box)
logo = logo.resize((logo.width // 2, logo.height // 2), Image.LANCZOS)
logo.save(sys.argv[2])
print("logo", logo.size)
back = Image.new("RGBA", (logo.width + 80, logo.height + 80), (95, 160, 205, 255))
back.alpha_composite(logo, (40, 40))
back.convert("RGB").save(sys.argv[3], quality=92)
