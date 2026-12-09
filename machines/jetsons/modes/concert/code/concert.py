"""Episode: Judy: getting to the front row of a pop concert.

Three stages; the middle one is drawn from two, so two plays differ.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Concert(StagedMode):
    title = "THE BIG CONCERT"
    blurb = "Front row or bust at the concert of the year."
    color = "b08cff"
    voice = "judy"
    music = "music_bed_3"
    stages = (
        order("GET BACKSTAGE", "LEFT ORBIT, RAMP, RIGHT ORBIT", ("orbit_left", "ramp", "orbit_right")),
        (norepeat("DODGE DAD", "ANY SHOT, NEVER THE SAME TWICE", EVERY, need=3),
         rush("DANCE FLOOR", "THE LOOP AND THE ORBITS", ("loop",) + ORBITS, seconds=20)),
        finish("FRONT ROW", "THE SAUCER FOR THE ENCORE", "saucer", times=2),
    )