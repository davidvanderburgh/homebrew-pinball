"""Join a run's playfield frames and display frames into one side-by-side clip.

    python tools/clip.py <folder> [out.mp4]

<folder> is one tools/shots.py wrote: pf/<clock ms>.jpg from the playfield view
and display/<clock ms>.jpg from the display. Both are named by the same clock,
so each output frame shows what each looked like at that moment: the playfield
on the left, the part of the display the cabinet's cut-out shows on the right.
The display is shown pixel for pixel as it was drawn (1920x960) at 60 frames a
second, so the clip is as sharp and as smooth as the screen itself.

Each frame the display drew is used exactly once, in order: the display draws
60 a second, so its frames ARE the clip's. Their clock times wobble by a few
milliseconds (when each happened to be read back), and picking frames by the
clock against a second 60-a-second clock repeats some and drops others, which
looks like stutter the screen never had. A frame is repeated only where the
display really did miss frames (a gap of more than a frame and a half), to
keep the picture in step with the sound.
With display/audio.wav (everything the display played) the clip has its sound.
"""
import pathlib
import subprocess
import sys

from PIL import Image

FPS = 60
WINDOW = (0, 60, 1920, 1020)        # the visible 2:1 window in a display frame (display.cfg)
TALL = WINDOW[3] - WINDOW[1]
FIELD_WIDE = TALL // 2              # the playfield view is 540x1080: half as wide as tall
SIZE = (FIELD_WIDE + WINDOW[2] - WINDOW[0], TALL)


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
    sound, began = folder / "display" / "audio.wav", folder / "display" / "audio_start.txt"
    audio = []
    if sound.exists() and began.exists():          # the display's own sound mix, started where the picture starts
        skip = max(0.0, (start - int(began.read_text().strip())) / 1000.0)
        audio = ["-ss", "%.3f" % skip, "-i", str(sound), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    ffmpeg = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % SIZE, "-r", str(FPS),
         "-i", "-"] + audio + ["-pix_fmt", "yuv420p", "-crf", "17", "-preset", "fast", str(out)], stdin=subprocess.PIPE)
    fi = count = repeated = 0
    last = (None, None, None)
    field_kept = (None, None)
    shown = [d for d in display if start <= d[0] <= end]
    step = 1000.0 / FPS
    plan = []                           # the display frame for each frame of the clip
    for when, dpath in shown:
        due = (when - shown[0][0]) / step              # where the clock says this frame belongs
        while plan and len(plan) < due - 0.6:          # the display missed frames here: hold the last one
            plan.append(plan[-1])
            repeated += 1
        plan.append(dpath)
    for tick, dpath in enumerate(plan):
        when = shown[0][0] + tick * step
        fi, fpath = at(field, when, fi)
        if (fpath, dpath) != last[:2]:
            if fpath != field_kept[0]:
                field_kept = (fpath, Image.open(fpath).convert("RGB").resize((FIELD_WIDE, TALL), Image.LANCZOS))
            page = Image.new("RGB", SIZE, (0, 0, 0))
            page.paste(field_kept[1], (0, 0))
            page.paste(Image.open(dpath).convert("RGB").crop(WINDOW), (FIELD_WIDE, 0))      # pixel for pixel
            last = (fpath, dpath, page.tobytes())
        ffmpeg.stdin.write(last[2])
        count += 1
    ffmpeg.stdin.close()
    ffmpeg.wait()
    print("%dx%d, %d frames at %d a second (%d repeated where the display missed some), %.0f s, %s -> %s"
          % (SIZE + (count, FPS, repeated, count / FPS, "with sound" if audio else "no sound", out)))
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(*sys.argv[1:3])
