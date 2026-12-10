"""The dev console: play a game on a desk PC and watch everything it does.

tools/pfview.py serves it (http://localhost:8052) and tools/dev.py starts the lot:

    python tools/dev.py jetsons

The page is the Spike 2 emulator's virtual playfield window, laid out and
worked the same way, so the habits carry over:
  - the playfield, with a switch closed by clicking it (held while the mouse is);
  - the side panel: BALLS first (where the balls are, the trough's dots, and
    Plunge / Drain / Reset balls), the coin door, then KEYBOARD, the list of
    keys with a green dot beside each switch that is made;
  - the same keys (machines/<game>/gmc.cfg, shared with the display window).
Beside that, what the emulator's window has no need of: every MPF event as it
is posted, the modes running, the current player's values and the machine's,
and a box to post any event by name.

Nothing here is in the game: it listens on MPF's display link (BCP) and closes
switches through it, exactly as the display does.

PLUNGE on this page presses the game's launch button while a ball is in the
shooter lane: on the emulator Plunge moves the ball out of the lane, and here
the game's own autolauncher does that when its button is pressed.
"""
import collections
import configparser
import json
import os
import pathlib
import subprocess
import threading
import time
import urllib.request

from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[1]
KEPT = 3000                     # log lines kept for the page
#: the cabinet's switches, in the order the emulator's key panel lists them; the rest are PLAYFIELD
CABINET = ("service", "start", "coin", "launch", "tilt", "door")
SHOWN = {"LEFT": "Left", "RIGHT": "Right", "UP": "Up", "DOWN": "Down", "SPACE": "Space", "ENTER": "Enter",
         "BACKSPACE": "Bksp", "ESCAPE": "Esc", "MINUS": "-", "EQUAL": "=", "SEMICOLON": ";", "COMMA": ",", "PERIOD": ".", "SLASH": "/", "APOSTROPHE": "'"}


class Log:
    """What the game has said, for the page: events, switches, modes and values, newest last."""

    def __init__(self):
        self.lines = collections.deque(maxlen=KEPT)
        self.notes = collections.deque(maxlen=3)        # what the BALLS buttons last said
        self.count = 0
        self.began = time.monotonic()
        self.modes = []             # [name, priority], as MPF last listed them
        self.players = {}           # player number: {name: value}
        self.player = 1
        self.machine = {}
        self.send = None            # set while the game is connected: send(command, **params)
        self.stop = False           # the page's Stop button was pressed
        self.update = False         # ... its Update button: end, and the installed copy's starter updates and starts again
        self.newer = None           # {"label", "why"} once GitHub has a newer game or newer clips than this installed copy
        if os.environ.get("PINBALL_UPDATER") == "1":
            threading.Thread(target=_watch, args=(self,), daemon=True).start()

    def add(self, kind, name, detail=""):
        self.count += 1
        self.lines.append([self.count, round(time.monotonic() - self.began, 2), kind, name, detail])

    def since(self, n):
        return [line for line in self.lines if line[0] > n]


def short(value, most=160):
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return text if len(text) <= most else text[:most - 1] + "…"


def heard(log, command, params):
    """One message from MPF: keep what the page shows. Returns True if it was one of ours."""
    if command == "monitored_event":
        name = params.get("event_name", "")
        args = params.get("args") or params.get("event_kwargs") or {}
        if isinstance(args, dict):
            args = {k: v for k, v in args.items() if k not in ("priority",)}
        log.add("event", name, short(args) if args else "")
    elif command == "mode_list":
        log.modes = params.get("running_modes") or []
    elif command == "mode_start":
        log.add("mode", params.get("name", ""), "started, priority %s" % params.get("priority", ""))
    elif command == "mode_stop":
        log.add("mode", params.get("name", ""), "stopped")
    elif command == "player_variable":
        number = int(params.get("player_num", 1) or 1)
        log.players.setdefault(number, {})[params.get("name", "")] = params.get("value")
        log.add("player", "P%d %s" % (number, params.get("name", "")), short(params.get("value")))
    elif command == "player_turn_start":
        log.player = int(params.get("player_num", 1) or 1)
    elif command == "machine_variable":
        log.machine[params.get("name", "")] = params.get("value")
        log.add("machine", params.get("name", ""), short(params.get("value")))
    else:
        return False
    return True


def keys(game):
    """The display's keys, so this page uses the same ones: {key: [switch, held]}."""
    parser = configparser.ConfigParser()
    parser.optionxform = str
    path = ROOT / "machines" / game / "gmc.cfg"
    out = {}
    if path.exists():
        parser.read(path, encoding="utf-8")
        if parser.has_section("keyboard"):
            for key, value in parser.items("keyboard"):
                try:
                    spec = json.loads(value)
                except ValueError:
                    continue
                if len(spec) >= 2 and spec[0] == "switch":
                    out[key] = [spec[1], len(spec) > 2 and spec[2] == "active"]
    return out


def labels(game):
    """Each switch's own name, from the game's device list."""
    path = ROOT / "machines" / game / "config" / "devices.yaml"
    try:
        switches = YAML(typ="safe").load(path.read_text(encoding="utf-8")).get("switches") or {}
    except (OSError, AttributeError):
        return {}
    return {name: (spec or {}).get("label") or name for name, spec in switches.items()}


def starts(game):
    """What the Modes tab can start with one press: [[group, [[label, mode], ...]], ...], from the game's base mode."""
    path = ROOT / "machines" / game / "modes" / "base" / "config" / "base.yaml"
    try:
        settings = YAML(typ="safe").load(path.read_text(encoding="utf-8")).get("mode_settings") or {}
    except (OSError, AttributeError):
        return []
    name = lambda mode: mode.replace("_", " ").title()
    groups = [["Episodes", [["%s: %s" % (e["who"].title(), name(m)), m] for e in settings.get("episodes") or [] for m in e["modes"]]],
              ["Multiballs", [[name(w["mode"]), w["mode"]] for w in settings.get("wizards") or []]]]
    games = ((settings.get("mystery") or {}).get("video") or {}).get("games") or []
    if games:
        groups.append(["Video modes", [[g["name"].title(), "video:" + g["id"]] for g in games]])
    awards = (settings.get("mystery") or {}).get("awards") or []
    if awards:
        groups.append(["Mystery awards", [[a["name"].title(), "mystery:%d" % n] for n, a in enumerate(awards)]])
    return [g for g in groups if g[1]]


