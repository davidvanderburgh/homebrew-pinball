"""Cut a character's animation out of the show, frame by frame, for the video modes.

    python tools/media/sprites.py <game> --show <folder of videos> [name ...]

machines/<game>/sprites.yaml says where each one is:

    astro_run:
      from: [S01E04, 1501.2, 1.0]     # part of the video's file name, start second, seconds long
      every: 2                        # the show is drawn on twos: every second frame is a new drawing
      colour: [119, 131, 148]         # the character's main colour, and how near a pixel must be to count
      near: 30
      where: [40, 150, 260, 330]      # left, top, right, bottom: the character's body is somewhere in here
      tall: 220                       # the height the frames are saved at

Or, from a sprite sheet someone has already drawn (machines/<game>/thumbs/sheets/<sheet>.png, private too):

    george_run:
      sheet: george
      cells: [[93, 1, 109, 49], ...]  # left, top, right, bottom of each frame, in order
      clear: [[147, 187, 236], [27, 89, 153]]     # the sheet's background colours
      wide: 40                        # every frame is centred on a canvas this wide, standing on its bottom edge
      times: 4                        # and made this many times bigger, pixel for pixel

The character is found by colour: everything joined up that is its colour, the white of its head or one of
its `also` colours, and the dark outline right by those. `keep` and `drop` are boxes of the picture that
bound it and that hold something else of its colour. It only
works for a shot where the camera is still and nothing else of that colour touches the character. The frames
that make one loop are kept: machines/<game>/thumbs/sprites/<name>_<n>.png. They are the show's own
drawings, so like the clips they are private media and never go in the public repo.
"""
import argparse
import pathlib
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[2]


def near(picture, colour, limit):
    """White where the picture is within `limit` of `colour` (the largest difference of the three channels)."""
    far = None
    for band, want in zip(picture.split(), colour):
        off = band.point(lambda v, want=want: abs(v - want))
        far = off if far is None else ImageChops.lighter(far, off)
    return far.point(lambda v: 255 if v < limit else 0)


def part_at(mask, seed):
    """The connected part of a mask that holds `seed`."""
    work = mask.copy()
    ImageDraw.floodfill(work, seed, 128)
    return work.point(lambda v: 255 if v == 128 else 0)


def filled(mask):
    """The mask with its holes filled: whatever the outside cannot reach."""
    wide = Image.new("L", (mask.width + 2, mask.height + 2), 0)
    wide.paste(mask, (1, 1))
    ImageDraw.floodfill(wide, (0, 0), 128)
    return wide.point(lambda v: 0 if v == 128 else 255).crop((1, 1, mask.width + 1, mask.height + 1))


def cut(picture, spec):
    body = near(picture, spec["colour"], int(spec.get("near", 30)))
    core = body.filter(ImageFilter.MinFilter(int(spec.get("core", 21))))      # somewhere well inside the character
    if spec.get("where"):                                           # and inside the part of the picture it is known to be in
        only = Image.new("L", core.size, 0)
        only.paste(255, tuple(spec["where"]))
        core = ImageChops.darker(core, only)
    box = core.getbbox()
    if not box:
        return None
    seed = next((x, y) for y in range(box[1], box[3]) for x in range(box[0], box[2]) if core.getpixel((x, y)))
    r, g, b = picture.split()
    if spec.get("tint"):                                            # blue less red must be in this range too (a grey that leans blue)
        lean = ImageChops.subtract(b, r)
        body = ImageChops.darker(body, lean.point(lambda v: 255 if spec["tint"][0] <= v <= spec["tint"][1] else 0))
    dark = picture.convert("L").point(lambda v: 255 if v < int(spec.get("dark", 50)) else 0)       # its outline
    low, high = ImageChops.darker(ImageChops.darker(r, g), b), ImageChops.lighter(ImageChops.lighter(r, g), b)
    white = ImageChops.darker(low.point(lambda v: 255 if v > int(spec.get("white", 185)) else 0),      # pale and without colour:
                              ImageChops.subtract(high, low).point(lambda v: 255 if v < 26 else 0))    # a muzzle, an eye
    top = Image.new("L", body.size, 0)                              # which is only on the head: above the body's middle
    top.paste(255, (0, 0, body.width, seed[1] + int(spec.get("head", 30))))
    made_of = ImageChops.lighter(ImageChops.lighter(body, dark), ImageChops.darker(white, top))
    for colour in spec.get("also") or []:                           # and whatever else it wears
        made_of = ImageChops.lighter(made_of, near(picture, colour, int(spec.get("near", 30))))
    only = Image.new("L", body.size, 255 if not spec.get("keep") else 0)
    if spec.get("keep"):                                            # nothing outside this is the character
        only.paste(255, tuple(spec["keep"]))
    for box in spec.get("drop") or []:                              # nor is anything in these
        only.paste(0, tuple(box))
    shape = part_at(ImageChops.darker(made_of, only), seed)
    stout = int(spec.get("stout", 0))                               # the background's lines run on from it. What is not within
    if stout:                                                       # reach of a stout part of it (a body, a head, a leg) goes,
        solid = shape.filter(ImageFilter.MinFilter(stout)).filter(ImageFilter.MaxFilter(stout))        # but for the `safe`
        by = solid.filter(ImageFilter.MaxFilter(2 * int(spec.get("reach", 10)) + 1))                   # boxes (a thin tail)
        for box in spec.get("safe") or []:
            by.paste(255, tuple(box))
        shape = part_at(ImageChops.darker(shape, by), seed)
    if spec.get("fill"):                                            # it has no holes
        shape = filled(shape)
    return shape


