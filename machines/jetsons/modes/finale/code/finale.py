"""Season Finale: the last wizard mode, for winning every episode of every character.

PLACES, EVERYONE: lock a ball in the scoop and one in the saucer. Then a three-ball multiball in three acts.
CAST CALL: each of the seven shots once, a jackpot each.
THE BIG NUMBER: 25 seconds with every shot lit, each worth a jackpot for every ball in play.
CURTAIN CALL: the captive ball, for the biggest award in the game.
Down to one ball before the curtain, it ends with what was scored.
"""
from pincore.staged import Stage, StagedMode
from pincore.stages import park

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
CAST, NUMBER, CURTAIN = 10000000, 3000000, 100000000


class CastCall(Stage):
    title = "CAST CALL"
    goal = "EVERY SHOT ONCE: THE WHOLE CAST"

    def start(self):
        self.memory.setdefault("left", list(EVERY))
        self._show()

    def _show(self):
        self.light(*self.memory["left"])
        self.say(goal="%s  -  %d TO GO" % (self.goal, len(self.memory["left"])))

    def shot(self, name):
        left = self.memory["left"]
        if name not in left:
            return
        left.remove(name)
        self.jackpot(CAST)
        if left:
            self._show()
        else:
            self.done()


class BigNumber(Stage):
    title = "THE BIG NUMBER"
    goal = "EVERYTHING IS LIT"
    seconds = 25

    def start(self):
        self.light(*EVERY)
        self.say(goal="%s  -  JACKPOT X %d BALLS" % (self.goal, self.balls()))

    def shot(self, name):
        self.jackpot(NUMBER * self.balls())
        self.say(goal="%s  -  JACKPOT X %d BALLS" % (self.goal, self.balls()))


class CurtainCall(Stage):
    title = "CURTAIN CALL"
    goal = "THE CAPTIVE BALL FOR THE CURTAIN CALL"

    def start(self):
        self.light("captive")

    def shot(self, name):
        if name == "captive":
            self.jackpot(CURTAIN, big=True)
            self.done()


class Finale(StagedMode):
    title = "SEASON FINALE"
    blurb = "Every episode won. Three balls, three acts."
    color = "ff5ac8"
    voice = "cheer"
    music = "music_bed_7"
    multiball = "mb_finale"
    resumes = 1
    stages = (park("PLACES, EVERYONE", "LOCK A BALL IN THE SCOOP AND ONE IN THE SAUCER", ("scoop", "saucer"),
                   points=5000000), CastCall, BigNumber, CurtainCall)