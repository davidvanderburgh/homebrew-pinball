"""Orbitty, the alternate: hide and seek all over the house.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class HideSeek(StagedMode):
    title = "HIDE AND SEEK"
    blurb = "Hide and seek all over the house."
    color = "ff9433"
    voice = "orbitty"
    music = "music_bed_7"
    stages = (
        each("COUNT TO TEN", "EVERY SHOT ONCE", ("captive", "ramp", "loop", "saucer")),
        (hurry("WARMER", "THE LOOP BEFORE THE TRAIL GOES COLD", "loop", seconds=12),
         collect("COLDER", "THE ORBITS", ORBITS, need=4, points=900000)),
        finish("FOUND YOU", "THE SCOOP TO TAG", "scoop", times=3),
    )