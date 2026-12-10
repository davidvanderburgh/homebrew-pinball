"""Build the machine PC's disk image from this Windows PC, or bring the last one up to date.

    python tools/image.py build      a new image from scratch (about five minutes)
    python tools/image.py update     the last image, with the newest game, clips, sounds and setup (a minute or two)
    python tools/image.py status     where the last run stands
    python tools/image.py start build|update     the same, started on its own with no window (the dev console's buttons)

The image is build/jetsons-machine.img.xz: write it to a USB stick (docs/machine). It holds the
private clips and the media key, so it never goes in git or a public place.

The game's code in the image is GitHub's main, as on the machine: push before building. The
builder itself (tools/install/image.sh) is the one in this folder, so a change to it needs no push.

The work is done by tools/install/image.sh inside a small Linux of its own, the WSL distro
`jetsons-build`. The first run makes it (Debian 13 from Debian's own container image, checked
against its SHA-256, kept in build/wsl). The image is built inside that Linux, where disks are
fast, and only the finished .xz is copied here. Nothing opens a window.

The media key is read from build/media-key.txt (one line; build/ is not in git). Without it a new
image has no clips or sounds; an update keeps whatever key the image already has.

What a run is doing is in build/image.json, and everything it printed in build/image.log.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
STATUS, LOG = BUILD / "image.json", BUILD / "image.log"
KEY = BUILD / "media-key.txt"
DISTRO = "jetsons-build"
INSIDE = "/root/build/jetsons-machine.img"          # the image, inside the Linux
ROOTFS = "https://raw.githubusercontent.com/debuerreotype/docker-debian-artifacts/dist-amd64/trixie/oci/blobs/"
QUIET = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def linux_path(path):
    """C:\\a\\b as the Linux inside WSL sees it: /mnt/c/a/b."""
    path = Path(path).resolve()
    return "/mnt/%s/%s" % (path.drive[0].lower(), "/".join(path.parts[1:]))


def read_status():
    try:
        return json.loads(STATUS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "none"}


def write_status(**changes):
    status = read_status()
    status.update(changes)
    BUILD.mkdir(exist_ok=True)
    part = STATUS.with_suffix(".part")
    part.write_text(json.dumps(status), encoding="utf-8")
    os.replace(part, STATUS)
    return status


def alive(pid):
    if not pid:
        return False
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH"], capture_output=True, text=True, **QUIET).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def status():
    """The last run, for the dev console: a run whose program has gone is not running any more."""
    now = read_status()
    if now.get("state") == "running" and not alive(now.get("pid")):
        now = write_status(state="failed", step="It stopped before it finished.")
    image = BUILD / "jetsons-machine.img.xz"
    now["file"] = str(image) if image.is_file() else ""
    now["key"] = KEY.is_file()
    return now


def wsl(*args, log=None, check=True):
    """Run a command as root in the build Linux. Its output goes to `log` (an open file) line by line."""
    proc = subprocess.Popen(["wsl.exe", "-d", DISTRO, "-u", "root", "--"] + list(args), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **QUIET)
    said = []
    for raw in proc.stdout:
        line = raw.decode("utf-8", "replace").rstrip()
        said.append(line)
        if log:
            log.write(line + "\n")
            log.flush()
            if line.startswith("== "):
                found = re.search(r"version ([0-9a-f]{7})", line)
                write_status(step=line[3:], **({"version": found.group(1)} if found else {}))
            else:
                found = re.search(r"\(version ([0-9a-f]{7})\)|to version ([0-9a-f]{7})", line)
                if found:
                    write_status(version=found.group(1) or found.group(2))
    if proc.wait() != 0 and check:
        raise RuntimeError(said[-1] if said else "the command failed")
    return said


def have_distro():
    out = subprocess.run(["wsl.exe", "-l", "-q"], capture_output=True, **QUIET).stdout
    return DISTRO in out.decode("utf-16-le", "replace").split()


def make_distro(log):
    """The build Linux: Debian's own container image, checked, imported under build/wsl."""
    write_status(step="Making the build Linux (first time only)")
    home = BUILD / "wsl"
    home.mkdir(parents=True, exist_ok=True)
    manifest = json.load(urllib.request.urlopen(ROOTFS + "image-manifest.json", timeout=60))
    want = manifest["layers"][0]["digest"].split(":")[1]
    tar = home / "rootfs.tar.gz"
    urllib.request.urlretrieve(ROOTFS + "rootfs.tar.gz", tar)
    if hashlib.sha256(tar.read_bytes()).hexdigest() != want:
        tar.unlink()
        raise RuntimeError("Debian's image did not download correctly (its checksum is wrong).")
    done = subprocess.run(["wsl.exe", "--import", DISTRO, str(home / "distro"), str(tar), "--version", "2"],
                          capture_output=True, **QUIET)
    tar.unlink()
    if done.returncode != 0:
        raise RuntimeError("WSL could not make the build Linux: " + done.stdout.decode("utf-16-le", "replace").strip())
    log.write("made the WSL distro %s in %s\n" % (DISTRO, home))