def _kind(field, name):
    """How the page treats a switch: its `by` on the drawing, or cabinet."""
    spot = (field.map.get("switches") or {}).get(name)
    return spot.get("by", "") if spot else "cabinet"


def layout(field, game):
    """What the page needs once: the key panel's rows, every drawn switch, and the trough."""
    names, board = labels(game), keys(game)
    drawn = field.map.get("switches") or {}
    rows, seen = [], set()
    for key, (name, held) in board.items():
        if name in seen:                              # a second key for one switch: Enter / KP Ent
            next(r for r in rows if r["name"] == name)["keys"] += "/" + SHOWN.get(key, key)
            continue
        seen.add(name)
        spot = drawn.get(name) or {}
        cabinet = name not in drawn and any(word in name for word in CABINET)
        rows.append({"name": name, "keys": SHOWN.get(key, key), "code": key, "label": names.get(name, name),
                     "cabinet": cabinet, "stays": bool(held), "by": spot.get("by", "cabinet")})
    order = {word: n for n, word in enumerate(CABINET)}
    rows.sort(key=lambda r: (0, min((n for word, n in order.items() if word in r["name"]), default=9)) if r["cabinet"] else (1, 0))
    switches = [{"name": name, "at": spot["at"], "by": spot.get("by", ""), "holds": bool(spot.get("holds")),
                 "label": names.get(name, name), "keys": next((r["keys"] for r in rows if r["name"] == name), "")}
                for name, spot in drawn.items()]
    trough = [name for name, spot in drawn.items() if spot.get("by") == "drain"]
    door = next((r for r in rows if "door" in r["name"]), None)
    return {"game": game, "title": "The %s: virtual playfield" % game.title(), "rows": rows, "switches": switches,
            "trough": list(range(1, len(trough) + 1)), "door": door["keys"] if door else "",
            "door_switch": door["name"] if door else "", "keys": board,
            "coils": [{"name": name, "at": spot["at"], "label": field.coil_names.get(name, name)}
                      for name, spot in (field.map.get("coils") or {}).items()],
            "starts": starts(game), "version": version()}


def balls(field):
    """Where the balls are, from the switches: (the trough's flags, in the lane, held, in play)."""
    drawn = field.map.get("switches") or {}
    on = field.switches
    flags = [bool(on.get(name, 0)) for name, spot in drawn.items() if spot.get("by") == "drain"]
    lane = sum(1 for name, spot in drawn.items() if spot.get("by") == "lane" and on.get(name, 0))
    held = sum(1 for name, spot in drawn.items() if spot.get("holds") and on.get(name, 0))
    return flags, lane, held, max(0, len(flags) - sum(flags) - lane - held)


_image = {"at": 0.0, "status": None}


def image_status():
    """Where the machine PC's disk image stands (tools/image.py), looked up every two seconds at most.

    None on an installed copy and off Windows: the image is built from a checkout, on the PC that has WSL.
    """
    if os.environ.get("PINBALL_UPDATER") == "1" or os.name != "nt":
        return None
    if time.time() - _image["at"] > 2:
        import image
        _image.update(at=time.time(), status=image.status())
    return _image["status"]


def state(field, since):
    log = field.log
    flags, lane, held, in_play = balls(field)
    line = "balls %d/%d trough" % (sum(flags), len(flags)) + ("   lane %d" % lane if lane else "") + "   in play %d" % in_play
    if held:
        line += "   held %d" % held
    return {"lines": log.since(since), "count": log.count, "modes": log.modes, "player": log.player,
            "values": log.players.get(log.player, {}), "machine": log.machine,
            "on": sorted(name for name, on in field.switches.items() if on), "note": field.note,
            "connected": log.send is not None, "ball": line if log.send else "balls -   waiting for the game",
            "dots": flags, "drain": in_play > 0, "notes": list(log.notes), "update": log.newer,
            "image": image_status()}


def version():
    """What is running, short: an installed copy's commit (tools/install/update.ps1 says), or this checkout's."""
    sha = os.environ.get("PINBALL_VERSION", "")
    if not sha:
        try:
            sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=pathlib.Path(__file__).parent, capture_output=True, text=True,
                                 timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            sha = ""
    return sha[:7]


def _ask(url, key=""):
    head = {"User-Agent": "pinball-dev-console", "Accept": "application/vnd.github+json"}
    if key:
        head["Authorization"] = "Bearer " + key
    with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=10) as reply:
        return json.loads(reply.read().decode("utf-8"))


def _watch(log, every=300):
    """In an installed copy: ask GitHub now and then whether the game or its clips and sounds have moved on.

    The page shows its Update button only while log.newer says so. Any failure (no network, no key) is
    simply no news. The private media repo is read with the key the starter saved.
    """
    have = os.environ.get("PINBALL_VERSION", "")
    repo, media = os.environ.get("PINBALL_REPO", ""), os.environ.get("PINBALL_MEDIA", "")
    state = pathlib.Path(os.environ.get("PINBALL_STATE", "."))
    while True:
        label = why = ""
        try:
            latest = _ask("https://api.github.com/repos/%s/commits/main" % repo)
            if repo and have and latest["sha"] != have:
                label = "Update to " + latest["sha"][:7]
                why = "Newer game: " + latest["commit"]["message"].splitlines()[0]
        except Exception:               # noqa: no news
            pass
        try:
            key = (state / "media-key").read_text().strip()
            mine = (state / "media-tree").read_text().strip() if (state / "media-tree").is_file() else ""
            if media and key and _ask("https://api.github.com/repos/%s/git/trees/main" % media, key)["sha"] != mine:
                label = label or "Update clips and sounds"
                why = (why + ". " if why else "") + "New clips or sounds"
        except Exception:               # noqa: no news
            pass
        log.newer = {"label": label, "why": why + ". Closes the game, downloads it and starts again."} if label else None
        time.sleep(every)


def _launch(field, game_keys):
    """The switch that launches a ball: the one on the Space bar, as the emulator's Action button is."""
    return (game_keys.get("SPACE") or [""])[0] or next((n for n in field.switches if "launch" in n), "")


RIP_GAP, RIP_SLOW, RIP_STOP = 0.05, 1.18, 0.42      # seconds a turn at full speed; how much longer each turn is once let go; the last turn


