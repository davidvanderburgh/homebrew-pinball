"""Episode: The Space Car. George test-drives a new car, and it goes wrong.

Stage 1  Test drive: orbits build speed.
Stage 2  one of: Cops on your tail / Traffic jam.
Stage 3  Park it: the scoop pays the episode's value times the speed.
"""
from pincore.staged import Stage, StagedMode

ORBITS = ("orbit_left", "orbit_right")
EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")
TOP_SPEED = 5
QUICK = 6.0          # seconds: an orbit this soon after the last counts double


def mph(memory):
    return "SPEED %d00 MPH" % memory.get("speed", 0)


class TestDrive(Stage):
    title = "TEST DRIVE"
    goal = "SHOOT THE ORBITS TO BUILD SPEED"

    def start(self):
        self.memory.setdefault("speed", 0)
        self.last = None
        self.light(*ORBITS)
        self.say(stat=mph(self.memory))

    def shot(self, name):
        if name not in ORBITS:
            return
        now = self.mode.machine.clock.get_time()
        quick = self.last is not None and now - self.last <= QUICK
        self.last = now
        self.memory["speed"] = min(TOP_SPEED, self.memory["speed"] + (2 if quick else 1))
        self.build(1600000 if quick else 800000)
        self.pay(200000)
        self.say(stat=mph(self.memory),
                 goal="FASTER! ORBITS IN A ROW COUNT DOUBLE" if not quick else "DOUBLE SPEED!")
        if self.memory["speed"] >= TOP_SPEED:
            self.done()


class Cops(Stage):
    title = "COPS ON YOUR TAIL"
    goal = "ANY SHOT, BUT NEVER THE SAME ONE TWICE"
    NEEDED = 4

    def start(self):
        self.made = 0
        self.last = None
        self.light(*EVERY)

    def shot(self, name):
        if name == self.last:
            self.mode.value //= 2
            self.say(goal="PULLED OVER! VALUE HALVED. SHOOT ANOTHER SHOT")
            return
        self.last = name
        self.made += 1
        self.build(1200000)
        self.pay(200000)
        self.light(*(s for s in EVERY if s != name))
        self.say(goal="LOSE THE COPS: %d MORE, NOT THE SAME SHOT" % (self.NEEDED - self.made))
        if self.made >= self.NEEDED:
            self.done()


class TrafficJam(Stage):
    title = "TRAFFIC JAM"
    goal = "ONLY THE RAMP AND THE LOOP ARE OPEN"
    seconds = 20
    OPEN = ("ramp", "loop")
    NEEDED = 4

    def start(self):
        self.made = 0
        self.light(*self.OPEN)

    def shot(self, name):
        if name not in self.OPEN:
            return
        self.made += 1
        self.build(1800000)
        self.pay(200000)
        if self.made >= self.NEEDED:
            self.done()


class ParkIt(Stage):
    title = "PARK IT"
    goal = "SHOOT THE SCOOP TO PARK AND COLLECT"

    def start(self):
        self.light("scoop")
        self.say(stat="%s  =  %dX" % (mph(self.memory), max(1, self.memory.get("speed", 1))))

    def shot(self, name):
        if name == "scoop":
            self.mode.win(self.mode.value * max(1, self.memory.get("speed", 1)))


class SpaceCar(StagedMode):
    title = "THE SPACE CAR"
    blurb = "George test-drives a new car. It does not go well."
    color = "ff6b5a"
    voice = "george"
    music = "music_bed_1"
    stages = (TestDrive, (Cops, TrafficJam), ParkIt)
