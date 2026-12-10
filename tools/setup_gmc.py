"""Fetch MPF's Godot media controller (GMC) and link it into every game.

    python tools/setup_gmc.py

GMC is a Godot add-on. One copy lives in core/addons/mpf-gmc (not in git,
pinned to the release below), and each game's Godot project sees it through
a link at machines/<game>/addons. Run once after cloning this repo, and
again after changing the release.
"""
import io
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = "v1.0.0"
ZIP = "https://github.com/missionpinball/mpf-gmc/archive/refs/tags/%s.zip" % RELEASE


def fetch():
    """Download the release's zip and keep its addons/mpf-gmc folder. No git needed."""
    dest = ROOT / "core" / "addons" / "mpf-gmc"
    mark = dest / ".release"
    if mark.is_file() and mark.read_text().strip() == RELEASE:
        return dest
    with urllib.request.urlopen(ZIP, timeout=60) as reply:
        pack = zipfile.ZipFile(io.BytesIO(reply.read()))
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    for item in pack.infolist():
        inside = item.filename.split("/", 1)[-1]          # past the zip's one top folder
        if item.is_dir() or not inside.startswith("addons/mpf-gmc/"):
            continue
        out = dest / inside[len("addons/mpf-gmc/"):]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(pack.read(item))
    mark.write_text(RELEASE + "\n")
    return dest


def link(game_folder):
    link_path = game_folder / "addons"
    if link_path.exists():
        return
    if link_path.is_symlink():      # a link left pointing nowhere, from a folder that moved
        link_path.unlink()
    target = ROOT / "core" / "addons"
    if os.name == "nt":       # a junction needs no admin rights
        subprocess.check_call(["cmd", "/c", "mklink", "/J", str(link_path), str(target)],
                              stdout=subprocess.DEVNULL)
    else:
        link_path.symlink_to(os.path.relpath(target, game_folder), target_is_directory=True)


if __name__ == "__main__":
    print(fetch())
    for project in sorted((ROOT / "machines").glob("*/project.godot")):
        link(project.parent)
        print("linked", project.parent.name)
    sys.exit(0)
