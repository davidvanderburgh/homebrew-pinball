"""Cut the characters' faces for the video modes out of a game's episode thumbnails.

    python tools/media/faces.py <game>

machines/<game>/faces.yaml says where each face is: the thumbnail, and its middle and radius as parts of the
picture's width (so it does not matter what size the thumbnail is). Each becomes a round picture with a
cream rim, machines/<game>/thumbs/faces/<who>.png. They are frames of the show, so like the clips and the
thumbnails they stay out of the public repo and go to the private media store.
"""
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFilter
from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[2]
SIZE = 256


def main(argv):
    game = argv[0] if argv else "jetsons"
    folder = ROOT / "machines" / game
    faces = YAML(typ="safe").load((folder / "faces.yaml").read_text(encoding="utf-8"))
    out = folder / "thumbs" / "faces"
    out.mkdir(parents=True, exist_ok=True)
    for who, (thumb, x, y, r) in faces.items():
        picture = Image.open(folder / "thumbs" / (thumb + ".png")).convert("RGB")
        w = picture.width
        box = [int((x - r) * w), int(y * w - r * w), int((x + r) * w), int(y * w + r * w)]
        face = picture.crop(box).resize((SIZE, SIZE), Image.LANCZOS)
        big = Image.new("L", (SIZE * 4, SIZE * 4), 0)
        ImageDraw.Draw(big).ellipse((8, 8, SIZE * 4 - 9, SIZE * 4 - 9), fill=255)
        mask = big.resize((SIZE, SIZE), Image.LANCZOS)
        made = face.convert("RGBA")
        made.putalpha(mask)
        rim = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        ImageDraw.Draw(rim).ellipse((3, 3, SIZE - 4, SIZE - 4), outline=(255, 247, 214, 255), width=9)
        ImageDraw.Draw(rim).ellipse((1, 1, SIZE - 2, SIZE - 2), outline=(13, 26, 69, 255), width=3)
        made.alpha_composite(rim)
        made.save(out / (who + ".png"))
        print(who, thumb)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
