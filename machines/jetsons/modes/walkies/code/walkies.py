"""Episode: Astro: a walk on the treadmill that never slows down.

Three stages; the middle one is drawn from two, so two plays differ.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Walkies(StagedMode):
    title = "WALKIES"
    blurb = "A walk on the treadmill that never slows down."
    color = "ffd84d"
    voice = "astro"
    music = "music_bed_5"
    stages = (
        rush("TREADMILL", "KEEP RUNNING: THE ORBITS", ORBITS, seconds=20, points=1000000),
        (each("CHASE THE CAT", "EVERY SHOT ONCE", ("captive", "ramp", "loop", "saucer")),
         collect("FETCH", "THE RAMP, THREE TIMES", ("ramp",), need=3, points=1400000)),
        finish("GOOD BOY", "THE SCOOP FOR A TREAT", "scoop", times=2),
    )