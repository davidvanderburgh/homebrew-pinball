"""The wizard mode for lighting all seven characters, as the playfield promises.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class OrbitCity(StagedMode):
    title = "ORBIT CITY"
    color = "73e6eb"
    voice = "cheer"
    music = "music_bed_1"
    least = 75000000
    most = 250000000
    resumes = 0
    stages = (
        each("THE WHOLE FAMILY", "EVERY SHOT ONCE", EVERY, points=5000000),
        rush("RUSH HOUR", "EVERYTHING, AS FAST AS YOU CAN", EVERY, seconds=30, points=4000000),
        norepeat("VICTORY LAP", "ANY SHOT, NEVER THE SAME TWICE", EVERY, need=5, points=6000000),
        finish("HOME", "THE SCOOP TO COME HOME", "scoop", times=2),
    )