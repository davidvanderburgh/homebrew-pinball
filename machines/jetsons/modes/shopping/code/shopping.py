"""Episode: Jane: a shopping trip that gets out of hand.

Three stages; the middle one is drawn from two, so two plays differ.
"""
from pincore.staged import StagedMode
from pincore.stages import collect, each, finish, hurry, norepeat, order, rush

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
ORBITS = ("orbit_left", "orbit_right")


class Shopping(StagedMode):
    title = "SHOPPING SPREE"
    blurb = "A quick trip to the shops gets out of hand."
    color = "ff8ad1"
    voice = "jane"
    music = "music_bed_2"
    stages = (
        collect("FILL THE CART", "SHOOT THE RAMP OR THE LOOP", ("ramp", "loop"), need=3),
        (hurry("THE SALE", "THE SAUCER BEFORE THE SALE ENDS", "saucer", seconds=15),
         rush("BARGAIN BIN", "EVERY SHOT IS A BARGAIN", EVERY, seconds=20)),
        finish("CHECK OUT", "THE SCOOP TO PAY", "scoop", times=2),
    )