def _rip(field, name):
    """One turn of a spinner the console is spinning, and the next one booked.

    Held, it turns at full speed. Let go, each turn takes a little longer than the last until it stops,
    as a real spinner winds down.
    """
    spin, log = field.ripping.get(name), field.log
    if not spin or log.send is None:
        field.ripping.pop(name, None)
        return
    gap = spin["gap"]
    log.send("switch", name=name, state=1)
    field.loop.call_later(gap / 2, lambda: log.send and log.send("switch", name=name, state=0))
    if not spin["held"]:
        spin["gap"] = gap * RIP_SLOW
        if spin["gap"] > RIP_STOP:
            field.loop.call_later(gap, field.ripping.pop, name, None)
            return
    field.loop.call_later(gap, _rip, field, name)


def act(field, what, query):
    """Something the page asked for. Returns a short answer."""
    log = field.log
    if what == "stop":
        log.stop = True
        return {"ok": True}
    if what == "update":
        log.update = log.stop = True
        return {"ok": True}
    if what == "place":                     # where the console's own window is, for tools/dev.py to open it there next time
        parts = (query.get("name") or [""])[0].split(",")
        if len(parts) == 4 and all(p.lstrip("-").isdigit() for p in parts):
            (ROOT / "build").mkdir(exist_ok=True)
            (ROOT / "build" / "console_window.txt").write_text(",".join(parts))
        return {"ok": True}
    if what == "image":                     # the machine PC's disk image: build a new one, or update the last
        import image
        image.start((query.get("name") or [""])[0])
        _image["at"] = 0.0
        return {"ok": True}
    if log.send is None:
        log.notes.append("the game is not connected yet")
        return {"ok": False, "why": "the game is not connected"}
    name = (query.get("name") or [""])[0]
    drawn = field.map.get("switches") or {}

    def tap(switch):
        log.send("switch", name=switch, state=1)
        field.loop.call_later(0.12, lambda: log.send and log.send("switch", name=switch, state=0))

    if what == "switch":
        how = (query.get("state") or ["hit"])[0]
        if how == "hit":
            tap(name)
        else:
            log.send("switch", name=name, state=1 if how == "on" else 0)
    elif what == "event":
        log.send("trigger", name=name)
        log.add("sent", name, "posted from the console")
    elif what == "ball":
        flags, lane, held, in_play = balls(field)
        if name == "plunge":
            launch = _launch(field, keys(field.game))
            if not lane:
                log.notes.append("no ball in the shooter lane - nothing to plunge")
            elif not launch:
                log.notes.append("this game has no launch button on the Space bar")
            else:
                tap(launch)
                log.notes.append("launch button pressed (ball launched)")
        elif name == "drain":
            empty = [n for n, spot in drawn.items() if spot.get("by") == "drain" and not field.switches.get(n, 0)]
            if not in_play or not empty:
                log.notes.append("no ball in play - nothing to drain")
            else:
                log.send("switch", name=empty[0], state=1)
                log.notes.append("ball drained to the trough")
        elif name == "reset":
            for n, spot in drawn.items():
                if spot.get("by") == "drain":
                    log.send("switch", name=n, state=1)
                elif spot.get("by") == "lane" or spot.get("holds"):
                    log.send("switch", name=n, state=0)
            log.notes.append("every ball back in the trough")
    elif what == "rip":                     # right button held on a spinner: spin it; let go and it winds down
        if (query.get("state") or ["on"])[0] == "on":
            spinning = name in field.ripping
            field.ripping[name] = {"held": True, "gap": RIP_GAP}
            if not spinning:
                _rip(field, name)
        elif name in field.ripping:
            field.ripping[name]["held"] = False
    elif what == "volume":                  # the display plays at this level (core/addons/pincore/sound.gd), kept over a restart
        level = max(0, min(100, int(float(name or 100))))
        log.send("set_machine_var", name="master_volume", value=level / 100.0, persist=True)
    elif what == "mute":
        log.send("set_machine_var", name="pincore_mute", value=1 if name == "1" else 0, persist=True)
    elif what == "start":                   # a Start button on the Modes tab: pincore.devtools does it
        log.send("trigger", name="dev_start", mode=name)
        log.add("sent", name, "started from the console")
    elif what == "coil":                    # a click on its square: pincore.devtools pulses it
        if name in field.coil_names:
            log.send("trigger", name="dev_coil_pulse", coil=name)
            field.fired[name] = time.monotonic()
            log.add("sent", name, "coil fired from the console")
    elif what == "door":
        door = (query.get("name") or [""])[0]
        if door:
            log.send("switch", name=door, state=0 if field.switches.get(door, 0) else 1)
    else:
        return {"ok": False, "why": "unknown"}
    return {"ok": True}


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>virtual playfield</title>
<link rel="icon" href="/favicon.ico">
<style>
/* The virtual playfield's page, in Pinball Asset Decryptor's own design, as the Spike 2 emulator's window:
   the app's dark tokens, IBM Plex, one amber accent; blue keys, green made-dots, white for a key held. */
