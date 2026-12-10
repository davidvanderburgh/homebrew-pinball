"""Fetch MPF's Godot media controller (GMC) and link it into every game.

    python tools/setup_gmc.py

GMC is a Godot add-on. One copy lives in core/addons/mpf-gmc (not in git,
pinned to the release below), and each game's Godot project sees it through
a link at machines/<game>/addons. Run once after cloning this repo, and
again after changing the release.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/missionpinball/mpf-gmc.git"
RELEASE = "v1.0.0"


def fetch():
    dest = ROOT / "core" / "addons" / "mpf-gmc"
    mark = dest / ".release"
    if mark.is_file() and mark.read_text().strip() == RELEASE:
        return dest
    work = ROOT / "build" / "_gmc"
    shutil.rmtree(work, ignore_errors=True)
    subprocess.check_call(["git", "-c", "advice.detachedHead=false", "clone", "-q", "--depth", "1", "--branch", RELEASE, REPO, str(work)])
    shutil.rmtree(dest, ignore_errors=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(work / "addons" / "mpf-gmc", dest)
    mark.write_text(RELEASE + "\n")
    shutil.rmtree(work, ignore_errors=True)
    return dest


def link(game_folder):
    link_path = game_folder / "addons"
    if link_path.exists():
        return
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
