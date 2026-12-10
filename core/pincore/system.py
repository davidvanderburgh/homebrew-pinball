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
