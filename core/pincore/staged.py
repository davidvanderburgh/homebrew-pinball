"""A mode made of stages, for every game.

A game's episode is a StagedMode subclass that lists its stages:

    class SpaceCar(StagedMode):
        title = "THE SPACE CAR"
        stages = (TestDrive, (Cops, TrafficJam), ParkIt)

An entry is one Stage class, or a tuple of them: a pool, of which one is
drawn each time the episode is played. That draw is what makes two plays of
the same episode differ.

What the base does, so an episode holds only its own rules:
  - runs the stages in order, with the draw and an optional clock per stage;
  - keeps the episode's value, which stages build and the last stage pays;
  - keeps progress in the player, so a drain restarts the episode at the
    stage reached (`resumes` times, once by default), then it is lost;
  - turns the game's shots into `stage.shot(name)` calls and lights the
    shots a stage asks for;
  - keeps the HUD's player values up to date (episode_title, episode_goal ...).

A game declares its shots once, in its base mode (`mode_settings: shots:`),
and posts `shot_<name>` when one is made. Nothing here names a switch.
"""
from mpf.core.mode import Mode

from pincore.dice import dice
from pincore.shaker import listen as shaker_listen, shake

#: the game mode that declares the shots
BASE_MODE = "base"
#: player values the HUD reads, and what they are between episodes
HUD = {"episode_on": 0, "episode_title": "", "episode_stage": 0, "episode_stages": 0,
       "episode_stage_title": "", "episode_goal": "", "episode_value": 0,
       "episode_time": -1, "episode_stat": "", "episode_lit": ""}


class Stage:

    """One stage of an episode. Subclass it and write start() and shot()."""

    title = ""
    goal = ""          # one line telling the player what to shoot
    seconds = 0        # a clock for the stage; 0 for none

    def __init__(self, mode):
        self.mode = mode
        self.memory = mode.memory      # kept for the whole episode, over drains too

    def start(self):
        """The stage begins: light shots, set the goal."""

    def shot(self, name):
        """A shot was made."""

    def timeout(self):
        """The clock ran out. The stage ends unless this is overridden."""
        self.mode.next_stage()

    # what a stage may do
    def light(self, *shots):
        self.mode.light(shots)

    def build(self, points):
        """Add to the episode's value, paid at the end."""
        self.mode.value += points

    def pay(self, points):
        """Score now."""
        self.mode.player["score"] += points

    def say(self, goal=None, stat=None):
        """Change the HUD's goal line or the episode's own figure (speed, health ...)."""
        if goal is not None:
            self.mode.player["episode_goal"] = goal
        if stat is not None:
            self.mode.player["episode_stat"] = stat

    def done(self):
        self.mode.next_stage()