@font-face { font-family: "IBM Plex Sans"; font-weight: 400; font-display: swap; src: local("IBM Plex Sans"), url(/fonts/ibm-plex-sans-latin-400-normal.woff2) format("woff2"); }
@font-face { font-family: "IBM Plex Sans"; font-weight: 600; font-display: swap; src: local("IBM Plex Sans SemiBold"), url(/fonts/ibm-plex-sans-latin-600-normal.woff2) format("woff2"); }
@font-face { font-family: "IBM Plex Sans Condensed"; font-weight: 600; font-display: swap; src: local("IBM Plex Sans Condensed SemiBold"), url(/fonts/ibm-plex-sans-condensed-latin-600-normal.woff2) format("woff2"); }
@font-face { font-family: "IBM Plex Mono"; font-weight: 400; font-display: swap; src: local("IBM Plex Mono"), url(/fonts/ibm-plex-mono-latin-400-normal.woff2) format("woff2"); }
@font-face { font-family: "IBM Plex Mono"; font-weight: 500; font-display: swap; src: local("IBM Plex Mono Medium"), url(/fonts/ibm-plex-mono-latin-500-normal.woff2) format("woff2"); }
:root {
  color-scheme: dark;
  --bg: #15171a; --bg-2: #1b1e22; --panel: #22262b; --panel-2: #2a2f35; --panel-3: #323841;
  --line: #333940; --line-2: #414951; --ink: #e9eae7; --ink-2: #b7bbb9; --ink-3: #8b9196;
  --accent: #e8a33d; --accent-ink: #1b1d1f; --accent-soft: rgba(232,163,61,.14);
  --ok: #6fc07a; --warn: #e0b34a; --err: #f0705f; --info: #7fb0e6; --key: #7ecbff; --field: #101010;
  --mono: "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace;
  --sans: "IBM Plex Sans", system-ui, "Segoe UI", sans-serif;
  --cond: "IBM Plex Sans Condensed", "IBM Plex Sans", system-ui, sans-serif;
  --rig-c: #8b9196;
}
* { box-sizing: border-box; }
html, body { margin: 0; height: 100%; background: var(--bg); color: var(--ink); }
[hidden] { display: none !important; }      /* a hidden button stays hidden: .btn's own display would show it */
body { font-family: var(--sans); font-size: 13px; line-height: 1.4; overflow: hidden; -webkit-font-smoothing: antialiased; user-select: none; }
#app { height: 100%; display: flex; flex-direction: column; position: relative; border-top: 4px solid var(--rig-c); }
button { font: inherit; color: inherit; }
::-webkit-scrollbar { width: 11px; height: 11px; }
::-webkit-scrollbar-thumb { background: var(--line-2); border-radius: 8px; border: 3px solid transparent; background-clip: padding-box; }
::-webkit-scrollbar-track { background: transparent; }
.mono { font-family: var(--mono); }
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; height: 28px; padding: 0 12px; border-radius: 6px; border: 1px solid var(--line-2); background: var(--panel-2); color: var(--ink); font-family: var(--cond); font-weight: 600; font-size: 13px; letter-spacing: .01em; cursor: pointer; white-space: nowrap; }
.btn:hover:not(:disabled) { background: var(--panel-3); border-color: var(--ink-3); }
.btn:active:not(:disabled) { transform: translateY(1px); }
.btn:disabled { opacity: .45; cursor: default; }
.btn.primary { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
.btn.sm { height: 24px; padding: 0 9px; font-size: 12px; }
.btn.danger { color: var(--err); border-color: var(--err); background: transparent; }
.btn.danger:hover:not(:disabled) { background: rgba(240,112,95,.14); border-color: var(--err); }
input.sel { height: 28px; border-radius: 6px; border: 1px solid var(--line-2); background: var(--panel); color: var(--ink); font: 12.5px var(--mono); padding: 0 8px; user-select: text; }
.pf-rig { flex: 0 0 auto; display: inline-flex; align-items: center; gap: 6px; height: 22px; padding: 0 9px; border-radius: 11px; background: var(--rig-c); color: #111; font: 600 12px var(--cond); letter-spacing: .02em; white-space: nowrap; }

/* frame */
.pf-head { flex: 0 0 auto; display: flex; align-items: center; gap: 12px; min-height: 34px; padding: 3px 10px 3px 12px; border-bottom: 1px solid var(--line); background: var(--bg-2); }
.pf-head .name { font: 600 14px var(--cond); letter-spacing: .04em; text-transform: uppercase; } .pf-head .txt { font: 12px var(--mono); color: var(--ink-2); } .pf-head .sp { flex: 1 1 0; }
.pf-body { flex: 1 1 auto; display: flex; min-height: 0; }
.pf-main { flex: 0 0 auto; min-width: 0; display: flex; flex-direction: column; min-height: 0; background: var(--bg); }
.pf-status { flex: 0 0 auto; display: flex; align-items: center; gap: 10px; min-height: 36px; padding: 4px 10px 4px 12px; border-top: 1px solid var(--line); background: var(--bg-2); }
.pf-status > * { flex-shrink: 0; }
.pf-status .sp { flex: 1 1 0; }
.pf-status .volgrp { display: inline-flex; align-items: center; gap: 6px; }
.pf-status .lab { font-size: 12px; color: var(--ink-2); }
.pf-status .vol { width: 96px; accent-color: var(--accent); }
.pf-status .pct { width: 34px; font-size: 11px; color: var(--ink-2); text-align: right; }
.pf-status .mute { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; color: var(--ink-2); cursor: pointer; }
.pf-status .mute input { accent-color: var(--accent); margin: 0; }
.pf-status .txt { font: 12px var(--mono); color: var(--ink-2); white-space: pre; }
.pf-stagewrap { flex: 1 1 auto; min-height: 0; display: flex; align-items: center; justify-content: center; overflow: hidden; position: relative; padding: 8px; }
.pf-stage { position: relative; height: 100%; flex: 0 0 auto; background: var(--field); border-radius: 4px; box-shadow: 0 0 0 1px var(--line), 0 10px 30px rgba(0,0,0,.4); overflow: hidden; }
.pf-stage canvas { height: 100%; display: block; }
.pf-trough { display: inline-flex; align-items: center; gap: 8px; padding: 5px 8px 3px; background: rgba(16,16,16,.92); border: 1px solid #3a3a3a; border-radius: 6px; }
.pf-trough .balls { display: flex; gap: 3px; }
.pf-trough .cell { display: flex; flex-direction: column; align-items: center; gap: 1px; padding: 0 2px; cursor: default; }
.pf-trough .ball { width: 14px; height: 14px; border-radius: 50%; border: 1px solid #555; }
.pf-trough .ball.on { background: #d8d8d8; border-color: #fff; }
.pf-trough .n { font: 9px var(--mono); color: #8a8a8a; }
.pf-trough .cap { font: 11px var(--mono); color: #ddd; white-space: nowrap; }

/* the key panel */
.pf-panel { flex: 0 0 330px; width: 330px; overflow-y: auto; border-left: 1px solid var(--line); background: var(--bg-2); padding: 12px 12px 16px; display: flex; flex-direction: column; gap: 14px; }
.kp-sec { display: flex; flex-direction: column; gap: 4px; }
.kp-head { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.kp-head .h { font: 600 12.5px var(--mono); color: var(--key); letter-spacing: .04em; }
.kp-head .s { font-size: 11px; color: var(--ink-3); }
.kp-group { font: 600 10.5px var(--mono); color: #8a8a8a; margin: 6px 0 1px; letter-spacing: .06em; }
.kp-row { display: grid; grid-template-columns: 8px auto 1fr auto; align-items: center; gap: 8px; height: 19px; padding: 0 6px; border-radius: 4px; font: 12px var(--mono); }
.kp-row .d { width: 6px; height: 6px; border-radius: 50%; }
.kp-row .d.on { background: #00c853; }
.kp-row .k { font-weight: 500; color: var(--key); text-align: right; min-width: 42px; }
.kp-row .l { color: #d8d8d8; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.kp-row .x { color: #666; }
.kp-row.click { cursor: pointer; }
.kp-row.click:hover { background: rgba(255,255,255,.06); }
.kp-row.hit { background: #e8e8e8; }
.kp-row.hit .k, .kp-row.hit .l, .kp-row.hit .x { color: #000; }
.kp-hint { font-size: 11px; color: var(--ink-3); }
.kp-door { display: flex; align-items: center; gap: 10px; height: 30px; padding: 0 10px; border-radius: 6px; border: 1px solid #2e7d32; background: #1a2e1a; cursor: pointer; font: 12px var(--mono); }
.kp-door .k { color: var(--key); font-weight: 500; }
.kp-door .t { flex: 1; text-align: center; color: #d8d8d8; }
.kp-door.open { background: #33270f; border-color: #c07000; }
.kp-svc { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; margin-top: 4px; }
.kp-svc .b { display: flex; flex-direction: column; align-items: center; gap: 2px; cursor: pointer; }
.kp-svc .o { width: 32px; height: 32px; border-radius: 50%; border: 3px solid; display: flex; align-items: center; justify-content: center; font: 600 13px var(--mono); color: #fff; }
.kp-svc .b.down .o { border-width: 5px; }
.kp-svc .o.made { border-color: #ffd400 !important; }
.kp-svc .cap { font: 10.5px var(--mono); }
.kp-svc .ks { font: 10.5px var(--mono); color: var(--key); }
.starts { display: flex; flex-wrap: wrap; gap: 6px; margin: 4px 0 10px; }
.kp-ball { font: 12.5px var(--mono); color: #e8e8ea; }
.kp-btns { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
.kp-btns .btn { background: #33507a; border-color: #456ba1; color: #eaf2ff; }
.kp-btns .btn:hover:not(:disabled) { background: #456ba1; }
.kp-btns .btn:disabled { background: #2a2e35; border-color: #2a2e35; color: #6b7280; opacity: 1; }
.kp-note { font: 11px/1.45 var(--mono); color: #8a93a2; min-height: calc(3 * 1.45em); }
.kp-note .m { display: block; }
.pf-tip { position: fixed; z-index: 50; pointer-events: none; background: var(--panel); color: var(--ink); border: 1px solid var(--line-2); border-radius: 6px; padding: 6px 9px; font: 11.5px/1.45 var(--mono); white-space: pre; box-shadow: 0 8px 22px rgba(0,0,0,.45); max-width: 440px; }

/* what the emulator's window has no need of: the game's events and values */
.pf-log { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; border-left: 1px solid var(--line); background: var(--bg); user-select: text; }
.tabs { flex: 0 0 auto; display: flex; gap: 2px; padding: 8px 10px 0; border-bottom: 1px solid var(--line); background: var(--bg-2); }
.tab { height: 28px; padding: 0 14px; border: 1px solid transparent; border-bottom: 0; border-radius: 6px 6px 0 0; background: transparent; color: var(--ink-3); font: 600 13px var(--cond); cursor: pointer; }
.tab:hover { color: var(--ink); } .tab.on { color: var(--ink); background: var(--bg); border-color: var(--line); margin-bottom: -1px; }
.bar { flex: 0 0 auto; display: flex; align-items: center; gap: 10px; padding: 7px 10px; flex-wrap: wrap; }
.bar .sp { flex: 1 1 0; } .bar label { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; color: var(--ink-2); cursor: pointer; } .bar label input { accent-color: var(--accent); margin: 0; }
.pane { flex: 1 1 auto; overflow: auto; padding: 0 10px 10px; display: none; font: 12px/1.5 var(--mono); }
.pane.on { display: block; }
.line { white-space: nowrap; } .line .t { color: var(--ink-3); } .line .k { display: inline-block; width: 62px; }
.event .k { color: var(--info); } .switch .k { color: var(--key); } .mode .k { color: var(--accent); } .player .k { color: #c08cf0; } .machine .k { color: #6fcf8a; } .sent .k { color: var(--ok); }
.line .d { color: var(--ink-3); }
table { border-collapse: collapse; width: 100%; } td { padding: 2px 10px 2px 0; vertical-align: top; border-bottom: 1px solid var(--bg-2); color: var(--ink-2); }
td.v { color: var(--ink); word-break: break-all; } tr.fresh td { background: var(--accent-soft); }
</style></head><body>
<div id="app">
 <div class="pf-head">
  <span class="name" id="name">dev console</span>
  <span class="txt" id="version"></span>
  <span class="sp"></span>
  <span id="imgbox" hidden style="display:flex;align-items:center;gap:8px">
   <span class="txt" id="imgtxt"></span>
   <button class="btn sm" id="imgupd" title="Puts the newest game, clips and sounds from GitHub into the last image. A minute or two.">Update image</button>
   <button class="btn sm" id="imgnew" title="Builds a new image from scratch. About five minutes.">Rebuild image</button>
  </span>
  <button class="btn sm primary" id="update" hidden>Update</button>
 </div>
 <div class="pf-body">
  <div class="pf-main">
   <div class="pf-stagewrap"><div class="pf-stage"><canvas id="pf" width="540" height="1080"></canvas></div></div>
   <div class="pf-status">
    <span class="pf-rig" id="rig">waiting for the game</span>
    <span class="txt" id="note"></span>
    <span class="sp"></span>
    <span class="volgrp" title="How loud the game's display plays. Kept for next time."><span class="lab">Volume</span><input class="vol" id="vol" type="range" min="0" max="100" step="1" value="100"><span class="pct" id="pct">100%</span>
     <label class="mute"><input type="checkbox" id="mute"><span>Mute</span></label></span>
    <button class="btn sm danger" id="stop" title="End the game, the display and this window">Stop</button>
   </div>
  </div>
  <aside class="pf-panel" id="panel"></aside>
  <div class="pf-log">
   <div class="tabs" id="tabs"></div>
   <div class="bar">
    <input class="sel" type="text" id="filter" placeholder="show only lines with…" size="22">
    <label><input type="checkbox" id="quiet" checked>hide timer and switch chatter</label>
    <label><input type="checkbox" id="follow" checked>follow</label>
    <button class="btn sm" id="clear">Clear</button>
    <span class="sp"></span>
    <input class="sel" type="text" id="post" placeholder="post an event by name" size="22"><button class="btn sm primary" id="send">Post</button>
   </div>
   <div class="pane on" id="log"></div>
   <div class="pane" id="modes"><div id="starts"></div><div class="kp-group">RUNNING NOW</div><div id="running"></div></div>
   <div class="pane" id="values"></div>
   <div class="pane" id="machine"></div>
  </div>
 </div>
</div>
<div id="tip" class="pf-tip" hidden></div>
<script>
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const get = (path) => fetch(path).then(r => r.json()).catch(() => ({}));
const api = (what, name, extra) => get(`/do/${what}?name=${encodeURIComponent(name || "")}${extra || ""}`);
const sw = (name, state) => api("switch", name, "&state=" + state);
let L = {rows: [], switches: [], trough: [], keys: {}}, seen = 0, last = {}, lastM = {};
const NOISY = /^(timer_|sw_|s_.*_(active|inactive)$|.*_tick$|balldevice_.*_(ok_to_receive|ball_count_changed)|flipper_|.*_hit$|machine_var_|player_(score|[a-z_]+)$|bcp_)/;

// ---- the tabs of the log -----------------------------------------------------
for (const [id, name] of Object.entries({log: "Events", modes: "Modes", values: "Player", machine: "Machine"})) {
  const b = el("button", "tab" + (id === "log" ? " on" : ""), name);
  b.onclick = () => { document.querySelectorAll(".pane").forEach(p => p.classList.toggle("on", p.id === id)); document.querySelectorAll(".tab").forEach(x => x.classList.toggle("on", x === b)); };
  $("tabs").appendChild(b);
}

// ---- a press that lasts as long as the mouse button --------------------------
function holdWith(target, ev, down, up) {
  down();
  const end = () => { removeEventListener("pointerup", end); removeEventListener("blur", end); up(); };
  addEventListener("pointerup", end); addEventListener("blur", end);
}
const stays = (s) => s.holds || s.by === "drain" || s.stays;      // a ball lands there and stays until the game moves it

// ---- the key panel: BALLS, the coin door, then KEYBOARD ----------------------
let rowEls = [], ballEl, dotEls = [], drainBtn, noteEl, doorEl, doorTxt, capEl, svcEls = [];
// The coin door's buttons, drawn as the Spike 2 emulator's playfield draws them: green BACK, red - and +, black
// SELECT, each held for as long as the mouse is. Here - and + are the flippers, which this game's menu moves with.
const SVC = [{key: "BACKSPACE", sub: "BACK", glyph: "", fill: "#1f9d4e", ring: "#0d5c2a", fg: "#dff5e6", keys: "Bksp/Esc"},
             {key: "LEFT", sub: "< -", glyph: "-", fill: "#d43535", ring: "#7a1717", fg: "#ffffff", keys: "-"},
             {key: "RIGHT", sub: "+ >", glyph: "+", fill: "#d43535", ring: "#7a1717", fg: "#ffffff", keys: "="},
             {key: "ENTER", sub: "SELECT", glyph: "", fill: "#1c1c1c", ring: "#777", fg: "#d8d8d8", keys: "Enter"}];
// The Modes tab: a button for every episode, every multiball and the video mode. One press starts it, a game and
// a launched ball included if nobody is playing.
function buildStarts() {
  const root = $("starts"); root.innerHTML = "";
  for (const [group, items] of L.starts || []) {
    root.append(el("div", "kp-group", "START: " + group.toUpperCase()));
    const box = el("div", "starts");
    for (const [label, mode] of items) {
      const b = el("button", "btn sm", label);
      b.title = "Starts it now. With no game on, a game is started and its ball launched first.";
      b.onclick = () => { api("start", mode); b.blur(); };
      box.append(b);
    }
    root.append(box);
  }
}
function btn(label, fn) { const b = el("button", "btn", label); b.onclick = () => { fn(); b.blur(); }; return b; }
function build() {
  const root = $("panel"); root.innerHTML = "";
  // BALLS
  const sec = el("div", "kp-sec"), h = el("div", "kp-head");
  h.append(el("span", "kp-group", "BALLS"));
  const tk = el("span", "ks mono", "B = reset"); tk.style.color = "var(--key)"; tk.style.fontSize = "10.5px"; h.append(tk);
  sec.append(h);
  ballEl = el("div", "kp-ball", ""); sec.append(ballEl);
  const strip = el("div", "pf-trough"), ballsBox = el("div", "balls");
  dotEls = L.trough.map(p => { const c = el("div", "cell"), b = el("div", "ball"); c.append(b, el("div", "n", String(p))); ballsBox.append(c); return b; });
  capEl = el("div", "cap", "1 = eject end"); strip.append(ballsBox, capEl); sec.append(strip);
  const bs = el("div", "kp-btns");
  drainBtn = btn("Drain", () => api("ball", "drain"));
  bs.append(btn("Plunge", () => api("ball", "plunge")), drainBtn, btn("Reset balls", () => api("ball", "reset")));
  sec.append(bs);
  noteEl = el("div", "kp-note"); sec.append(noteEl);
  root.append(sec);
  // the coin door, a toggle because the real door stays
  if (L.door_switch) {
    doorEl = el("div", "kp-door"); doorTxt = el("span", "t", "COIN DOOR  closed");
    doorEl.append(el("span", "k", L.door), doorTxt);
    doorEl.onclick = () => api("door", L.door_switch);
    root.append(doorEl);
  }
  // SERVICE
  svcEls = [];
  if (SVC.every(s => L.keys[s.key])) {
    const sv = el("div", "kp-sec"), g = el("div", "kp-svc");
    sv.append(el("div", "kp-group", "SERVICE  -  click and hold"));
    for (const s of SVC) {
      const name = L.keys[s.key][0], b = el("div", "b"), o = el("div", "o", s.glyph);
      o.style.background = s.fill; o.style.borderColor = s.ring;
      const cap = el("div", "cap", s.sub); cap.style.color = s.fg;
      b.append(o, cap, el("div", "ks", s.keys));
      b.addEventListener("pointerdown", ev => { if (ev.button !== 0) return;
        holdWith(b, ev, () => { b.classList.add("down"); sw(name, "on"); }, () => { b.classList.remove("down"); sw(name, "off"); }); });
      g.append(b);
      svcEls.push({o, name});
    }
    sv.append(g, el("div", "kp-hint", "press SELECT for the service menu"));
    root.append(sv);
  }
  // KEYBOARD
  const kb = el("div", "kp-sec"), head = el("div", "kp-head");
  head.append(el("span", "h", "KEYBOARD"), el("span", "s", "works here and in the game window"));
  kb.append(head);
  let section = null;
  rowEls = L.rows.filter(r => !(svcEls.length && /service/.test(r.name))).map(r => {      // the service buttons are drawn above
    if (r.cabinet !== section) { section = r.cabinet; kb.append(el("div", "kp-group", r.cabinet ? "CABINET" : "PLAYFIELD")); }
    const row = el("div", "kp-row click"), d = el("span", "d"), k = el("span", "k", r.keys), l = el("span", "l", r.label), x = el("span", "x", "");
    row.append(d, k, l, x);
    row.addEventListener("pointerdown", ev => { if (ev.button !== 0) return;
      if (stays(r)) sw(r.name, "on"); else holdWith(row, ev, () => sw(r.name, "on"), () => sw(r.name, "off")); });
    kb.append(row);
    return {row, d, name: r.name};
  });
  kb.append(el("div", "kp-hint", "green dot = switch made"));
  kb.append(el("div", "kp-hint", "click a row, or a switch on the playfield, to press it"));
  root.append(kb);
}

// ---- the playfield picture: one frame after another, each asked for when the last has arrived. A single
// endless stream goes blank for good if the browser ever drops it (a window in the background, a
// hiccup); this picks itself up again.
(function picture() {
  const ctx = $("pf").getContext("2d"), img = new Image(); let n = 0, asked = 0;
  const next = () => { asked = performance.now(); img.src = "/frame?" + (n++); };
  img.onload = () => { ctx.drawImage(img, 0, 0, 540, 1080); setTimeout(next, 25); };      // drawn only once it has all arrived: no flicker
  img.onerror = () => setTimeout(next, 500);
  setInterval(() => { if (performance.now() - asked > 3000) next(); }, 1000);      // and if neither ever comes
  next();
})();

// ---- the playfield: a switch is pressed where it is drawn ---------------------
function nearest(e, among) {
  const r = $("pf").getBoundingClientRect(), x = ((e.clientX - r.left) / r.width * 540 - 20) / 500 * 100, y = ((e.clientY - r.top) / r.height * 1080 - 20) / 1040 * 200;
  let best = null, gap = 5;
  for (const s of among || L.switches) { const d = Math.hypot(s.at[0] - x, s.at[1] - y); if (d < gap) { gap = d; best = s; } }
  return best;
}
const spins = s => /spinner/.test(s.name);
$("pf").addEventListener("contextmenu", e => e.preventDefault());
$("pf").addEventListener("pointerdown", e => { const s = nearest(e);
  if (e.button === 2) { if (s && spins(s)) holdWith($("pf"), e, () => api("rip", s.name, "&state=on"), () => api("rip", s.name, "&state=off")); return; }
  if (e.button !== 0) return;
  if (!s) { const c = nearest(e, L.coils || []); if (c) api("coil", c.name); return; }
  if (stays(s)) sw(s.name, "on"); else holdWith($("pf"), e, () => sw(s.name, "on"), () => sw(s.name, "off")); });
$("pf").addEventListener("pointermove", e => { const s = nearest(e), c = s ? null : nearest(e, L.coils || []), tip = $("tip");
  $("pf").style.cursor = s || c ? "pointer" : "default";
  if (!s && !c) { tip.hidden = true; return; }
  tip.textContent = s ? s.label + "\n" + s.name + (s.keys ? "   key " + s.keys : "") + (spins(s) ? "\nright-click and hold to rip it" : "") : c.label + "\n" + c.name + "   coil: click to fire";
  tip.hidden = false; tip.style.left = Math.min(e.clientX + 14, innerWidth - 260) + "px"; tip.style.top = (e.clientY + 16) + "px"; });
$("pf").addEventListener("pointerleave", () => { $("tip").hidden = true; });

// ---- the keyboard, with this window focused -----------------------------------
const typing = e => { const t = e.target; return t && t.tagName === "INPUT" && t.type === "text"; };
const CODES = {ArrowLeft: "LEFT", ArrowRight: "RIGHT", ArrowUp: "UP", ArrowDown: "DOWN", Slash: "SLASH", Space: "SPACE", Period: "PERIOD", Comma: "COMMA", Semicolon: "SEMICOLON", Quote: "APOSTROPHE", Enter: "ENTER", NumpadEnter: "ENTER", Backspace: "BACKSPACE", Escape: "ESCAPE", Minus: "MINUS", Equal: "EQUAL"};
// the key the layout typed, not where it sits on a US board: a typed letter or digit wins
function keyName(e) { const k = e.key || ""; if (/^[a-z]$/i.test(k)) return k.toUpperCase(); if (/^\d$/.test(k)) return k; if (CODES[e.code]) return CODES[e.code]; if (/^F\d+$/.test(e.code)) return e.code; return ""; }
let held = {};
addEventListener("keydown", e => {
  if (typing(e) || e.ctrlKey || e.altKey || e.metaKey) return;
  const name = keyName(e);
  if (name === "B" && !L.keys.B) { e.preventDefault(); if (!e.repeat) api("ball", "reset"); return; }
  const k = L.keys[name]; if (!k) return;
  e.preventDefault(); if (e.repeat) return;
  held[e.code] = k; sw(k[0], "on");
  const r = rowEls.find(r => r.name === k[0]); if (r) r.row.classList.add("hit");
});
function release(code) { const k = held[code]; if (!k) return; delete held[code]; if (!k[1]) sw(k[0], "off");
  const r = rowEls.find(r => r.name === k[0]); if (r) r.row.classList.remove("hit"); }
addEventListener("keyup", e => release(e.code));
addEventListener("blur", () => { for (const code of Object.keys(held)) release(code); });

// ---- the log's controls ---------------------------------------------------------
// volume and mute, as on the Spike 2 emulator's playfield: the slider sends as it moves, at most ten times a second
let sliding = false, volSent = 0, volTimer = null;
const sendVol = () => { volTimer = null; volSent = Date.now(); api("volume", $("vol").value); };
$("vol").addEventListener("pointerdown", () => { sliding = true; });
$("vol").addEventListener("input", () => { $("pct").textContent = $("vol").value + "%";
  if (!volTimer) volTimer = setTimeout(sendVol, Math.max(0, 100 - (Date.now() - volSent))); });
$("vol").addEventListener("change", () => { sliding = false; $("vol").blur(); });
$("mute").addEventListener("change", () => { api("mute", $("mute").checked ? "1" : "0"); $("mute").blur(); });
// where this window is: told to the server when it changes, so the next start opens it in the same place
let placed = "";
setInterval(() => {
  if (document.visibilityState !== "visible" || outerWidth < 400 || screenX < -30000) return;      // minimised: not a place to keep
  const now = [screenX, screenY, outerWidth, outerHeight].map(Math.round).join(",");
  if (now !== placed) { placed = now; api("place", now); }
}, 2000);
$("stop").onclick = () => { if (confirm("Stop the game, its display and this window?")) api("stop").then(() => window.close()); };
$("send").onclick = () => { const v = $("post").value.trim(); if (v) api("event", v); };
$("post").onkeydown = e => { if (e.key === "Enter") $("send").onclick(); };
$("update").onclick = () => { if (confirm("Close the game, get the newest version and start it again?")) api("update").then(() => window.close()); };
$("imgupd").onclick = () => api("image", "update");
$("imgnew").onclick = () => { if (confirm("Build a new machine image from scratch? It takes about five minutes.")) api("image", "build"); };
function imageLine(im) {
  const ago = t => { const m = Math.max(0, Math.round((Date.now() / 1000 - t) / 60)); return m < 1 ? "just now" : m < 90 ? m + " min ago" : Math.round(m / 60) + " h ago"; };
  if (im.state === "running") return (im.what === "update" ? "updating" : "building") + " the image: " + (im.step || "") + " (" + Math.max(0, Math.round(Date.now() / 1000 - im.started)) + " s)";
  if (im.state === "failed") return "image failed: " + (im.step || "see build/image.log");
  if (im.state === "done") return "image: version " + (im.version || "?") + ", " + im.size_mb + " MB, " + ago(im.finished);
  return im.file ? "image: built earlier" : "image: none yet";
}
$("clear").onclick = () => { $("log").innerHTML = ""; };
$("filter").oninput = () => { const f = $("filter").value.toLowerCase(); document.querySelectorAll("#log .line").forEach(l => l.style.display = !f || l.textContent.toLowerCase().includes(f) ? "" : "none"); };
for (const id of ["quiet", "follow"]) $(id).addEventListener("change", () => $(id).blur());      // never keep the keyboard: a focused box would eat the space bar
function esc(s) { return String(s).replace(/[&<>]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;"}[c])); }
function table(node, values, before) {
  const names = Object.keys(values).sort();
  node.innerHTML = "<table>" + names.map(n => { const v = typeof values[n] === "string" ? values[n] : JSON.stringify(values[n]);
    return `<tr class="${before[n] !== undefined && before[n] !== v ? "fresh" : ""}"><td>${esc(n)}</td><td class="v">${esc(v)}</td></tr>`; }).join("") + "</table>";
  for (const n of names) before[n] = typeof values[n] === "string" ? values[n] : JSON.stringify(values[n]);
}
async function tick() {
  const s = await get("/state?since=" + seen);
  if (s.count !== undefined) {
    if (s.count < seen) seen = 0;
    document.documentElement.style.setProperty("--rig-c", s.connected ? "#4fb3d9" : "#8b9196");
    $("imgbox").hidden = !s.image;
    if (s.image) { const busy = s.image.state === "running"; $("imgupd").disabled = $("imgnew").disabled = busy;
      $("imgtxt").textContent = imageLine(s.image); $("imgtxt").style.color = s.image.state === "failed" ? "var(--err)" : "";
      $("imgtxt").title = (s.image.file || "build/jetsons-machine.img.xz") + (s.image.key ? "" : "   No media key in build/media-key.txt: a new image has no clips or sounds."); }
    if (!sliding && Date.now() - volSent > 600 && s.machine) {          // what the game says it is, unless it is being dragged
      const level = s.machine.master_volume === undefined ? 100 : Math.round(Number(s.machine.master_volume) * 100);
      if (String(level) !== $("vol").value) { $("vol").value = String(level); $("pct").textContent = level + "%"; }
      $("mute").checked = Number(s.machine.pincore_mute || 0) === 1;
    }
    $("update").hidden = !s.update;
    if (s.update) { $("update").textContent = s.update.label; $("update").title = s.update.why; }
    $("rig").textContent = s.connected ? L.game + " · virtual hardware" : "waiting for the game";
    const score = s.values && s.values.score !== undefined ? "   score " + Number(s.values.score).toLocaleString() : "";
    $("note").textContent = (s.note || "") + score;
    // the key panel
    const on = new Set(s.on || []);
    rowEls.forEach(r => r.d.classList.toggle("on", on.has(r.name)));
    svcEls.forEach(s => s.o.classList.toggle("made", on.has(s.name)));
    if (ballEl) ballEl.textContent = s.ball || "";
    (s.dots || []).forEach((made, i) => { if (dotEls[i]) dotEls[i].classList.toggle("on", !!made); });
    if (drainBtn) drainBtn.disabled = !s.drain;
    if (noteEl) { noteEl.textContent = ""; for (const m of s.notes || []) noteEl.append(el("span", "m", m)); }
    if (doorEl) { const open = on.has(L.door_switch); doorEl.classList.toggle("open", open); doorTxt.textContent = open ? "COIN DOOR  OPEN" : "COIN DOOR  closed"; }
    // the log
    const log = $("log"), f = $("filter").value.toLowerCase(), quiet = $("quiet").checked, frag = document.createDocumentFragment();
    for (const [n, t, kind, name, detail] of s.lines || []) {
      seen = Math.max(seen, n);
      if (quiet && kind === "event" && NOISY.test(name)) continue;
      if (quiet && kind === "player" && /(_time|score)$/.test(name)) continue;
      const d = el("div", "line " + kind);
      d.innerHTML = `<span class="t">${t.toFixed(2).padStart(8)}</span> <span class="k">${kind}</span> ${esc(name)} <span class="d">${esc(detail)}</span>`;
      if (f && !d.textContent.toLowerCase().includes(f)) d.style.display = "none";
      frag.appendChild(d);
    }
    log.appendChild(frag);
    while (log.childElementCount > 1500) log.removeChild(log.firstChild);
    if ($("follow").checked) log.scrollTop = log.scrollHeight;
    $("running").innerHTML = "<table>" + (s.modes || []).slice().sort((a, b) => b[1] - a[1]).map(m => `<tr><td>${esc(m[0])}</td><td class="v">priority ${m[1]}</td></tr>`).join("") + "</table>";
    table($("values"), s.values || {}, last); table($("machine"), s.machine || {}, lastM);
  }
  setTimeout(tick, 200);
}
get("/layout").then(l => { L = l; document.title = l.title || "virtual playfield"; $("name").textContent = "The " + l.game + " dev console";
  $("version").textContent = l.version ? "version " + l.version : ""; build(); buildStarts(); tick(); });
</script></body></html>
"""
