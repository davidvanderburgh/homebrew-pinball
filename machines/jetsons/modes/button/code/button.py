"""George, the alternate: a hard day pushing one button at work.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Button(StagedMode):
    title = "PUSH THE BUTTON"
    blurb = "One button, one very long day at the office."
    color = "ff6b5a"
    voice = "george"
    music = "music_bed_1"
    stages = (
        collect("CLOCK IN", "THE CAPTIVE BALL IS THE BUTTON", ("captive",), need=3, points=1400000),
        (hurry("THE BOSS IS COMING", "THE SAUCER BEFORE HE ARRIVES", "saucer", seconds=15),
         norepeat("LOOK BUSY", "ANY SHOT, NEVER THE SAME TWICE", EVERY, need=4)),
        finish("QUITTING TIME", "THE SCOOP TO GO HOME", "scoop", times=2),
    )