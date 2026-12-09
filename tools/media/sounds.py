"""Cut a game's music, callouts and effects.

    python tools/media/sounds.py <game> --stock <stock code .zip> --show <folder of videos> [name ...]

machines/<game>/sounds.yaml lists each sound by bus (music, voice, effects) and
where it comes from. Each is written to machines/<game>/sounds/<bus>/<name>.ogg
at one loudness per bus, so nothing jumps out, and config/sounds_auto.yaml is
written so that posting play_<name> plays it. Only missing sounds are cut
unless --again is given; name sounds to cut just those.
The sources are only read.
"""
import argparse
import pathlib
import subprocess
import tempfile
import zipfile

from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[2]
LOUDNESS = {"music": -23, "voice": -15, "effects": -18}     # LUFS: music sits under speech
SHORT = 3.0             # loudnorm needs a few seconds; shorter sounds are peak-levelled instead


def video(folder, part):
    hits = sorted(p for p in folder.rglob("*.mp4") if part in p.name)
    if len(hits) != 1:
        raise SystemExit("%r matches %d videos, need exactly 1" % (part, len(hits)))
    return hits[0]


def seconds_of(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def cut(bus, spec, out, args, tmp):
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if "stock" in spec:
        if not args.stock:
            raise SystemExit("%s needs --stock" % out.stem)
        with zipfile.ZipFile(args.stock) as z:
            inner = next(n for n in z.namelist() if n.endswith(spec["stock"]))
            src = pathlib.Path(tmp) / "stock.wav"
            src.write_bytes(z.read(inner))
        length = seconds_of(src)
        cmd += ["-i", str(src)]
    else:
        if not args.show:
            raise SystemExit("%s needs --show" % out.stem)
        part, start, end = spec["show"]
        length = end - start
        cmd += ["-ss", str(start), "-t", str(round(length, 3)), "-i", str(video(pathlib.Path(args.show), part)), "-map", "0:a:0"]
    if length >= SHORT:
        level = "loudnorm=I=%d:TP=-1.5:LRA=11" % LOUDNESS[bus]
    else:
        level = "dynaudnorm=p=0.7:m=5"                     # a click or a pop: bring its peak up, no more
    fade = ",afade=t=in:d=0.02,afade=t=out:st=%.3f:d=0.05" % max(0, length - 0.05) if "show" in spec else ""
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(cmd + ["-af", level + fade, "-ar", "44100", "-ac", "2", "-c:a", "libvorbis", "-q:a", "5", str(out)])
    return length


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("game")
    parser.add_argument("--stock")
    parser.add_argument("--show")
    parser.add_argument("--again", action="store_true", help="cut everything again, not only what is missing")
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    sounds = YAML(typ="safe").load((ROOT / "machines" / args.game / "sounds.yaml").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        for bus, entries in sounds.items():
            for name, spec in entries.items():
                if args.names and name not in args.names:
                    continue
                out = ROOT / "machines" / args.game / "sounds" / bus / (name + ".ogg")
                if out.exists() and not args.again and not args.names:
                    continue
                length = cut(bus, spec, out, args, tmp)
                print("%-8s %-18s %6.1f s  %4d KB" % (bus, name, length, out.stat().st_size // 1024))
    write_config(args.game, sounds)


def write_config(game, sounds):
    """config/sounds_auto.yaml: posting play_<name> plays that sound on its bus. Music loops."""
    lines = ["#config_version=6", "", "# Written by tools/media/sounds.py from sounds.yaml. Do not edit: change sounds.yaml and re-run it.",
             "sound_player:"]
    for bus, entries in sounds.items():
        for name in entries:
            more = ", loops: -1" if bus == "music" else ""
            lines.append("  play_%s: {%s: {bus: %s%s}}" % (name, name, bus, more))
    path = ROOT / "machines" / game / "config" / "sounds_auto.yaml"
    path.write_text("\n".join(lines) + "\n")
    print("wrote", path)


if __name__ == "__main__":
    main()
