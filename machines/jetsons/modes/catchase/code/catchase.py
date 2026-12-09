"""Astro, the alternate: the cat always gets away.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class CatChase(StagedMode):
    title = "CAT CHASE"
    blurb = "The cat always gets away."
    color = "ffd84d"
    voice = "astro"
    music = "music_bed_5"
    stages = (
        norepeat("ON THE SCENT", "ANY SHOT, NEVER THE SAME TWICE", EVERY, need=3),
        (collect("UP THE TREE", "THE RAMP, THREE TIMES", ("ramp",), need=3, points=1400000),
         hurry("OVER THE FENCE", "THE LEFT ORBIT, QUICK", "orbit_left", seconds=12)),
        finish("NAP TIME", "THE SCOOP TO CURL UP", "scoop", times=2),
    )