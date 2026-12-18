"""The PC under the game: its network, its power, its version. The service menu asks here.

On the machine's own PC (Linux, set up by tools/install/machine.sh) the network is NetworkManager's,
reached through nmcli, and power is systemd's. On any other PC there is nothing to manage and
`managed()` says so, so the menu shows the rows without doing anything.

PINBALL_KIOSK=1         set by the machine PC's starter: closing the game makes the PC start it again, updated
PINBALL_FAKE_SYSTEM=1   made-up networks and no real commands, for tests and pictures
PINBALL_FAKE_STICK=1    with that: as if the PC had been started from a USB stick
"""
import os
import shutil
import socket
import subprocess

FAKE = [("Orbit City", 82, True), ("Spacely Sprockets Guest", 61, False), ("Cogswell Cogs", 40, True)]


def fake():
    return os.environ.get("PINBALL_FAKE_SYSTEM") == "1"


def kiosk():
    return os.environ.get("PINBALL_KIOSK") == "1"


def managed():
    """True where this PC's Wi-Fi and power are the game's to change."""
    return fake() or (kiosk() and shutil.which("nmcli") is not None)


def version():
    return (os.environ.get("PINBALL_VERSION") or "")[:7] or "not installed"


def _run(args, timeout=30):
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return done.returncode, (done.stdout or "") + (done.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as why:
        return 1, str(why)


def _fields(line):
    """One line of nmcli's terse output: fields split on : with \\: for a colon inside one."""
    out, word, skip = [], "", False
    for char in line:
        if skip:
            word, skip = word + char, False
        elif char == "\\":
            skip = True
        elif char == ":":
            out.append(word)
            word = ""
        else:
            word += char
    return out + [word]


def address():
    """This PC's address on the network, or '' with none."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.0.2.1", 9))         # sends nothing: only asks which address would be used
        return probe.getsockname()[0]
    except OSError:
        return ""
    finally:
        probe.close()


def network():
    """{"address": ..., "wifi": the Wi-Fi network joined or '', "cable": True with a cable in}."""
    if fake():
        return {"address": "192.168.1.62", "wifi": "Orbit City", "cable": False}
    state = {"address": address(), "wifi": "", "cable": False}
    if shutil.which("nmcli"):
        code, out = _run(["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device"], 10)
        for line in out.splitlines() if code == 0 else []:
            kind, how, name = (_fields(line) + ["", "", ""])[:3]
            if how == "connected" and kind == "wifi":
                state["wifi"] = name
            elif how == "connected" and kind == "ethernet":
                state["cable"] = True
    return state


def wifi_scan():
    """The Wi-Fi networks in reach, strongest first: [(name, strength 0-100, needs a password)]."""
    if fake():
        return list(FAKE)
    code, out = _run(["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "yes"], 40)
    best = {}
    for line in out.splitlines() if code == 0 else []:
        name, strength, lock = (_fields(line) + ["", "", ""])[:3]
        if name and int(strength or 0) > best.get(name, (0, False))[0]:
            best[name] = (int(strength or 0), lock not in ("", "--"))
    return sorted(((name, s, lock) for name, (s, lock) in best.items()), key=lambda n: -n[1])


def wifi_join(name, password=""):
    """Join a Wi-Fi network and remember it. Returns (it worked, what to tell the operator)."""
    if fake():
        return (True, "JOINED " + name.upper()) if password != "wrong" else (False, "THE PASSWORD WAS NOT ACCEPTED")
    args = ["nmcli", "device", "wifi", "connect", name]
    if password:
        args += ["password", password]
    code, out = _run(args, 60)
    if code == 0:
        return True, "JOINED " + name.upper()
    _run(["nmcli", "connection", "delete", "id", name], 10)      # a half-made entry would be tried again at every start
    if "Secrets were required" in out or "password" in out.lower() or "802-11-wireless-security" in out:
        return False, "THE PASSWORD WAS NOT ACCEPTED"
    return False, "COULD NOT JOIN " + name.upper()


SOUND_OUT = ("auto", "hdmi", "jack")       # auto: HDMI when the screen on it takes sound, else whatever the PC chose


def _rank(entry):
    """Sorts sound outputs and profiles: one with something plugged in first, then the PC's own order."""
    return ({"yes": 2, "no": 0}.get(entry.get("available"), 1), entry.get("priority", 0))


def _is(name, want):
    name = name.lower()
    return "hdmi" in name or "displayport" in name if want == "hdmi" else "analog" in name


def sound_profiles(dump, want):
    """Step 1, from PipeWire's own list (pw-dump): [(sound card id, profile index, profile name)] to switch to.

    Most PCs give a sound card one profile at a time, analog or HDMI, and pick analog. A card whose
    profile already has every output at once (its names do not start with output:) is left alone.
    """
    out = []
    for thing in dump:
        info = thing.get("info") or {}
        if (info.get("props") or {}).get("media.class") != "Audio/Device":
            continue
        params = info.get("params") or {}
        now = ((params.get("Profile") or [{}])[0]).get("name", "")
        kind = "jack" if want == "jack" else "hdmi"
        fits = [p for p in params.get("EnumProfile") or []
                if str(p.get("name", "")).startswith("output:") and _is(p["name"].split("+")[0], kind)]
        if want == "auto":
            fits = [p for p in fits if p.get("available") == "yes"]
        if not fits or (now.startswith("output:") and _is(now.split("+")[0], kind) and want == "auto"):
            continue
        best = max(fits, key=_rank)
        if best["name"] != now:
            out.append((thing["id"], best["index"], best["name"]))
    return out


def sound_sink(dump, want):
    """Step 2: (id, name) of the output to make the default, or None to leave the PC's choice."""
    cards = {thing["id"]: (thing.get("info") or {}).get("params") or {} for thing in dump
             if ((thing.get("info") or {}).get("props") or {}).get("media.class") == "Audio/Device"}
    found = []
    for thing in dump:
        props = (thing.get("info") or {}).get("props") or {}
        if props.get("media.class") != "Audio/Sink":
            continue
        name = " ".join(str(props.get(key, "")) for key in ("node.name", "node.description", "device.profile.name"))
        routes = [r for r in cards.get(props.get("device.id"), {}).get("Route") or []
                  if r.get("device") == props.get("card.profile.device") and r.get("direction") == "Output"]
        ready = routes[0].get("available", "unknown") if routes else "unknown"
        found.append({"id": thing["id"], "name": str(props.get("node.description") or props.get("node.name")),
                      "hdmi": _is(name, "hdmi"), "available": ready, "priority": props.get("priority.session", 0)})
    if want == "jack":
        fits = [f for f in found if not f["hdmi"]]
    else:
        fits = [f for f in found if f["hdmi"] and (want == "hdmi" or f["available"] == "yes")]
    best = max(fits, key=_rank) if fits else None
    return (best["id"], best["name"]) if best else None


def sound_out(want="auto"):
    """Send the game's sound to HDMI or the PC's own jack, at full level: the game's volume sets how loud.

    A PC's sound output starts at 40%, far too quiet for an amplifier. Returns what was done, for the log.
    """
    import json
    import time
    if fake() or not kiosk() or not shutil.which("wpctl") or not shutil.which("pw-dump"):
        return "sound: left as it is (not the machine's own PC)"
    said = []

    def dump():
        for _ in range(15):                     # the sound system starts with the session: give it a moment
            code, out = _run(["pw-dump"], 10)
            try:
                things = json.loads(out) if code == 0 else []
            except ValueError:
                things = []
            if any(((t.get("info") or {}).get("props") or {}).get("media.class") == "Audio/Device" for t in things):
                return things
            time.sleep(1)
        return []

    things = dump()
    for thing in things:
        info = thing.get("info") or {}
        if (info.get("props") or {}).get("media.class") == "Audio/Device":
            said.append("card %s: %s" % (thing["id"], ", ".join(
                "%s (%s)" % (p.get("name"), p.get("available")) for p in (info.get("params") or {}).get("EnumProfile") or [])))
    changed = sound_profiles(things, want)
    for card, index, name in changed:
        code, out = _run(["wpctl", "set-profile", str(card), str(index)], 10)
        said.append("card %s set to %s%s" % (card, name, "" if code == 0 else ": " + out.strip()))
    if changed:
        time.sleep(2)
        things = dump()
    sink = sound_sink(things, want)
    target = str(sink[0]) if sink else "@DEFAULT_AUDIO_SINK@"
    if sink:
        _run(["wpctl", "set-default", target], 10)
    _run(["wpctl", "set-mute", target, "0"], 10)
    code, out = _run(["wpctl", "set-volume", target, "1.0"], 10)
    said.append("output: %s at full level%s" % (sink[1] if sink else "the PC's own choice", "" if code == 0 else ": " + out.strip()))
    return "sound (%s): %s" % (want, "; ".join(said))


INSTALL = "/usr/local/sbin/jetsons-install"       # tools/install/install_to_disk.sh, put there by machine.sh
INSTALLED = "DONE. SHUT THE PC DOWN, PULL THE USB STICK OUT AND START IT AGAIN."


def install_target():
    """The PC's own drive, as 'name size model', when this system was started from a USB stick; else ''."""
    if fake():
        return "/dev/nvme0n1 476.9G" if os.environ.get("PINBALL_FAKE_STICK") == "1" else ""
    if not kiosk() or not os.path.exists(INSTALL):
        return ""
    code, out = _run(["sudo", "-n", INSTALL, "--list", "--stick-only"], 20)
    return out.strip().splitlines()[0].upper() if code == 0 and out.strip() else ""


def install():
    """Erase the PC's own drive and copy this system onto it. Returns (it worked, what to tell the operator)."""
    if fake():
        return True, INSTALLED
    code, out = _run(["sudo", "-n", INSTALL, "--yes", "--stick-only"], 3600)
    last = (out.strip().splitlines() or [""])[-1]
    return (True, INSTALLED) if code == 0 else (False, "THE COPY DID NOT FINISH: " + last.upper())


def power(what):
    """what: 'restart' or 'off'. The PC goes down cleanly; the game is closed on the way."""
    if fake():
        return
    _run(["systemctl", "reboot" if what == "restart" else "poweroff"], 20)
