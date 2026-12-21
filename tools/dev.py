"""Boot a game on this PC and open its dev console.

    python tools/dev.py jetsons                the game, its display window and the console in a window of its own
    python tools/dev.py jetsons --no-display   without the display window (the console alone drives it)
    python tools/dev.py jetsons --no-browser   do not open the console's window: go to http://localhost:8052 yourself
    python tools/dev.py jetsons --quiet        no sound from the display
    python tools/dev.py jetsons --base 5150    a second session beside one already running: other ports
    python tools/dev.py jetsons -- -v          anything after -- goes to mpf

The game runs on virtual hardware: its coils move virtual balls, so a ball
launched leaves the shooter lane and a scoop kicks its ball back out. Three
things start and stop together:
  - MPF, the game itself (its log is build/dev/mpf.log);
  - the display, in a window: the keys in machines/<game>/gmc.cfg are the switches;
  - the dev console (tools/devconsole.py), in a window of its own (Edge's app
    window, as the Spike 2 emulator's playfield uses; never your Chrome), with the live
    playfield drawing, a button for every switch, and every event, mode and
    value as the game changes them.
Close the display window or press Ctrl+C here to end it.

A game with an original to play (machines/<game>/stock.yaml) changes over here as it does on the
machine: when the game closes asking for the other one, or for the question of which to play (the
service menu's row, or the held buttons), that one starts in its place, in a window. The console
stays up, and its playfield follows the original game's switches and lamps too.
"""
import os
import subprocess
import sys
import time
import tempfile

from assemble import ROOT, assemble
from run import asked, bring_in, godot

WEB = 8052


