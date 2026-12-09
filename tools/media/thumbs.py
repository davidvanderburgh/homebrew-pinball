"""Make a thumbnail for each episode from its clip, for the screen where the player chooses.

    python tools/media/thumbs.py <game>

Each folder under machines/<game>/clips is an episode (named as its title, lower
case with _ for spaces). The picture is taken from its episode.ogv, or its first
clip if it has none, a moment in, and written to machines/<game>/thumbs/<episode>.png.
Like the clips, the thumbnails stay out of git.
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
AT = 1.8            # seconds into the clip: past the cut, where its first line is being said
SIZE = "480:360"


def main(game):
    clips = ROOT / "machines" / game / "clips"
    out = ROOT / "machines" / game / "thumbs"
    out.mkdir(exist_ok=True)
    made = 0
    for folder in sorted(p for p in clips.iterdir() if p.is_dir()):
        clip = folder / "episode.ogv"
        if not clip.exists():
            found = sorted(folder.glob("*.ogv"))
            if not found:
                continue
            clip = found[0]
        subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-ss", str(AT), "-i", str(clip), "-frames:v", "1",
                               "-vf", "scale=" + SIZE, str(out / (folder.name + ".png"))])
        made += 1
    print("%d thumbnails in %s" % (made, out))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
