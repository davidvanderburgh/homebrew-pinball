"""One source of chance for a whole machine.

Every draw a game makes (which turn a stage takes, which episodes are
offered) comes from here, so a game played from the same seed with the same
switch presses plays out the same. The seed is logged at the first draw; set
PINBALL_SEED to play that game again.
"""
import logging
import os
import random
import time


def dice(machine):
    """The machine's random source."""
    found = getattr(machine, "pincore_dice", None)
    if found is None:
        seed = int(os.environ.get("PINBALL_SEED") or time.time() * 1000) & 0xFFFFFFFF
        logging.getLogger("pincore").info("dice seed %d", seed)
        found = machine.pincore_dice = random.Random(seed)
    return found


def seed(machine, value):
    """Start the machine's draws again from a known seed (tests, replays)."""
    machine.pincore_dice = random.Random(value)
    return machine.pincore_dice
