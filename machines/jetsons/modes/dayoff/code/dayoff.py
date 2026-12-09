"""Rosie, the alternate: a day off that keeps getting interrupted.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class DayOff(StagedMode):
    title = "THE DAY OFF"
    blurb = "A day off that keeps getting interrupted."
    color = "7bd96a"
    voice = "rosie"
    music = "music_bed_6"
    stages = (
        collect("FEET UP", "THE SAUCER AND THE CAPTIVE BALL", ("saucer", "captive"), need=3),
        (rush("THE DOORBELL", "ANSWER EVERYTHING", EVERY, seconds=20),
         order("ONE LAST CHORE", "LEFT ORBIT, LOOP, RIGHT ORBIT", ("orbit_left", "loop", "orbit_right"))),
        finish("PEACE AT LAST", "THE SCOOP TO SWITCH OFF", "scoop", times=2),
    )