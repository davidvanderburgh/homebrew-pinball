"""Episode: Orbitty: fixing everything in the house at once.

Three stages; the middle one is drawn from two, so two plays differ.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Repairs(StagedMode):
    title = "REPAIR JOB"
    blurb = "Fix everything in the house at once."
    color = "ff9433"
    voice = "orbitty"
    music = "music_bed_7"
    stages = (
        order("FIX IT", "CAPTIVE BALL, THEN THE SAUCER", ("captive", "saucer")),
        (collect("SPARE PARTS", "THE ORBITS AND THE RAMP", ORBITS + ("ramp",), need=4, points=900000),
         rush("OVERDRIVE", "EVERYTHING, FAST", EVERY, seconds=18)),
        finish("GOOD AS NEW", "THE SCOOP TO SWITCH IT ON", "scoop", times=3),
    )