class StagedMode(Mode):

    """An episode: stages in order, some drawn from a pool."""

    title = ""
    color = "ffd84d"   # this episode's dot beside the score of a player who has won it
    stages = ()
    resumes = 1        # how many drains the episode survives

    def mode_init(self):
        shaker_listen(self.machine)
        self.stage = None
        self._left = 0
        self._lit = ()
        # a drain ends the mode; the next ball picks the episode up again
        self.machine.events.add_handler("ball_started", self._resume)

    # ---- the player's copy of the episode ----
    def _key(self, what):
        return "%s_%s" % (self.name, what)

    @property
    def state(self):
        return self.player[self._key("state")] or ""

    @state.setter
    def state(self, value):
        self.player[self._key("state")] = value

    @property
    def value(self):
        return self.player[self._key("value")] or 0

    @value.setter
    def value(self, points):
        self.player[self._key("value")] = int(points)
        self.player["episode_value"] = int(points)

    @property
    def memory(self):
        key = self._key("memory")
        if not isinstance(self.player[key], dict):
            self.player[key] = {}
        return self.player[key]

    @property
    def shots(self):
        return self.machine.modes[BASE_MODE].config.get("mode_settings", {}).get("shots", {})

    # ---- running ----
    def _resume(self, **kwargs):
        if self.machine.game and self.machine.game.player and not self.active:
            self.player = self.machine.game.player
            if self.state == "running":
                self.start()

    def mode_start(self, **kwargs):
        if self.state != "running":
            self.state = "running"
            self.player[self._key("stage")] = 0
            self.player[self._key("picks")] = []
            self.player[self._key("resumes")] = self.resumes
            self.player[self._key("memory")] = {}
            self.value = 0
            self.machine.events.post("episode_started", episode=self.name)
        for name in self.shots:
            self.add_mode_event_handler("shot_" + name, self._shot, shot=name)
        self.player["episode_on"] = 1
        self.player["episode_title"] = self.title
        self.player["episode_stages"] = len(self.stages)
        self.player["episode_value"] = self.value
        self._begin(self.player[self._key("stage")])

    def _pick(self, index):
        """The stage class for this place: the one drawn before, or a new draw."""
        entry = self.stages[index]
        if not isinstance(entry, (tuple, list)):
            return entry
        picks = self.player[self._key("picks")]
        while len(picks) <= index:
            picks.append(None)
        if picks[index] is None:
            picks[index] = dice(self.machine).randrange(len(entry))
        return entry[picks[index]]

    def _begin(self, index):
        self.delay.remove("stage_clock")
        self.player[self._key("stage")] = index
        self.stage = self._pick(index)(self)
        self.player["episode_stage"] = index + 1
        self.player["episode_stage_title"] = self.stage.title
        self.player["episode_goal"] = self.stage.goal
        self._left = self.stage.seconds
        self.player["episode_time"] = self._left if self._left else -1
        self.light(())
        self.stage.start()
        if self._left:
            self.delay.add(1000, self._tick, "stage_clock")
        shake(self.machine, 0.3)                    # a new stage: a short rumble
        self.machine.events.post("episode_stage_started", episode=self.name, stage=index + 1,
                                 turn=type(self.stage).__name__)

    def _tick(self):
        self._left -= 1
        self.player["episode_time"] = self._left
        if self._left > 0:
            self.delay.add(1000, self._tick, "stage_clock")
        else:
            self.player["episode_time"] = -1
            self.stage.timeout()

    def _shot(self, shot, **kwargs):
        if self.stage:
            self.stage.shot(shot)

    def next_stage(self):
        index = self.player[self._key("stage")] + 1
        if index >= len(self.stages):
            self.win()
        else:
            self._begin(index)

    def win(self, award=0):
        """The episode is won; `award` is scored now."""
        self.player["score"] += int(award)
        self.state = "won"
        self.player["episodes_won"] = (self.player["episodes_won"] or 0) + 1
        done = [c for c in str(self.player["episodes_done"] or "").split(",") if c]
        self.player["episodes_done"] = ",".join(done + [self.color])
        shake(self.machine, 1.2)                    # an episode won: a long one
        self.machine.events.post("episode_won", episode=self.name, award=int(award))
        self.stop()

    def light(self, shots):
        """Light these shots and no others."""
        for name, spec in self.shots.items():
            lamp = self.machine.lights.get(spec.get("light")) if spec.get("light") else None
            if not lamp:
                continue
            if name in shots:
                lamp.color("white", key=self.name, priority=self.priority)
            else:
                lamp.remove_from_stack_by_key(self.name)
        self._lit = tuple(shots)
        if self.player:
            self.player["episode_lit"] = ",".join(shots)

    def mode_stop(self, **kwargs):
        self.light(())
        self.stage = None
        if self.state == "running":           # the ball drained mid-episode
            left = self.player[self._key("resumes")] or 0
            if left > 0:
                self.player[self._key("resumes")] = left - 1
            else:
                self.state = "lost"
                self.machine.events.post("episode_lost", episode=self.name)
        for key, blank in HUD.items():
            self.player[key] = blank
