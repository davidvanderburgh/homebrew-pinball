"""Jet Screamer Live: the multiball that playing both of the others lights, as the playfield says.

SOUND CHECK: lock one ball, in the scoop or the saucer, and a second is served with it.

Then every shot is lit for a jackpot, any order, each worth more than the last.
Collect all seven and the scoop is the ENCORE: a super jackpot, and the first
encore adds a third ball. Then every shot lights again. It lasts until one
ball is left.
"""
from pincore.staged import Stage, StagedMode
from pincore.stages import park

EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
JACKPOT, STEP, ENCORE = 2000000, 250000, 10000000


class Concert(Stage):
    title = "ON STAGE"
    goal = "EVERY LIT SHOT IS A JACKPOT"

    def start(self):
        self.memory.setdefault("left", list(EVERY))
        self.memory.setdefault("hits", 0)
        self.memory.setdefault("encores", 0)
        self._show()

    def _show(self):
        left = self.memory["left"]
        if left:
            self.light(*left)
            self.say(goal="JACKPOTS  -  %d TO GO FOR THE ENCORE" % len(left), stat="%d JACKPOTS" % self.memory["hits"])
        else:
            self.light("scoop")
            self.say(goal="ENCORE! SUPER JACKPOT AT THE SCOOP", stat="%d JACKPOTS" % self.memory["hits"])

    def shot(self, name):
        memory = self.memory
        if memory["left"]:
            if name not in memory["left"]:
                return
            memory["left"].remove(name)
            memory["hits"] += 1
            self.jackpot(JACKPOT + STEP * memory["hits"])
        elif name == "scoop":
            memory["encores"] += 1
            self.jackpot(ENCORE * memory["encores"], big=True)
            if memory["encores"] == 1:
                self.mode.machine.events.post("jetscreamer_add_a_ball")
            memory["left"] = list(EVERY)
        self._show()


class JetScreamer(StagedMode):
    title = "JET SCREAMER LIVE"
    blurb = "Two balls, every shot a jackpot, and an encore."
    color = "ffffff"
    voice = "cheer"
    music = "music_bed_7"
    multiball = "mb_jetscreamer"
    resumes = 1
    stages = (park("SOUND CHECK", "LOCK A BALL IN THE SCOOP OR THE SAUCER", ("scoop", "saucer"),
                   need=1, points=2000000), Concert)