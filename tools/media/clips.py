"""Cut a game's display clips out of the source videos.

    python tools/media/clips.py <game> <folder of source videos> [name ...]

machines/<game>/clips.yaml lists each clip: the pieces of video it is made of,
as [part of the video's file name, start second, end second]. Each clip is
written to machines/<game>/clips/<name>.ogv (Ogg Theora, the format Godot
plays), silent, 640x480, every frame a key frame: Godot garbles the picture when it has to skip frames of anything else. Name clips on the command line to cut only those.
The source folder is only read.
"""
import pathlib
import subprocess
import sys

from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[2]


def find(folder, part):
    hits = sorted(p for p in folder.rglob("*.mp4") if part in p.name)
    if len(hits) != 1:
        raise SystemExit("%r matches %d videos, need exactly 1" % (part, len(hits)))
    return hits[0]


def cut(folder, pieces, out):
    cmd, chain = ["ffmpeg", "-v", "error", "-y"], ""
    for n, (part, start, end) in enumerate(pieces):
        cmd += ["-ss", str(start), "-t", str(round(end - start, 3)), "-i", str(find(folder, part))]
        chain += "[%d:v:0]fps=24,scale=640:480,setsar=1[v%d];" % (n, n)
    chain += "".join("[v%d]" % n for n in range(len(pieces))) + "concat=n=%d:v=1:a=0[out]" % len(pieces)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(cmd + ["-filter_complex", chain, "-map", "[out]", "-an",
                                 "-c:v", "libtheora", "-q:v", "8", "-g", "1", "-pix_fmt", "yuv420p", str(out)])


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    game, folder, only = argv[0], pathlib.Path(argv[1]), argv[2:]
    clips = YAML(typ="safe").load((ROOT / "machines" / game / "clips.yaml").read_text())
    for name, pieces in clips.items():
        if only and name not in only:
            continue
        out = ROOT / "machines" / game / "clips" / (name + ".ogv")
        cut(folder, pieces, out)
        print("%s: %d KB" % (name, out.stat().st_size // 1024))


if __name__ == "__main__":
    main(sys.argv[1:])
