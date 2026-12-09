"""Join a run's playfield frames and display frames into one side-by-side clip.

    python tools/clip.py <folder> [out.mp4]

<folder> is one tools/shots.py wrote: pf/<clock ms>.jpg from the playfield view
and display/<clock ms>.jpg from the display. Both are named by the same clock,
so each output frame shows what each looked like at that moment: the playfield
on the left, the part of the display the cabinet's cut-out shows on the right.
With display/audio.wav (everything the display played) the clip has its sound.
"""
import pathlib
import subprocess
import sys

from PIL import Image

FPS = 15
SIZE = (1920, 1080)
FIELD_WIDE = 540                    # the playfield view is 540x1080
WINDOW = (0, 30, 960, 510)          # the visible 2:1 window in a half-size display frame (display.cfg, halved)


def frames(folder):
    out = sorted((int(f.stem), f) for f in folder.glob("*.jpg") if f.stem.isdigit())
    return out


def at(listing, when, index):
    """The last frame at or before `when`, from `index` on: (index, path)."""
    while index + 1 < len(listing) and listing[index + 1][0] <= when:
        index += 1
    return index, listing[index][1]


def main(folder, out=None):
    folder = pathlib.Path(folder)
    out = pathlib.Path(out) if out else folder / "game.mp4"
    field, display = frames(folder / "pf"), frames(folder / "display")
    if not field or not display:
        raise SystemExit("need both pf/ and display/ frames in %s (pf %d, display %d)" % (folder, len(field), len(display)))
    start, end = max(field[0][0], display[0][0]), min(field[-1][0], display[-1][0])
    wide = SIZE[0] - FIELD_WIDE
    tall = wide * (WINDOW[3] - WINDOW[1]) // (WINDOW[2] - WINDOW[0])
    sound, began = folder / "display" / "audio.wav", folder / "display" / "audio_start.txt"
    audio = []
    if sound.exists() and began.exists():          # the display's own sound mix, started where the picture starts
        skip = max(0.0, (start - int(began.read_text().strip())) / 1000.0)
        audio = ["-ss", "%.3f" % skip, "-i", str(sound), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    ffmpeg = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % SIZE, "-r", str(FPS),
         "-i", "-"] + audio + ["-pix_fmt", "yuv420p", "-crf", "20", str(out)], stdin=subprocess.PIPE)
    fi = di = count = 0
    last = (None, None, None)
    when = start
    while when <= end:
        fi, fpath = at(field, when, fi)
        di, dpath = at(display, when, di)
        if (fpath, dpath) != last[:2]:
            page = Image.new("RGB", SIZE, (0, 0, 0))
            page.paste(Image.open(fpath).convert("RGB").resize((FIELD_WIDE, SIZE[1])), (0, 0))
            shown = Image.open(dpath).convert("RGB").crop(WINDOW).resize((wide, tall), Image.BILINEAR)
            page.paste(shown, (FIELD_WIDE, (SIZE[1] - tall) // 2))
            last = (fpath, dpath, page.tobytes())
        ffmpeg.stdin.write(last[2])
        count += 1
        when += 1000 // FPS
    ffmpeg.stdin.close()
    ffmpeg.wait()
    print("%d frames, %.0f s, %s -> %s" % (count, count / FPS, "with sound" if audio else "no sound", out))
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(*sys.argv[1:3])
