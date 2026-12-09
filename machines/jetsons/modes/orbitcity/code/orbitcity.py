"""Orbit City Multiball: the wizard mode for lighting all seven characters, as the playfield promises.

PARK THE CARS: the scoop and the saucer each take a ball and keep it, and a
new ball is served. With both parked, all three are let go together.

THE CITY TOUR: one shot is lit and it moves across the playfield, left to
right. Each is a jackpot multiplied by the balls in play, so keeping all three
alive is worth three times as much. A whole tour is a super jackpot and turns
the tour round. It lasts until one ball is left.

A drain while parking lets the parked balls go; the next ball starts the
parking again.
"""
from pincore.staged import Stage, StagedMode

TOUR = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
PARKS = {"scoop": "bd_scoop", "saucer": "bd_saucer"}
PARKED, JACKPOT, SUPER = 5000000, 4000000, 30000000


class Park(Stage):
    title = "PARK THE CARS"
    goal = "PARK A BALL IN THE SCOOP AND ONE IN THE SAUCER"

    def start(self):
        self.mode.machine.events.post("orbitcity_parking_open")
        self._show()

    def _empty(self):
        devices = self.mode.machine.ball_devices
        return [shot for shot, device in PARKS.items() if not devices[device].balls]

    def _show(self):
        self.light(*self._empty())

    def _go(self):
        self.mode.machine.events.post("orbitcity_multiball_start")
        self.done()

    def parked(self, total):
        """A ball has been kept. Serve another, or with both kept, let them all go."""
        self.jackpot(PARKED)
        if total >= len(PARKS):
            self.light()
            self.say(goal="BOTH PARKED  -  HERE THEY COME")
            self.mode.machine.playfield.add_ball(player_controlled=False)      # the third ball, from the trough
            # the parked two a moment later, so the second has settled where it was parked
            self.mode.delay.add(1000, self._go, "orbitcity_go")
            return
        self.mode.machine.playfield.add_ball(player_controlled=False)
        self._show()
        self.say(goal="ONE PARKED  -  PARK THE OTHER IN THE %s" % " OR ".join(s.upper() for s in self._empty()))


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
    blurb = "Park two balls, then tour the city with three."
    color = "73e6eb"
    voice = "cheer"
    music = "music_bed_1"
    multiball = "mb_orbitcity"
    resumes = 1
    stages = (Park, Tour)

    def mode_start(self, **kwargs):
        self.add_mode_event_handler("ball_hold_bh_orbitcity_held_ball", self._parked)
        super().mode_start(**kwargs)

    def _parked(self, total_balls_held=0, **kwargs):
        if isinstance(self.stage, Park):
            self.stage.parked(total_balls_held)