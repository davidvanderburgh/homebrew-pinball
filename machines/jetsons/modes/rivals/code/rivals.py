"""Spacely vs Cogswell: the three-ball multiball after three characters.

BOARD MEETING: lock a ball with each boss, Spacely's scoop and Cogswell's saucer.

Then the two bosses each own a side of the playfield: Spacely the left (scoop,
captive ball, left orbit), Cogswell the right (saucer, right orbit, Elroy's
loop). Only the side of the boss who is behind is lit, so jackpots alternate
left, right, left. Each one in a row is worth more (up to six times); a shot
at the side that is not lit hands the round to the other boss and the run
starts again. At three in a row the ramp lights for the MERGER, a super
jackpot of the whole run. It lasts until one ball is left.
"""
from pincore.staged import Stage, StagedMode
from pincore.stages import park

SIDES = {"SPACELY": ("scoop", "captive", "orbit_left"), "COGSWELL": ("saucer", "orbit_right", "loop")}
JACKPOT, MERGER, TOP = 2000000, 5000000, 6


class TugOfWar(Stage):
    title = "PRICE WAR"
    goal = "EITHER SIDE TO START THE FIGHT"

    def start(self):
        self.memory.setdefault("side", "")        # the boss whose side is lit; none yet: both are
        self.memory.setdefault("run", 0)
        self._show()

    def _show(self):
        side, run = self.memory["side"], self.memory["run"]
        lit = list(SIDES[side]) if side else [s for shots in SIDES.values() for s in shots]
        if run >= 3:
            lit.append("ramp")
        self.light(*lit, hot=("ramp",) if run >= 3 else ())      # the merger is the big one: it flashes, the sides are steady
        if side:
            goal = "%s'S SIDE: THE %s" % (side, "LEFT" if side == "SPACELY" else "RIGHT")
            if run >= 3:
                goal += "  -  OR THE RAMP TO MERGE"
            self.say(goal=goal, stat="%dX IN A ROW" % run)
        else:
            self.say(goal=self.goal, stat="")

    def shot(self, name):
        memory = self.memory
        side, run = memory["side"], memory["run"]
        if name == "ramp":
            if run >= 3:
                self.jackpot(MERGER * run, big=True)
                memory["run"], memory["side"] = 0, ""
        else:
            owner = next((boss for boss, shots in SIDES.items() if name in shots), None)
            if owner is None:
                return
            other = "COGSWELL" if owner == "SPACELY" else "SPACELY"
            if not side or owner == side:
                memory["run"] = min(run + 1, TOP)
                self.jackpot(JACKPOT * memory["run"])
                memory["side"] = other
            else:                                  # the same boss twice: the run is over
                memory["run"] = 0
                self.trouble()
        self._show()


class Rivals(StagedMode):
    title = "SPACELY VS COGSWELL"
    blurb = "Three balls. Left, right, left to keep the bosses even."
    color = "ffd84d"
    voice = "cheer"
    music = "music_bed_4"
    multiball = "mb_rivals"
    resumes = 1
    stages = (park("BOARD MEETING", "LOCK A BALL WITH EACH BOSS: THE SCOOP AND THE SAUCER", ("scoop", "saucer"),
                   points=3000000), TugOfWar)