def run(what):
    BUILD.mkdir(exist_ok=True)
    now = read_status()
    # start() below wrote the program it began: that is this one, or (in a venv) the small starter that is its parent
    if now.get("state") == "running" and alive(now.get("pid")) and now.get("pid") not in (os.getpid(), os.getppid()):
        raise SystemExit("An image is already being made.")
    write_status(state="running", what=what, pid=os.getpid(), started=time.time(), finished=0, step="Starting", version="")
    with open(LOG, "w", encoding="utf-8") as log:
        try:
            if not have_distro():
                make_distro(log)
            install = linux_path(ROOT / "tools" / "install")
            write_status(step="Checking the build Linux")
            wsl("bash", install + "/image_host.sh", log=log)
            args = ["bash", install + "/image.sh", "--out", INSIDE]
            if KEY.is_file() and KEY.read_text(encoding="utf-8-sig").strip():
                args += ["--media-key-file", linux_path(KEY)]
            if what == "update":
                there = subprocess.run(["wsl.exe", "-d", DISTRO, "-u", "root", "--", "test", "-f", INSIDE], **QUIET).returncode == 0
                if there:
                    args.append("--update")
                else:
                    log.write("no image to update yet: building one from scratch\n")
                    write_status(what="build")
            wsl(*args, log=log)
            write_status(step="Copying the image to the build folder")
            wsl("cp", INSIDE + ".xz", INSIDE + ".xz.sha256", linux_path(BUILD) + "/", log=log)
            size = (BUILD / "jetsons-machine.img.xz").stat().st_size
            write_status(state="done", finished=time.time(), step="Ready", size_mb=round(size / 2 ** 20))
        except Exception as why:           # noqa: the reason goes on the dev console, whatever it was
            log.write("FAILED: %s\n" % why)
            write_status(state="failed", finished=time.time(), step=str(why)[:200])
            return 1
        finally:
            subprocess.run(["wsl.exe", "--terminate", DISTRO], capture_output=True, **QUIET)   # hand its memory back
    return 0


def start(what):
    """Begin a run on its own: no window, and it goes on if whoever asked closes."""
    if what not in ("build", "update"):
        raise SystemExit(__doc__)
    now = status()
    if now.get("state") == "running":
        return False
    flags = QUIET["creationflags"] | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), what], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, cwd=str(ROOT))
    write_status(state="running", what=what, pid=child.pid, started=time.time(), finished=0, step="Starting", version="")
    return True


if __name__ == "__main__":
    command = sys.argv[1:]
    if command in (["build"], ["update"]):
        sys.exit(run(command[0]))
    if command == ["status"]:
        print(json.dumps(status(), indent=1))
    elif len(command) == 2 and command[0] == "start":
        print("started" if start(command[1]) else "an image is already being made")
    else:
        raise SystemExit(__doc__)
