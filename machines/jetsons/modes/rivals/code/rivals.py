"""Mini-wizard after five characters: the two bosses fight it out, left side against right.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Rivals(StagedMode):
    title = "SPACELY VS COGSWELL"
    color = "ffd84d"
    voice = "cheer"
    music = "music_bed_4"
    least = 40000000
    most = 120000000
    resumes = 0
    stages = (
        order("ROUND ONE", "LEFT, THEN RIGHT, THEN LEFT", ("orbit_left", "orbit_right", "captive", "saucer"), points=3000000),
        rush("PRICE WAR", "EVERY SHOT UNDERCUTS THE OTHER", EVERY, seconds=25, points=3000000),
        finish("MERGER", "THE SCOOP TO SIGN", "scoop", times=2),
    )