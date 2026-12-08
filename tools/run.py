"""Assemble a game and run it in MPF.

    python tools/run.py jetsons            virtual hardware (no boards needed)
    python tools/run.py jetsons --real     the FAST boards
    python tools/run.py jetsons -- -v      anything after -- goes to mpf
"""
import subprocess
import sys

from assemble import assemble


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    game, rest = argv[0], argv[1:]
    extra = []
    if "--" in rest:
        extra = rest[rest.index("--") + 1:]
        rest = rest[:rest.index("--")]
    out = assemble(game)
    cmd = [sys.executable, "-m", "mpf", "game", str(out), "-t"]
    if "--real" not in rest:
        cmd.append("-X")            # smart virtual: coils move the balls
    return subprocess.call(cmd + extra)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
