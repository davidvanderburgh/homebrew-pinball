"""Generate candidate art for a game's display, every piece from one shared style prompt.

    python tools/media/art.py <game> <out folder> [piece ...]

machines/<game>/art.yaml holds the style and each piece's own words. This writes
a jobs file and runs the local image generator on it (the folder in IMAGEGEN,
default ~/Documents/development/imagegen; see its README). Candidates land in
<out folder> as <piece>_<seed>.png. Picking one, cutting it out and putting it
in machines/<game>/art is still done by hand; record the seed you picked in
art.yaml. docs/design/style_guide.md is the guide the prompts follow.
"""
import json
import os
import pathlib
import subprocess
import sys

from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[2]


def prompts(art):
    """{piece: (prompt, size, seeds)} for every prop and backdrop."""
    out = {}
    for name, piece in (art.get("pieces") or {}).items():
        words = [art["style"].strip(), " ".join(piece["subject"].split())]
        if piece.get("screen"):
            words.append(art["screen"].strip())
        words.append("fills the entire picture from edge to edge, no background visible, no text, no characters"
                     if piece.get("whole") else art["prop"].strip())
        out[name] = (", ".join(words), piece["size"], piece["seeds"])
    for name, piece in (art.get("backdrops") or {}).items():
        out[name] = (" ".join(piece["prompt"].split()), piece["size"], piece["seeds"])
    return out


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    game, out, only = argv[0], pathlib.Path(argv[1]).resolve(), argv[2:]
    art = YAML(typ="safe").load((ROOT / "machines" / game / "art.yaml").read_text())
    jobs = [{"name": name, "prompt": prompt, "w": size[0], "h": size[1], "seeds": seeds}
            for name, (prompt, size, seeds) in prompts(art).items() if not only or name in only]
    if not jobs:
        raise SystemExit("no such piece: %s" % " ".join(only))
    out.mkdir(parents=True, exist_ok=True)
    (out / "jobs.json").write_text(json.dumps(jobs, indent=1))
    home = pathlib.Path(os.environ.get("IMAGEGEN") or pathlib.Path.home() / "Documents" / "development" / "imagegen")
    python = home / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    env = dict(os.environ, HF_HUB_OFFLINE="1")
    subprocess.check_call([str(python), "gen.py", str(out / "jobs.json"), str(out)], cwd=home, env=env)
    print("candidates in", out)


if __name__ == "__main__":
    main(sys.argv[1:])
