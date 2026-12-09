"""Episode: Rosie: cleaning every room before the family gets home.

Three stages; the middle one is drawn from two, so two plays differ.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Cleaning(StagedMode):
    title = "SPRING CLEANING"
    blurb = "Clean every room before the family gets home."
    color = "7bd96a"
    voice = "rosie"
    music = "music_bed_6"
    stages = (
        each("EVERY ROOM", "CLEAN EVERY SHOT ONCE", ("captive", "orbit_left", "ramp", "loop", "orbit_right")),
        (norepeat("DUST BUNNIES", "ANY SHOT, NEVER THE SAME TWICE", EVERY, need=4),
         hurry("COMPANY IS COMING", "THE SAUCER BEFORE THEY ARRIVE", "saucer", seconds=15)),
        finish("SPOTLESS", "THE SCOOP TO PUT YOUR FEET UP", "scoop", times=2),
    )