"""Play a script of switch presses on the real display and save pictures of it.

    python tools/shots.py jetsons <script file> <folder for the pictures>

The game runs on virtual hardware with its Godot display, in a window that
is hidden (no window on the desktop, no taskbar button, no console), never
takes the keyboard and plays no sound, so it can run while the PC is in use. It also records the run: playfield.mp4 (tools/pfview.py) and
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


def quiet():
    """Popen arguments that keep a child off the desktop: no console window, and its first window starts hidden."""
    if os.name != "nt":
        return {}
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = 0                                   # SW_HIDE
    return {"creationflags": subprocess.CREATE_NO_WINDOW, "startupinfo": info}


def hide_windows(pid, seconds=12):
    """Hide every window a process opens, as it opens them, and keep them off the taskbar.

    The display still draws while hidden, so pictures and recordings are unaffected. Nothing shows on the
    desktop, nothing takes the keyboard, and no button appears on the taskbar.
    """
    if os.name != "nt":
        return
    import ctypes
    import threading
    from ctypes import wintypes
    user = ctypes.windll.user32
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def sweep():
        def each(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid and user.IsWindowVisible(hwnd):
                style = user.GetWindowLongW(hwnd, -20)                       # GWL_EXSTYLE
                user.SetWindowLongW(hwnd, -20, (style | 0x80) & ~0x40000)    # a tool window: no taskbar button
                user.ShowWindow(hwnd, 0)                                     # SW_HIDE
            return True
        user.EnumWindows(proc(each), 0)

    def watch():
        end = time.time() + seconds
        while time.time() < end:
            sweep()
            time.sleep(0.05)

    threading.Thread(target=watch, daemon=True).start()


SIDE = (5350, 5351, 5352, 8352)         # a run beside a game already going: its display, MPF's own, its playfield view, its console


def beside(project, port):
    """A stand-in for the game's Godot project whose display listens on `port`: the same folders, its own gmc.cfg.

    Godot reads gmc.cfg and override.cfg from the project folder, and the one in use belongs to the game that is
    running. So this is a folder of links to the real one's folders with copies of its few files.
    """
    side = ROOT / "build" / "shots-project" / project.name
    side.mkdir(parents=True, exist_ok=True)
    for item in project.iterdir():
        there = side / item.name
        if item.is_dir():
            if not there.exists():
                subprocess.check_call(["cmd", "/c", "mklink", "/J", str(there), str(item.resolve())], stdout=subprocess.DEVNULL)
        elif item.name != "override.cfg":
            there.write_bytes(item.read_bytes())
    cfg = (side / "gmc.cfg").read_text()
    (side / "gmc.cfg").write_text(cfg.replace("[gmc]\n", "[gmc]\nbcp_port=%d\n" % port, 1))
    return side


def main(game, script, folder):
    project = ROOT / "machines" / game
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    out = assemble(game)
    from dev import free
    link, pf_args = "playfield_view", []
    if not all(free(port) for port in (5050, 5051, 5052)):
        # A game is running here already (someone is playing the dev view). This run must not talk to its display
        # or its console, so it gets a display, a game and a playfield view of its own on other ports.
        if not all(free(port) for port in SIDE):
            raise SystemExit("ports %s are in use too: another test run is going. Nothing was started." % ", ".join(map(str, SIDE)))
        project = beside(project, SIDE[0])
        out = assemble(game, ROOT / "build" / "shots-side")
        (out / "config" / "playfield_side.yaml").write_text(
            (out / "config" / "playfield_view.yaml").read_text().replace("5050", str(SIDE[0])).replace("5052", str(SIDE[2]))
            .replace("bcp:\n", "bcp:\n  servers:\n    url_style: {ip: 127.0.0.1, port: %d, type: mpf.core.bcp.bcp_socket_client.BCPClientSocket}\n" % SIDE[1], 1))
        link, pf_args = "playfield_side", ["--port", str(SIDE[2]), "--web", str(SIDE[3])]
    env = dict(os.environ, PINBALL_SCRIPT=str(Path(script).resolve()), PINBALL_SHOTS=str(folder),
               PINBALL_RECORD=str(folder / "display"))
    bring_in(project)
    override = project / "override.cfg"
    override.write_text(OVERRIDE)
    log = open(folder / "mpf.log", "w")
    try:
        program = godot().replace("_win64.exe", "_win64_console.exe")     # the one that prints
        blind = ["--headless"] if os.environ.get("PINBALL_BLIND") else []    # no window and no graphics card: no pictures
        display = subprocess.Popen([program, "--path", str(project)] + blind, env=env,
                                   stdout=open(folder / "display.log", "w"), stderr=subprocess.STDOUT, **quiet())
        hide_windows(display.pid)
        field = None
        if (project / "playfield.yaml").exists():      # the playfield view records playfield.mp4 beside the pictures
            field = subprocess.Popen([sys.executable, str(ROOT / "tools" / "pfview.py"), game, "--record", str(folder)] + pf_args,
                                     stdout=open(folder / "playfield.log", "w"), stderr=subprocess.STDOUT, **quiet())
        time.sleep(3)
        game_proc = subprocess.Popen(
            [sys.executable, "-m", "mpf", "game", str(out), "-t", "-X", "-v"] + (["-c", "config," + link] if field else []),
            stdout=log, stderr=subprocess.STDOUT, **quiet())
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
            if not os.environ.get("PINBALL_KEEP_FRAMES"):          # full-size frames are big: the clip has them now
                for frame in (folder / "display").glob("*.jpg"):
                    frame.unlink()
        except SystemExit as why:
            print(why)
    made = sorted(p.name for p in folder.glob("*.png"))
    print("\n".join(made) if made else "no pictures were made")
    return 0 if made else 1


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    sys.exit(main(*sys.argv[1:]))
