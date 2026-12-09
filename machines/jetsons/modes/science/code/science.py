"""Episode: Elroy: building something clever for the science fair.

Three stages; the middle one is drawn from two, so two plays differ.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Science(StagedMode):
    title = "SCIENCE FAIR"
    blurb = "Build the winning entry for the science fair."
    color = "73e6eb"
    voice = "elroy"
    music = "music_bed_4"
    stages = (
        collect("GATHER PARTS", "THE LOOP AND THE CAPTIVE BALL", ("loop", "captive"), need=3),
        (order("WIRE IT UP", "CAPTIVE BALL, RAMP, LOOP", ("captive", "ramp", "loop")),
         hurry("BLAST OFF", "THE RAMP BEFORE IT FIZZLES", "ramp", seconds=15)),
        finish("FIRST PRIZE", "THE SCOOP TO SHOW IT OFF", "scoop", times=2),
    )