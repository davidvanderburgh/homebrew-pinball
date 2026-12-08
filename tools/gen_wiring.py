"""Write a first wiring_fast.yaml for a game from its devices.yaml.

    python tools/gen_wiring.py jetsons

A placeholder plan so a game runs on virtual hardware before any board is
bought: every switch, coil and light gets the next free pin, in the order
devices.yaml lists them. Run it once for a new game. After the real harness
is wired, wiring_fast.yaml is edited by hand and this is never run again
(it refuses to overwrite a file that no longer says PROVISIONAL).
"""
import sys
from pathlib import Path

from ruamel.yaml import YAML

ROOT = Path(__file__).resolve().parent.parent

HEAD = """#config_version=6

# Which FAST board pin each part is on, and how hard each coil fires.
#
# PROVISIONAL: made by tools/gen_wiring.py. The boards are not bought and the
# harness is not measured. Fix the numbers when the boards are on the bench;
# nothing else in the game changes. Remove this paragraph then.
#
# Plan: FAST Neuron, one I/O loop, one expansion board for the lights
#   cab  FP-I/O-0024  24 switches              cabinet and coin door
#   pf1  FP-I/O-3208  32 switches, 8 drivers   lower playfield
#   pf2  FP-I/O-1616  16 switches, 16 drivers  upper playfield
#   exp  FP-EXP-0071  serial RGB lights, 4 servos (the Orbitty topper)

hardware:
  platform: fast

fast:
  net:
    controller: neuron
    port: auto
    io_loop:
      cab: {model: FP-I/O-0024, order: 1}
      pf1: {model: FP-I/O-3208, order: 2}
      pf2: {model: FP-I/O-1616, order: 3}
  exp:
    port: auto
    boards:
      exp:
        model: FP-EXP-0071
        led_ports:
          - {port: 1, count: 64, type: ws2812}
"""

CAB = ("s_start", "s_launch", "s_flipper_left", "s_flipper_right", "s_tilt", "s_coin",
       "s_door_open", "s_service_")
PULSE = (("flipper", 25), ("hold", None), ("sling", 15), ("pop", 15), ("shaker", 100),
         ("knocker", 15))


class Pins:
    def __init__(self, *boards):
        self.boards = [[name, size, 0] for name, size in boards]

    def take(self):
        for board in self.boards:
            if board[2] < board[1]:
                board[2] += 1
                return "%s-%d" % (board[0], board[2] - 1)
        raise SystemExit("the board plan is out of pins")


def main(game):
    folder = ROOT / "machines" / game / "config"
    out = folder / "wiring_fast.yaml"
    if out.is_file() and "PROVISIONAL" not in out.read_text():
        raise SystemExit("%s is hand-wired now; not overwriting it" % out)
    devices = YAML(typ="safe").load((folder / "devices.yaml").read_text())
    lines = [HEAD, "switches:"]
    cab, field = Pins(("cab", 24)), Pins(("pf1", 32), ("pf2", 16))
    for name in devices.get("switches", {}):
        pins = cab if name.startswith(CAB) and not name.endswith("_eos") else field
        lines.append("  %s: {number: %s}" % (name, pins.take()))
    lines += ["", "coils:"]
    drivers = Pins(("pf1", 8), ("pf2", 16))
    for name in devices.get("coils", {}):
        extra = ", default_pulse_ms: 20"
        for word, ms in PULSE:
            if word in name:
                extra = ", default_pulse_ms: %d" % ms if ms else ""
        if name.endswith("_hold"):
            extra = ", allow_enable: true"
        lines.append("  %s: {number: %s%s}" % (name, drivers.take(), extra))
    lines += ["", "lights:"]
    for n, name in enumerate(devices.get("lights", {}), 1):
        lines.append("  %s: {number: exp-1-%d, subtype: led, type: rgb}" % (name, n))
    out.write_text("\n".join(lines) + "\n", newline="\n")
    print(out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "jetsons")