def app_window(url, title_size=(1560, 940)):
    """Open the console in a window of its own: Edge's app mode, with a profile kept for this tool alone.

    The same way the Spike 2 emulator opens its playfield. Edge is on every Windows PC, so this never
    lands in the browser someone works in. Returns the process, or None if no Edge was found.
    """
    edge = None
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        path = os.path.join(base or "", "Microsoft", "Edge", "Application", "msedge.exe")
        if os.path.isfile(path):
            edge = path
            break
    if not edge:
        return None
    profile = os.path.join(tempfile.gettempdir(), "pinball-dev-console")
    place = []                              # where the window was last time (the console page says: build/console_window.txt)
    try:
        x, y, wide, tall = (int(v) for v in (ROOT / "build" / "console_window.txt").read_text().split(","))
        if wide >= 400 and tall >= 300:
            title_size = (wide, tall)
            place = ["--window-position=%d,%d" % (x, y)]
    except (OSError, ValueError):
        pass
    # msImplicitSignin: without it Edge signs a new profile in to the Windows account and says so in a pop-up
    return subprocess.Popen([edge, "--app=" + url, "--user-data-dir=" + profile, "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--disable-features=msImplicitSignin",
                             # keep it running at full speed behind the game window: it is watched, not clicked
                             "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                             "--disable-backgrounding-occluded-windows",
                             "--window-size=%d,%d" % title_size] + place,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def free(port):
    """Can this port be listened on now?"""
    import socket
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        probe.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        probe.close()


def main(argv):
    if not argv or argv[0].startswith("-"):
        raise SystemExit(__doc__)
    game, rest = argv[0], argv[1:]
    extra = []
    if "--" in rest:
        extra = rest[rest.index("--") + 1:]
        rest = rest[:rest.index("--")]
    project = ROOT / "machines" / game
    base = int(rest[rest.index("--base") + 1]) if "--base" in rest else 5050
    web, field_port = (WEB, 5052) if base == 5050 else (base + 3002, base + 2)
    if base == 5050:
        out, link = assemble(game), "playfield_view"
    else:                               # its own copy of the game, told where this session's display and console are
        out, link = assemble(game, ROOT / "build" / ("dev-%d" % base)), "playfield_alt"
        (out / "config" / "playfield_alt.yaml").write_text(
            (project / "config" / "playfield_view.yaml").read_text().replace("5050", str(base)).replace("5052", str(field_port)))
    logs = ROOT / "build" / ("dev" if base == 5050 else "dev-%d-logs" % base)      # a second session never writes the first one's logs
    logs.mkdir(parents=True, exist_ok=True)
    # Something else on the game's ports (a test run, a game still closing) makes MPF give up at once, and the
    # display window then just closes. Wait for them, and say so if they stay taken.
    wanted = sorted({base, 5051, field_port, web})           # the display, MPF's own, the playfield view, the console
    for tries in range(40):
        taken = [port for port in wanted if not free(port)]
        if not taken:
            break
        if tries == 0:
            print("waiting for port%s %s: something else is using it" % ("s" if len(taken) > 1 else "", ", ".join(map(str, taken))))
        time.sleep(0.5)
    else:
        raise SystemExit("port%s %s still in use after 20 seconds: close the other game or test run, then start again"
                         % ("s" if len(taken) > 1 else "", ", ".join(map(str, taken))))
    running = []
    override = project / "override.cfg"
    try:
        # with no display window the console answers in the display's place: MPF stops if its display is not there
        stand_in = ["--stand-in", str(base)] if "--no-display" in rest else []
        console = subprocess.Popen([sys.executable, str(ROOT / "tools" / "pfview.py"), game, "--web", str(web),
                                    "--port", str(field_port)] + stand_in,
                                   stdout=open(logs / "console.log", "w"), stderr=subprocess.STDOUT)
        running.append(console)
        import stock
        asked(out)                          # nothing left over from the last time
        which, first = "", True             # '' the new game, 'stock' the original, 'boot' the question
        while True:
            pair = []                       # the display and MPF of the game running now
            if which:                       # the original game or the question: their own small display and config
                stock.write(game, out)
                if "--no-display" not in rest:
                    view = ROOT / "core" / "stockview"
                    bring_in(view)
                    quiet = ["--audio-driver", "Dummy"] if "--quiet" in rest else []
                    pair.append(subprocess.Popen([godot(), "--path", str(view)] + quiet,
                                                 stdout=open(logs / "display.log", "w"), stderr=subprocess.STDOUT))
                stock.view(out, field_port)         # the console's playfield follows this game too
                cmd = [sys.executable, "-m", "mpf", "game", str(out), "-t", "-X", "-c", which + ",stock_view"]
            else:
                if "--no-display" not in rest:
                    if not (project / "addons" / "mpf-gmc").is_dir():
                        raise SystemExit("run tools/setup_gmc.py first")
                    bring_in(project)
                    # a window, not the whole screen, so the console can sit beside it
                    override.write_text("; written by tools/dev.py for one run; safe to delete\n[display]\n"
                                        "window/size/mode=0\nwindow/size/window_width_override=1280\nwindow/size/window_height_override=720\n"
                                        + ('\n[audio]\ndriver/driver="Dummy"\n' if "--quiet" in rest else ""))
                    pair.append(subprocess.Popen([godot(), "--path", str(project)],
                                                 stdout=open(logs / "display.log", "w"), stderr=subprocess.STDOUT))
                    time.sleep(3)           # the display listens before MPF calls it
                cmd = [sys.executable, "-m", "mpf", "game", str(out), "-t", "-X", "-c", "config," + link]
            if first:
                print("dev console: http://localhost:%d    logs: %s" % (web, logs))
                print("Ctrl+C here, or closing the display window, ends it.")
            game_proc = subprocess.Popen(cmd + extra, stdout=open(logs / "mpf.log", "w"), stderr=subprocess.STDOUT)
            pair.append(game_proc)
            running[1:] = pair
            if first and "--no-browser" not in rest:
                time.sleep(1.5)
                if app_window("http://localhost:%d" % web) is None:
                    print("Edge was not found: open http://localhost:%d in a browser" % web)
            first = False
            while all(p.poll() is None for p in running):       # any one ending ends the lot...
                time.sleep(0.5)
            which = asked(out) if game_proc.poll() is not None and console.poll() is None else None
            if which is None:
                break
            if which == "boot" and not stock.card(game, out):
                which = ""
            print("starting %s" % {"": "the new game", "stock": "the original game", "boot": "the question: which game?"}[which])
            for p in pair:                                      # ...unless the game closed asking for another one
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(10)
                    except subprocess.TimeoutExpired:
                        pass
            for _ in range(40):                                 # its ports, before the next one wants them
                if all(free(port) for port in (base, 5051)):
                    break
                time.sleep(0.25)
    except KeyboardInterrupt:
        pass
    finally:
        for p in running:
            if p.poll() is None:
                p.terminate()
        override.unlink(missing_ok=True)
    # the console's Update button: it ended with 75, and the installed copy's starter (tools/install/update.ps1) starts over
    return 75 if running and running[0].poll() == 75 else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