def from_sheet(folder, out, name, spec):
    """Frames cut from a drawn sprite sheet: its background made clear, each on the same canvas, made bigger."""
    sheet = Image.open(folder / "thumbs" / "sheets" / (spec["sheet"] + ".png")).convert("RGBA")
    clear = [tuple(c) for c in spec.get("clear") or []]
    times = int(spec.get("times", 4))
    tall = max(c[3] - c[1] for c in spec["cells"])
    wide = int(spec.get("wide") or max(c[2] - c[0] for c in spec["cells"]))
    for old in out.glob(name + "_*.png"):
        old.unlink()
    for n, cell in enumerate(spec["cells"]):
        frame = sheet.crop(tuple(cell))
        frame.putdata([(0, 0, 0, 0) if p[:3] in clear else p for p in frame.getdata()])
        canvas = Image.new("RGBA", (wide, tall), (0, 0, 0, 0))
        canvas.paste(frame, ((wide - frame.width) // 2, tall - frame.height))
        canvas.resize((wide * times, tall * times), Image.NEAREST).save(out / ("%s_%d.png" % (name, n)))
    return len(spec["cells"])


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("game")
    parser.add_argument("--show", help="the folder of videos: needed only for what is cut from the show")
    parser.add_argument("names", nargs="*")
    args = parser.parse_args(argv)
    folder = ROOT / "machines" / args.game
    out = folder / "thumbs" / "sprites"
    out.mkdir(parents=True, exist_ok=True)
    for name, spec in YAML(typ="safe").load((folder / "sprites.yaml").read_text(encoding="utf-8")).items():
        if args.names and name not in args.names:
            continue
        if spec.get("sheet"):
            print("%s: %d frames" % (name, from_sheet(folder, out, name, spec)))
            continue
        part, start, long = spec["from"]
        videos = [p for p in pathlib.Path(args.show).rglob("*") if part in p.name and p.suffix.lower() in (".mp4", ".mkv", ".avi")]
        if len(videos) != 1:
            raise SystemExit("%r matches %d videos, need exactly 1" % (part, len(videos)))
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", str(videos[0]), "-t", str(long),
                            str(pathlib.Path(tmp) / "%03d.png")], check=True)
            frames = sorted(pathlib.Path(tmp).glob("*.png"))[::int(spec.get("every", 2))]
            cuts = []
            for frame in frames:
                picture = Image.open(frame).convert("RGB")
                mask = cut(picture, spec)
                if mask is not None:
                    cuts.append((picture, mask))
        if len(cuts) < 4:
            raise SystemExit("%s: the character was found in only %d frames" % (name, len(cuts)))

        def unlike(a, b):                                           # how different two outlines are
            return sum(ImageChops.difference(a, b).resize((64, 48)).tobytes())

        least = int(spec.get("least", 4))                           # one loop: up to the frame most like the first
        loop = min(range(least, len(cuts)), key=lambda n: unlike(cuts[0][1], cuts[n][1])) if len(cuts) > least else len(cuts)
        cuts = cuts[:loop]
        box = None
        for _, mask in cuts:                                        # one box for them all, so the loop does not jitter
            b = mask.getbbox()
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        for old in out.glob(name + "_*.png"):
            old.unlink()
        tall = int(spec.get("tall", 220))
        for n, (picture, mask) in enumerate(cuts):
            made = picture.convert("RGBA")
            made.putalpha(mask.filter(ImageFilter.GaussianBlur(0.7)))
            made = made.crop(box)
            made = made.resize((round(made.width * tall / made.height), tall), Image.LANCZOS)
            made.save(out / ("%s_%d.png" % (name, n)))
        print("%s: %d frames, %d x %d" % (name, len(cuts), made.width, made.height))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
