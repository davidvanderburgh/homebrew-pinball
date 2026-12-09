"""Mini-wizard after three characters: the concert of the year.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class JetScreamer(StagedMode):
    title = "JET SCREAMER LIVE"
    color = "ffffff"
    voice = "cheer"
    music = "music_bed_7"
    least = 25000000
    most = 75000000
    resumes = 0
    stages = (
        rush("OPENING NUMBER", "EVERY SHOT IS A HIT", EVERY, seconds=25, points=2500000),
        each("THE CHORUS", "EVERY SHOT ONCE", EVERY, points=3000000),
        finish("ENCORE", "THE SCOOP FOR THE ENCORE", "scoop", times=2),
    )