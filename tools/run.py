"""Assemble a game and run it.

    python tools/run.py jetsons              the game with its display, virtual hardware
    python tools/run.py jetsons --no-display MPF alone (no window)
    python tools/run.py jetsons --real       the FAST boards, not virtual hardware
    python tools/run.py jetsons --headless   the display without a window (for checks)
    python tools/run.py jetsons --fullscreen the display over the whole screen (the machine's own PC)
    python tools/run.py jetsons --stock      straight into the machine's original game (tools/stock.py)
    python tools/run.py jetsons --new        straight into the new game
    python tools/run.py jetsons -- -v        anything after -- goes to mpf

A machine with an original game (machines/<game>/stock.yaml), once that game's file is on the PC,
starts neither game at first. It starts the question (core/pincore/boot.py): which game? The flippers
choose, Start plays, and after ten seconds the one played last starts (build/<game>/data/boot_game
names it). To change over, whatever is running writes 'stock' or 'new' in build/<game>/data/boot_next
and closes, and this starts that game: the question does it, and so do the service menu's row in the
new game. Holding the red button for three seconds in either game, or both flippers between games of the original,
writes 'boot': the question again.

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
    """The Godot program: $GODOT, one on the PATH, or winget's install.

    The installed copies (tools/install/update.ps1 and update.sh) set $GODOT to the build they pinned.
    """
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


def asked(out):
    """What the game that just closed asked for: 'stock', '' (the new game) or 'boot' (the question
    again); None when it asked for nothing."""
    path = out / "data" / "boot_next"
    try:
        which = path.read_text(encoding="utf-8").strip()
        path.unlink()
    except OSError:
        return None
    return which if which in ("stock", "boot") else ""


def choose(out, which):
    """Remember `which` as the game played last: the one the question starts when left alone."""
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "data" / "boot_game").write_text(which, encoding="utf-8")


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    game, rest = argv[0], argv[1:]
    extra = []
    if "--" in rest:
        extra = rest[rest.index("--") + 1:]
        rest = rest[:rest.index("--")]
    out = assemble(game)
    straight = "--stock" in rest or "--new" in rest
    which = "stock" if "--stock" in rest else ""
    if straight:
        choose(out, which)
    asked(out)                          # nothing left over from the last time
    import stock
    which = which if straight or not stock.card(game, out) else "boot"      # the question first
    while True:
        code = play(game, out, rest, extra, which)
        which = asked(out)
        if which is None:               # nobody asked for another game: this is the end
            return code
        if which == "boot" and not stock.card(game, out):
            which = ""                  # one game only: nothing to ask
        out = assemble(game)


def play(game, out, rest, extra, which):
    """`which`: 'stock' the original game, 'boot' the question at power on, '' the new game."""
    import stock
    original = which in ("stock", "boot") and stock.has_stock(game)
    cmd = [sys.executable, "-m", "mpf", "game", str(out), "-t"]
    if "--real" not in rest:
        cmd.append("-X")            # smart virtual: coils move the balls
    display = None
    if original:
        stock.write(game, out)
        cmd += ["-c", which, "-b"]          # its own config, and no MPF display: core/stockview shows it
        project = ROOT / "core" / "stockview"
    else:
        project = ROOT / "machines" / game
    if "--no-display" in rest:
        if not original:
            cmd.append("-b")        # no display to talk to
    else:
        if not original and not (project / "addons" / "mpf-gmc").is_dir():
            raise SystemExit("run tools/setup_gmc.py first")
        bring_in(project)
        show = [godot(), "--path", str(project)]
        if "--headless" in rest:
            show.append("--headless")
        if "--fullscreen" in rest:
            show.append("--fullscreen")
        display = subprocess.Popen(show)
        time.sleep(3)               # the display listens before MPF calls it
    field = None
    if "--playfield" in rest and not original:      # the playfield view, at http://localhost:8052
        field = subprocess.Popen([sys.executable, str(ROOT / "tools" / "pfview.py"), game])
        cmd += ["-c", "config,playfield_view"]
        time.sleep(1)
    game_proc = subprocess.Popen(cmd + extra)
    try:
        while game_proc.poll() is None:
            if display and display.poll() is not None:      # Esc, or the display fell over: the game ends with it
                break
            time.sleep(0.5)
        return game_proc.wait(timeout=5)                    # MPF ends by itself when its display says goodbye
    except subprocess.TimeoutExpired:
        game_proc.terminate()
        return 1
    except KeyboardInterrupt:       # Ctrl+C, or the machine PC stopping its service: MPF got it too
        try:
            return game_proc.wait(timeout=10)               # let it save and close its boards
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            game_proc.terminate()
            return 1
    finally:
        if display and display.poll() is None:
            display.terminate()
        if field and field.poll() is None:
            field.terminate()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
