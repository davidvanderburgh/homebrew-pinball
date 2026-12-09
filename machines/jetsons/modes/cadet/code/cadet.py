"""Elroy, the alternate: a day at space cadet school.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Cadet(StagedMode):
    title = "SPACE CADET"
    blurb = "A big day at space cadet school."
    color = "73e6eb"
    voice = "elroy"
    music = "music_bed_4"
    stages = (
        each("ROLL CALL", "BOTH ORBITS AND THE LOOP ONCE EACH", ORBITS + ("loop",)),
        (order("COUNTDOWN", "LOOP, RAMP, SAUCER", ("loop", "ramp", "saucer")),
         rush("ZERO GRAVITY", "EVERY SHOT FLOATS", EVERY, seconds=18)),
        finish("TOP OF THE CLASS", "THE SCOOP FOR A GOLD STAR", "scoop", times=2),
    )