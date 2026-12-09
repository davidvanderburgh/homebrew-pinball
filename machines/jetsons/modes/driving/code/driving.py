"""Jane, the alternate: a driving lesson nobody forgets.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Driving(StagedMode):
    title = "DRIVING LESSON"
    blurb = "A driving lesson nobody will forget."
    color = "ff8ad1"
    voice = "jane"
    music = "music_bed_2"
    stages = (
        order("STARTING OUT", "RAMP, LOOP, RIGHT ORBIT", ("ramp", "loop", "orbit_right")),
        (rush("OPEN ROAD", "THE ORBITS, AS MANY AS YOU CAN", ORBITS, seconds=20, points=1000000),
         each("THREE POINT TURN", "CAPTIVE BALL, RAMP AND SAUCER ONCE EACH", ("captive", "ramp", "saucer"))),
        finish("PARKED", "THE SCOOP TO STOP", "scoop", times=2),
    )