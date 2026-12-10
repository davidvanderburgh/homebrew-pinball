"""Fetch the game's clips and sounds from the private media repo: only the files that changed.

    python tools/install/media_sync.py --app <folder> --state <folder> [--game jetsons] [--repo owner/name]

The clips and sounds are not public. They sit in a private GitHub repo, and a read-only key David
sends (kept in <state>/media-key) lets this PC read it. One request lists every file with its
checksum; the files whose checksum is new are downloaded, and the ones David took out are removed.
A download that stops part way carries on at the next start. This never fails the start: with no
network or a bad key it says so and leaves what is already here.

The Linux updater (update.sh) runs this. Windows does the same steps inside update.ps1, and both
keep the same lists in <state>, media-tree and media-files.txt.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.github.com/repos/%s/git/"


def ask(url, key, raw=False, timeout=20):
    headers = {"Authorization": "Bearer " + key, "User-Agent": "jetsons-updater",
               "X-GitHub-Api-Version": "2022-11-28"}
    if raw:
        headers["Accept"] = "application/vnd.github.raw"
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout)


def read_list(path):
    """The files already here: {path: checksum}. One line a file: checksum, tab, path."""
    got = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            sha, tab, name = line.partition("\t")
            if tab:
                got[name] = sha
    return got


def plan(files, got, base):
    """What to download and what to remove. files: {path: checksum} wanted; got: {path: checksum} here."""
    todo = sorted(p for p, sha in files.items() if got.get(p) != sha or not (base / p).is_file())
    gone = sorted(p for p in got if p not in files)
    return todo, gone


def sync(app, state, game, repo, say=print):
    key_path = state / "media-key"
    key = key_path.read_text(encoding="utf-8-sig").strip() if key_path.is_file() else ""
    if not key:
        return False
    try:
        with ask(API % repo + "trees/main?recursive=1", key) as reply:
            tree = json.load(reply)
    except urllib.error.HTTPError as err:
        if err.code in (401, 403, 404):
            key_path.unlink(missing_ok=True)
            say("The media key was not accepted. Ask David for a new one.")
        else:
            say("Could not check for new clips and sounds. Using the ones already here.")
        return False
    except (OSError, ValueError):
        say("Could not check for new clips and sounds. Using the ones already here.")
        return False
    mark = state / "media-tree"
    if mark.is_file() and mark.read_text().strip() == tree["sha"]:
        return True

    list_path = state / "media-files.txt"
    got = read_list(list_path)
    base = app / "machines"
    blobs = {f["path"]: f for f in tree["tree"] if f["type"] == "blob" and f["path"].startswith(game + "/")}
    todo, gone = plan({p: f["sha"] for p, f in blobs.items()}, got, base)
    done = True
    try:
        if todo:
            size = sum(blobs[p].get("size", 0) for p in todo)
            say("Downloading new clips and sounds: %d files, %d MB..." % (len(todo), -(-size // 2 ** 20)))
        for n, path in enumerate(todo, 1):
            dest = base / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            part = dest.with_name(dest.name + ".part")
            with ask(API % repo + "blobs/" + blobs[path]["sha"], key, raw=True, timeout=60) as reply, open(part, "wb") as out:
                while True:
                    block = reply.read(1 << 20)
                    if not block:
                        break
                    out.write(block)
            os.replace(part, dest)
            got[path] = blobs[path]["sha"]
            if n % 25 == 0:
                say("  %d of %d" % (n, len(todo)))
        for path in gone:                       # David took it out
            (base / path).unlink(missing_ok=True)
            del got[path]
    except (OSError, ValueError):
        done = False
        say("The download of clips and sounds stopped part way. The next start carries on.")
    finally:
        list_path.write_text("".join("%s\t%s\n" % (got[p], p) for p in sorted(got)), encoding="utf-8")
    if done:
        mark.write_text(tree["sha"] + "\n")
        if todo:
            say("Clips and sounds are up to date.")
    return done


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--app", required=True, type=Path)
    args.add_argument("--state", required=True, type=Path)
    args.add_argument("--game", default="jetsons")
    args.add_argument("--repo", default="davidvanderburgh/homebrew-pinball-media")
    a = args.parse_args()
    sync(a.app, a.state, a.game, a.repo)
    sys.exit(0)
