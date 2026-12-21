"""Write the MPF config the original game runs under (core/pincore/stock.py).

    python tools/stock.py jetsons            -> build/jetsons/config/stock.yaml

It is the new game's own switches, coils and lights on the same board pins, and nothing else: no
rules, no ball handling, no flippers or slingshots of MPF's own, and no tags, so nothing in MPF
answers a switch. The original program decides everything; MPF only carries it to the boards.
tools/run.py writes this each time before it starts the original game.
"""
import sys
from pathlib import Path

from ruamel.yaml import YAML

from assemble import ROOT, assemble

PARTS = ("switches", "coils", "lights")


def has_stock(game):
    return (ROOT / "machines" / game / "stock.yaml").is_file()


def config(game):
    yaml = YAML(typ="safe")
    folder = ROOT / "machines" / game / "config"
    devices = yaml.load((folder / "devices.yaml").read_text(encoding="utf-8"))
    wiring = yaml.load((folder / "wiring_fast.yaml").read_text(encoding="utf-8"))
    out = {key: value for key, value in wiring.items() if key not in PARTS}      # the boards themselves
    for part in PARTS:
        named, wired = devices.get(part) or {}, wiring.get(part) or {}
        out[part] = {}
        for name in list(named) + [n for n in wired if n not in named]:
            entry = {**(named.get(name) or {}), **(wired.get(name) or {})}
            if part != "lights":                    # the shows in the machine folder name lights by tag
                entry.pop("tags", None)
            if part == "coils":
                entry["allow_enable"] = True        # the original program holds what it likes; stock.py watches it
            out[part][name] = entry
    # MPF wants a playfield, and a playfield wants a place balls come from. It gets the new game's own (the
    # shooter lane) with its switch and no coil, so MPF counts the ball there and never moves it.
    source = devices["playfields"]["playfield"]["default_source_device"]
    out["ball_devices"] = {"bd_stock": {"ball_switches": devices["ball_devices"][source]["ball_switches"],
                                        "mechanical_eject": True}}
    out["playfields"] = {"playfield": {"tags": "default", "default_source_device": "bd_stock"}}
    out["mpf"] = {"report_crashes": "never"}
    # MPF opens this port whatever it is told; the new game's (5051) may be in use by a copy still closing.
    out["bcp"] = {"servers": {"url_style": {"port": 5062}}}
    out["custom_code"] = ["pincore.stock.Stock"]
    return out


def write(game, folder=None):
    folder = Path(folder) if folder else assemble(game)
    path = folder / "config" / "stock.yaml"
    yaml = YAML()
    yaml.default_flow_style = False
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("#config_version=6\n\n# Written by tools/stock.py: do not edit.\n\n")
        yaml.dump(config(game), f)
    return path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(write(sys.argv[1]))
