"""Assemble a game and run it.

    python tools/run.py jetsons              the game with its display, virtual hardware
    python tools/run.py jetsons --no-display MPF alone (no window)
    python tools/run.py jetsons --real       the FAST boards, not virtual hardware
    python tools/run.py jetsons --headless   the display without a window (for checks)
    python tools/run.py jetsons -- -v        anything after -- goes to mpf

With the display up, the keys in machines/<game>/gmc.cfg stand in for the
switches. Esc closes the display, which ends the game.
"""
import glob
import os
import shutil
import subprocess
import sys
import time

from assemble import ROOT, assemble


def godot():
    """The Godot program: $GODOT, one on the PATH, or winget's install."""
    found = os.environ.get("GODOT") or shutil.which("godot") or shutil.which("godot4")
    if not found and os.name == "nt":
        hits = sorted(p for p in glob.glob(os.path.expandvars(
            r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\GodotEngine.GodotEngine*\Godot_v*_win64.exe"))
            if "console" not in p)
        found = hits[-1] if hits else None
    if not found:
        raise SystemExit("Godot not found: install it or set GODOT to its program")
    return found


def bring_in(project):
    """Have Godot bring in new or changed pictures (it does this itself only in its editor)."""
    subprocess.call([godot(), "--headless", "--import", "--path", str(project)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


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
    display = None
    if "--no-display" in rest:
        cmd.append("-b")            # no display to talk to
    else:
        project = ROOT / "machines" / game
        if not (project / "addons" / "mpf-gmc").is_dir():
            raise SystemExit("run tools/setup_gmc.py first")
        bring_in(project)
        show = [godot(), "--path", str(project)]
        if "--headless" in rest:
            show.append("--headless")
        display = subprocess.Popen(show)
        time.sleep(3)               # the display listens before MPF calls it
    field = None
    if "--playfield" in rest:      # the playfield view, at http://localhost:8052
        field = subprocess.Popen([sys.executable, str(ROOT / "tools" / "pfview.py"), game])
        cmd += ["-c", "config,playfield_view"]
        time.sleep(1)
    try:
        return subprocess.call(cmd + extra)
    finally:
        if display and display.poll() is None:
            display.terminate()
        if field and field.poll() is None:
            field.terminate()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
