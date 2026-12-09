"""Judy, the alternate: keeping a diary away from a little brother.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Diary(StagedMode):
    title = "DEAR DIARY"
    blurb = "Keep the diary away from a nosy little brother."
    color = "b08cff"
    voice = "judy"
    music = "music_bed_3"
    stages = (
        collect("WRITE IT DOWN", "THE LOOP AND THE RAMP", ("loop", "ramp"), need=3),
        (hurry("HE HAS THE DIARY", "THE RAMP BEFORE HE READS IT", "ramp", seconds=15),
         norepeat("CHASE", "ANY SHOT, NEVER THE SAME TWICE", EVERY, need=3)),
        finish("LOCKED AWAY", "THE SAUCER TO HIDE IT", "saucer", times=2),
    )