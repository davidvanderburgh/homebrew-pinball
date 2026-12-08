"""Build a runnable MPF machine folder for one game.

    python tools/assemble.py jetsons            -> build/jetsons
    python tools/assemble.py jetsons D:/image   -> D:/image

The folder is core/ plus machines/<game>/, laid over each other. A file may
live in one of the two only: a game never shadows a core file, so what core
does is the same in every game. MPF writes its own data/ and logs/ folders
into the machine folder; those are kept from one build to the next.
"""
import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEPT = {"data", "logs"}          # MPF's own folders in a machine folder
SKIP = {"__pycache__", ".godot", "addons"}   # the last two are Godot's, not MPF's


def _files(base):
    return {p.relative_to(base): p for p in base.rglob("*")
            if p.is_file() and not SKIP & set(p.parts)}


def games():
    return sorted(p.parent.parent.name
                  for p in (ROOT / "machines").glob("*/config/config.yaml"))


def assemble(game, out=None):
    src = ROOT / "machines" / game
    if not (src / "config" / "config.yaml").is_file():
        raise SystemExit("no game %r (have: %s)" % (game, ", ".join(games())))
    out = Path(out) if out else ROOT / "build" / game
    core, mine = _files(ROOT / "core"), _files(src)
    both = sorted(str(p) for p in set(core) & set(mine))
    if both:
        raise SystemExit("in core/ and machines/%s/ both: %s" % (game, ", ".join(both)))
    want = {**core, **mine}
    out.mkdir(parents=True, exist_ok=True)
    for rel, path in want.items():
        dest = out / rel
        if not dest.is_file() or not filecmp.cmp(path, dest, shallow=True):
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
    for rel, path in _files(out).items():
        if rel not in want and rel.parts[0] not in KEPT:
            path.unlink()
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: assemble.py <game> [out folder]   games: " + ", ".join(games()))
    print(assemble(*sys.argv[1:3]))
