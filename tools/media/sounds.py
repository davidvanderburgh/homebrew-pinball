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
import re
import subprocess
import tempfile
import zipfile

from ruamel.yaml import YAML

import synth

ROOT = pathlib.Path(__file__).resolve().parents[2]
# Callouts must be heard over everything: speech is the loudest, effects well under it, music under both,
# and while a callout plays the music is turned down as well (DUCK).
LOUDNESS = {"music": -27, "voice": -14, "effects": -24}     # LUFS
MEAN = {"voice": -15.0, "effects": -27.0}                     # dB: the average level each callout and effect is set to
DUCK = {"bus": "music", "attenuation": 0.7, "attack": 0.08, "release_point": 0.1, "release": 0.5}
SPEECH = "highpass=f=110,acompressor=threshold=-24dB:ratio=4:attack=5:release=80:makeup=6,"   # even out a line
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
    if "made" in spec:                          # made from scratch (tools/media/synth.py)
        src = pathlib.Path(tmp) / "made.wav"
        length = synth.make(spec["made"], src)
        cmd += ["-i", str(src)]
    elif "stock" in spec:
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
    fade = ",afade=t=in:d=0.02,afade=t=out:st=%.3f:d=0.05" % max(0, length - 0.05) if "show" in spec else ""
    out.parent.mkdir(parents=True, exist_ok=True)
    encode = ["-ar", "44100", "-ac", "2", "-c:a", "libvorbis", "-q:a", "5", str(out)]
    if bus == "music":
        subprocess.check_call(cmd + ["-af", "loudnorm=I=%d:TP=-1.5:LRA=11" % LOUDNESS[bus]] + encode)
        return length
    # a callout or an effect: shape it, measure how loud it really is, then set it to its bus's level exactly
    shape = (SPEECH if bus == "voice" else "") + "anull" + fade
    shaped = pathlib.Path(tmp) / "shaped.wav"
    subprocess.check_call(cmd + ["-af", shape, "-ar", "44100", "-ac", "2", str(shaped)])
    heard = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(shaped), "-af", "volumedetect", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    mean = float(re.search(r"mean_volume: (-?[\d.]+)", heard).group(1))
    gain = MEAN[bus] - mean
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", str(shaped),
                           "-af", "volume=%.1fdB,alimiter=limit=0.95:level=false" % gain] + encode)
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
    write_lengths(args.game)


def write_lengths(game):
    """sounds_index.yaml: every cut sound's length, so the game knows when a callout has finished."""
    folder = ROOT / "machines" / game / "sounds"
    lines = ["# Written by tools/media/sounds.py: seconds each sound lasts. Do not edit."]
    for path in sorted(folder.rglob("*.ogg")):
        lines.append("%s: %.2f" % (path.stem, seconds_of(path)))
    (ROOT / "machines" / game / "sounds_index.yaml").write_text("\n".join(lines) + "\n")


def write_config(game, sounds):
    """config/sounds_auto.yaml: posting play_<name> plays that sound on its bus. Music loops."""
    lines = ["#config_version=6", "", "# Written by tools/media/sounds.py from sounds.yaml. Do not edit: change sounds.yaml and re-run it.",
             "sound_player:"]
    for bus, entries in sounds.items():
        for name in entries:
            more = ", loops: -1" if bus == "music" else ""
            if bus == "voice":                       # a callout turns the music down while it plays
                more = ", ducking: {%s}" % ", ".join("%s: %s" % item for item in DUCK.items())
            lines.append("  play_%s: {%s: {bus: %s%s}}" % (name, name, bus, more))
    music = list(sounds.get("music") or {})
    if music:                                        # music_stop: silence, for the service menu
        lines.append("  music_stop:")
        lines += ["    %s: {action: stop, bus: music}" % name for name in music]
    if "music_attract" in music:                     # attract's own music, when a game or the menu takes over
        lines += ["  attract_music_off:", "    music_attract: {action: stop, bus: music}"]
    path = ROOT / "machines" / game / "config" / "sounds_auto.yaml"
    path.write_text("\n".join(lines) + "\n")
    print("wrote", path)


if __name__ == "__main__":
    main()
