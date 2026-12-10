"""Send a game's clips, thumbnails and sounds to the private store installed copies sync from.

    python tools/media/publish.py [game]          (publish-media.cmd runs it for the Jetsons)

The cartoon's clips and sounds are not in the public repo. They live in a PRIVATE GitHub repo,
<owner>/homebrew-pinball-media, as one commit that this replaces each time, so the store stays the
size of the media and keeps no history. An installed copy (tools/install/update.ps1) asks that repo
for its file list at every start and downloads what changed, with a read-only key.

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


def main(argv):
    game = argv[0] if argv else "jetsons"
    source = ROOT / "machines" / game
    stage = ROOT / "build" / "media-publish"
    clear(stage)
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

    if subprocess.run(["gh", "repo", "view", STORE], capture_output=True).returncode:
        print("making the private store", STORE)
        run("gh", "repo", "create", STORE, "--private",
            "--description", "Private media for homebrew-pinball. Not public.", quiet=True)
    visibility = run("gh", "repo", "view", STORE, "--json", "visibility", "-q", ".visibility", quiet=True).stdout.strip()
    if visibility != "PRIVATE":
        raise SystemExit("%s is %s, not private: nothing was sent" % (STORE, visibility))

    print("sending %d files, %d MB..." % (count, size // (1024 * 1024)))
    run("git", "init", "-q", "-b", "main", cwd=stage)
    run("git", "add", "-A", cwd=stage)
    run("git", "-c", "user.name=media", "-c", "user.email=media@localhost", "commit", "-q", "-m", "media", cwd=stage)
    run("git", "push", "-q", "--force", "https://github.com/%s.git" % STORE, "main", cwd=stage)
    clear(stage)
    print("done: installed copies pick it up the next time they start")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
