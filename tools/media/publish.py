"""Send a game's clips, thumbnails and sounds to the private store installed copies sync from.

    python tools/media/publish.py [game] [-m "what changed"]     (publish-media.cmd runs it for the Jetsons)

The cartoon's clips and sounds are not in the public repo. They live in a PRIVATE GitHub repo,
<owner>/homebrew-pinball-media, under version control: each publish is one commit on its main branch,
so every earlier set of media can be seen and brought back with git. An installed copy
(tools/install/update.ps1) asks that repo for its file list at every start and downloads what
changed, with a read-only key.

The working copy of the store is build/media-store. It is made again from GitHub if it is gone, without
downloading the old files.

Needs git and the GitHub CLI (gh), signed in as the repo's owner. Makes the repo, private, the first time.
"""
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STORE = "davidvanderburgh/homebrew-pinball-media"
FOLDERS = ("clips", "thumbs", "sounds")
LIMIT = 95 * 1024 * 1024            # GitHub refuses a file of 100 MB


def run(*cmd, cwd=None, quiet=False):
    return subprocess.run(cmd, cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE if quiet else None,
                          stderr=subprocess.PIPE if quiet else None)


def clear(folder):
    """Remove a folder, git's read-only files included."""
    def again(func, path, _):
        os.chmod(path, stat.S_IWRITE)
        func(path)
    if folder.exists():
        shutil.rmtree(folder, onerror=again)


def git(*args, cwd, quiet=True):
    return run("git", *args, cwd=cwd, quiet=quiet).stdout


def main(argv):
    argv = list(argv)
    note = ""
    if "-m" in argv:
        at = argv.index("-m")
        note = argv[at + 1]
        del argv[at:at + 2]
    game = argv[0] if argv else "jetsons"
    source = ROOT / "machines" / game
    stage = ROOT / "build" / "media-store"
    url = "https://github.com/%s.git" % STORE

    if subprocess.run(["gh", "repo", "view", STORE], capture_output=True).returncode:
        print("making the private store", STORE)
        run("gh", "repo", "create", STORE, "--private",
            "--description", "Private media for homebrew-pinball. Not public.", quiet=True)
    visibility = run("gh", "repo", "view", STORE, "--json", "visibility", "-q", ".visibility", quiet=True).stdout.strip()
    if visibility != "PRIVATE":
        raise SystemExit("%s is %s, not private: nothing was sent" % (STORE, visibility))

    # The store's history without its old files: enough to add a commit on top.
    if not (stage / ".git").is_dir():
        clear(stage)
        stage.parent.mkdir(parents=True, exist_ok=True)
        run("git", "clone", "-q", "--filter=blob:none", "--no-checkout", url, str(stage), quiet=True)
    else:
        git("fetch", "-q", "origin", cwd=stage)
    has_history = subprocess.run(["git", "rev-parse", "-q", "--verify", "origin/main"], cwd=stage,
                                 capture_output=True).returncode == 0
    if has_history:
        git("update-ref", "refs/heads/main", "origin/main", cwd=stage)
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=stage)
        git("read-tree", "HEAD", cwd=stage)               # the index says what GitHub has; no files fetched
    else:
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=stage)

    # Make the folder hold exactly this game's media as it is now.
    for old in stage.iterdir():
        if old.name == ".git":
            continue
        if old.name == game or old.is_file():
            clear(old) if old.is_dir() else old.unlink()
    count = size = 0
    for folder in FOLDERS:
        for path in sorted((source / folder).rglob("*")):
            if not path.is_file():
                continue
            if path.stat().st_size > LIMIT:
                raise SystemExit("%s is over 95 MB: GitHub will not take it. Cut it shorter." % path.relative_to(source))
            out = stage / game / path.relative_to(source)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, out)
            count += 1
            size += path.stat().st_size
    if not count:
        raise SystemExit("nothing to publish in %s" % source)
    (stage / ".gitattributes").write_text("* -text\n")          # bytes go up exactly as they are

    git("add", "-A", "--", game, ".gitattributes", cwd=stage)          # another game's media is not here and stays as it is
    changed = [line for line in git("status", "--porcelain", "--no-renames", cwd=stage).splitlines() if line.strip()]
    if not changed:
        print("nothing changed: the store already has these %d files" % count)
        return 0
    added = sum(1 for line in changed if line[0] == "A")
    removed = sum(1 for line in changed if line[0] == "D")
    edited = len(changed) - added - removed
    summary = "%s media: %d new, %d changed, %d removed" % (game, added, edited, removed)
    print(summary)
    for line in changed[:20]:
        print("  ", line)
    if len(changed) > 20:
        print("   ... and %d more" % (len(changed) - 20))
    message = (note + "\n\n" + summary) if note else summary
    git("-c", "user.name=media", "-c", "user.email=media@localhost", "commit", "-q", "-m", message, cwd=stage)
    print("sending...")
    run("git", "push", "-q", "origin", "main", cwd=stage)
    print("done: installed copies pick it up the next time they start")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
