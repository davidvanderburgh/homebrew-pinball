"""Orbit City Multiball: lighting all seven characters starts it, as the playfield promises and as the original did.

Three balls are served as it begins: there is nothing to lock.

THE CITY TOUR: one shot is lit and it moves across the playfield, left to
right. Each is a jackpot multiplied by the balls in play, so keeping all three
alive is worth three times as much. A whole tour is a super jackpot and turns
the tour round. It lasts until one ball is left.
"""
from pincore.staged import Stage, StagedMode

TOUR = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
JACKPOT, SUPER = 4000000, 30000000


class Tour(Stage):
    title = "THE CITY TOUR"
    goal = "FOLLOW THE LIT SHOT ACROSS THE CITY"

    def start(self):
        self.memory.setdefault("at", 0)
        self.memory.setdefault("way", 1)
        self.memory.setdefault("made", 0)
        self.memory.setdefault("tours", 0)
        self._show()

    def _show(self):
        self.light(TOUR[self.memory["at"]])
        self.say(goal="%s  -  JACKPOT X %d BALLS" % (self.goal, self.balls()),
                 stat="%d OF %d THIS TOUR" % (self.memory["made"], len(TOUR)))

    def shot(self, name):
        memory = self.memory
        if name != TOUR[memory["at"]]:
            return
        memory["made"] += 1
        self.jackpot(JACKPOT * self.balls())
        if memory["made"] >= len(TOUR):            # the whole city: a super, and back the other way
            memory["tours"] += 1
            memory["made"] = 0
            memory["way"] = -memory["way"]
            self.jackpot(SUPER * memory["tours"], big=True)
        else:
            memory["at"] = (memory["at"] + memory["way"]) % len(TOUR)
        self._show()


class OrbitCity(StagedMode):
    title = "ORBIT CITY MULTIBALL"
    blurb = "Three balls. Follow the lit shot across the city."
    color = "73e6eb"
    voice = "cheer"
    music = "music_bed_1"
    multiball = "mb_orbitcity"
    resumes = 1
    opens = True       # its balls are served as it starts
    stages = (Tour,)
