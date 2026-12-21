"""Bring the pinHeck emulator in from a pinball-asset-decryptor checkout.

    python tools/stock_sync.py <path to pinball-asset-decryptor>

The emulator that runs Spooky's own game program (core/pinheck_emu) is written and kept up in
pinball-asset-decryptor, under tools/pinheck_emu. This copies it here with its imports renamed, so
the machine needs no second repo. Run it again when the emulator changes there, and commit what
changed. Never edit core/pinheck_emu by hand: the next run would undo it.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "core" / "pinheck_emu"
FILES = ("audio", "av", "board", "games", "i2c", "machine", "pic32", "propgfx", "proplink", "run",
         "tinyfont")
RENAMES = (("from pinball_decryptor.plugins.spooky import p3_video", "from pinheck_emu import p3_video"),
           ("tools.pinheck_emu", "pinheck_emu"))
HEAD = ('"""The pinHeck emulator, copied from pinball-asset-decryptor (tools/pinheck_emu) by\n'
        'tools/stock_sync.py. Do not edit here: change it there and copy it again."""\n')


def main(pad):
    pad = Path(pad)
    src = pad / "tools" / "pinheck_emu"
    if not (src / "pic32.py").is_file():
        raise SystemExit("no tools/pinheck_emu in %s" % pad)
    DEST.mkdir(parents=True, exist_ok=True)
    wanted = {name + ".py": src / (name + ".py") for name in FILES}
    wanted["p3_video.py"] = pad / "pinball_decryptor" / "plugins" / "spooky" / "p3_video.py"
    changed = []
    for name, path in wanted.items():
        text = path.read_text(encoding="utf-8")
        for old, new in RENAMES:
            text = text.replace(old, new)
        dest = DEST / name
        if not dest.is_file() or dest.read_text(encoding="utf-8") != text:
            dest.write_text(text, encoding="utf-8", newline="\n")
            changed.append(name)
    init = DEST / "__init__.py"
    if not init.is_file() or init.read_text(encoding="utf-8") != HEAD:
        init.write_text(HEAD, encoding="utf-8", newline="\n")
    print("changed: " + (", ".join(changed) or "nothing"))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
