"""Play a script of switch presses on the real display and save pictures of it.

    python tools/shots.py jetsons <script file> <folder for the pictures>

The game runs on virtual hardware with its Godot display, in a window that
is kept off the screen, never takes the keyboard and plays no sound, so it can
run while the PC is in use. It also records the run: playfield.mp4 (tools/pfview.py) and
game.mp4, the playfield and the display side by side (tools/clip.py). The script's steps are in core/addons/pincore/director.gd.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

from assemble import ROOT, assemble
from run import bring_in, godot

OVERRIDE = """; written by tools/shots.py for one run; safe to delete
[display]
window/size/no_focus=true
window/size/borderless=true
window/size/initial_position_type=0
window/size/initial_position=Vector2i(-4000, -4000)
window/size/window_width_override=1920
window/size/window_height_override=1080

[audio]
driver/driver="Dummy"
"""


def main(game, script, folder):
    project = ROOT / "machines" / game
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    out = assemble(game)
    env = dict(os.environ, PINBALL_SCRIPT=str(Path(script).resolve()), PINBALL_SHOTS=str(folder),
               PINBALL_RECORD=str(folder / "display"))
    bring_in(project)
    override = project / "override.cfg"
    override.write_text(OVERRIDE)
    log = open(folder / "mpf.log", "w")
    try:
        program = godot().replace("_win64.exe", "_win64_console.exe")     # the one that prints
        display = subprocess.Popen([program, "--path", str(project)], env=env,
                                   stdout=open(folder / "display.log", "w"), stderr=subprocess.STDOUT)
        field = None
        if (project / "playfield.yaml").exists():      # the playfield view records playfield.mp4 beside the pictures
            field = subprocess.Popen([sys.executable, str(ROOT / "tools" / "pfview.py"), game, "--record", str(folder)],
                                     stdout=open(folder / "playfield.log", "w"), stderr=subprocess.STDOUT)
        time.sleep(3)
        game_proc = subprocess.Popen(
            [sys.executable, "-m", "mpf", "game", str(out), "-t", "-X", "-v"] + (["-c", "config,playfield_view"] if field else []),
            stdout=log, stderr=subprocess.STDOUT)
        try:
            display.wait(timeout=300)
        finally:
            if display.poll() is None:
                display.kill()
            time.sleep(1)
            if game_proc.poll() is None:
                game_proc.kill()
            if field:
                try:
                    field.wait(timeout=60)           # it joins its frames into the clip once the game has gone
                except subprocess.TimeoutExpired:
                    field.kill()
    finally:
        override.unlink(missing_ok=True)
        log.close()
    if (folder / "pf").is_dir() and (folder / "display").is_dir():     # both were recorded: one clip of the two
        import clip
        try:
            clip.main(folder)
        except SystemExit as why:
            print(why)
    made = sorted(p.name for p in folder.glob("*.png"))
    print("\n".join(made) if made else "no pictures were made")
    return 0 if made else 1


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    sys.exit(main(*sys.argv[1:]))
