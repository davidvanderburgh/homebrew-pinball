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
  - keeps the HUD's player values up to date (episode_title, episode_goal ...);
  - for a MULTIBALL episode (`multiball` names the MPF multiball in the mode's
    config), pays jackpots as they are made (`stage.jackpot`) and ends the
    episode when play is back to one ball, keeping what was scored.

A game declares its shots once, in its base mode (`mode_settings: shots:`),
and posts `shot_<name>` when one is made. Nothing here names a switch.
"""
from mpf.core.mode import Mode

from pincore.dice import dice
from pincore.hold import held
from pincore.lamps import flash, shade
from pincore.shaker import listen as shaker_listen, shake
from pincore.voice import fx, listen as voice_listen, say

#: the game mode that declares the shots
BASE_MODE = "base"
#: player values the HUD reads, and what they are between episodes
HUD = {"episode_on": 0, "episode_title": "", "episode_stage": 0, "episode_stages": 0,
       "episode_stage_title": "", "episode_goal": "", "episode_value": 0,
       "episode_time": -1, "episode_stat": "", "episode_lit": "", "locks_state": "", "episode_color": ""}


BLINK = 220      # ms a flashing shot lamp is bright, then low


class Stage:

    """One stage of an episode. Subclass it and write start() and shot()."""

    title = ""
    goal = ""          # one line telling the player what to shoot
    seconds = 0        # a clock for the stage; 0 for none
    feed_top = False   # True: an orbit shot is stopped by the up post, so the ball drops to the top lanes and the pops (pincore.post)

    def __init__(self, mode):
        self.mode = mode
        self.memory = mode.memory      # kept for the whole episode, over drains too

    def start(self):
        """The stage begins: light shots, set the goal."""

    def shot(self, name):
        """A shot was made."""

    def tick(self, left):
        """A second of the stage's clock has gone; `left` remain."""

    def timeout(self):
        """The clock ran out. The stage ends unless this is overridden."""
        self.mode.next_stage()

    # what a stage may do
    def light(self, *shots, hot=()):
        """Light these shots. They flash, unless some are worth more (`hot`): then those flash and the rest are steady."""
        self.mode.light(shots, hot)

    def build(self, points):
        """Add to the episode's value, paid at the end. The moment is marked: a flash, and now and then a line."""
        self.mode.value += points
        machine = self.mode.machine
        flash(machine, "insert", self.mode.color, times=1, ms=70)
        say(machine, self.mode.voice, gap=4.0)

    def jackpot(self, points, big=False):
        """Score now and count it in the episode's total: a multiball's jackpot, or a super (`big`)."""
        mode, machine = self.mode, self.mode.machine
        points = int(points) * (mode.player["episode_x"] or 100) // 100          # the episode's multiplier (pincore.picker)
        mode.player["score"] += int(points)
        mode.value += int(points)
        fx(machine, "jackpot" if big else "lit")
        flash(machine, "insert", mode.color, times=5 if big else 2, ms=70)
        shake(machine, 0.8 if big else 0.25)
        say(machine, "bravo" if big else mode.voice, gap=3.0, must=big)
        machine.events.post("episode_jackpot", episode=mode.name, points=int(points), big=big)

    def balls(self):
        """How many balls are in play."""
        game = self.mode.machine.game
        return max(1, game.balls_in_play if game else 1)

    def trouble(self):
        """Something went wrong for the player: a groan and a jolt."""
        say(self.mode.machine, "groan", gap=1.0)
        shake(self.mode.machine, 0.2)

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
    blurb = ""         # one line about it, for the screen where the player chooses
    color = "ffd84d"   # this episode's dot beside the score of a player who has won it, and its light colour
    voice = "cheer"    # the sound group its callouts come from (a character's lines)
    music = ""         # the music it plays, by sound name; none keeps what is playing
    stages = ()
    multiball = ""     # the MPF multiball in this mode's config, for an episode that is one
    opens = False      # True: the multiball starts as the mode does (its balls were locked before it began)
    resumes = 1        # how many drains the episode survives
    least = 10000000   # what winning it pays at least ...
    most = 40000000    # ... and at most, however many shots built its value

    def mode_init(self):
        shaker_listen(self.machine)
        voice_listen(self.machine)
        self.stage = None
        self._left = 0
        self._lit = ()
        self._hot = ()
        self._bright = True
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
            say(self.machine, self.voice, must=True)
        if self.music:
            self.machine.events.post("play_" + self.music)
        for name in self.shots:
            self.add_mode_event_handler("shot_" + name, self._shot, shot=name)
        if self.multiball:
            self.add_mode_event_handler("multiball_%s_ended" % self.multiball, self._one_ball_left)
        self._wash(True)
        self.player["episode_on"] = 1
        self.player["episode_color"] = self.color
        self.player["episode_title"] = self.title
        self.player["episode_stages"] = len(self.stages)
        self.player["episode_value"] = self.value
        self._begin(self.player[self._key("stage")])
        if self.opens and self.multiball:
            self.machine.events.post("%s_multiball_start" % self.name)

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
        held(self.machine)                    # from now on it knows when a pop bumper was last hit
        if self._left:
            self.delay.add(1000, self._tick, "stage_clock")
        shake(self.machine, 0.3)                    # a new stage: a short rumble, a sound, a flash in its colour
        fx(self.machine, "stage")
        flash(self.machine, "insert", self.color, times=2)
        say(self.machine, self.voice)
        self.machine.events.post("episode_stage_started", episode=self.name, stage=index + 1,
                                 turn=type(self.stage).__name__)

    def _tick(self):
        if held(self.machine):                # a ball in the shooter lane or the pop bumpers: the clock waits
            self.delay.add(1000, self._tick, "stage_clock")
            return
        self._left -= 1
        self.player["episode_time"] = self._left
        if self._left > 0:
            self.stage.tick(self._left)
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

    def _one_ball_left(self, **kwargs):
        """A multiball is back to one ball: it is over, and what it scored is kept."""
        if self.state == "running":
            self.win()

    def win(self, award=0):
        """The episode is won; `award` is scored now, kept between `least` and `most`, then times the multiplier.

        A multiball has paid its jackpots already: nothing is added, and its total is what it reports.
        """
        if self.multiball:
            award = self.value
        else:
            award = max(self.least, min(self.most, int(award))) * (self.player["episode_x"] or 100) // 100
            self.player["score"] += award
        self.state = "won"
        self.player["episodes_won"] = (self.player["episodes_won"] or 0) + 1
        done = [c for c in str(self.player["episodes_done"] or "").split(",") if c]
        self.player["episodes_done"] = ",".join(done + [self.color])
        shake(self.machine, 1.2)                    # an episode won: a long rumble, a jackpot, a cheer, a long flash
        fx(self.machine, "jackpot")
        say(self.machine, "bravo", must=True)
        flash(self.machine, "insert", self.color, times=7)
        self.machine.events.post("episode_won", episode=self.name, award=int(award))
        self.stop()

    def light(self, shots, hot=()):
        """Light these shots and no others, in this episode's colour.

        A lit shot flashes. When some are worth more than the others (`hot`), those flash and the
        rest are steady, so the eye goes to the big one.
        """
        self._lit = tuple(shots)
        self._hot = tuple(name for name in hot if name in self._lit)
        self._bright = True
        self.delay.remove("shot_blink")
        self._paint()
        if self._lit:
            self.delay.add(BLINK, self._blink, "shot_blink")
        if self.player:
            self.player["episode_lit"] = ",".join(shots)

    def _blink(self):
        self._bright = not self._bright
        self._paint()
        self.delay.add(BLINK, self._blink, "shot_blink")

    def _paint(self):
        low = shade(self.color, 0.12)
        for name, spec in self.shots.items():
            lamp = self.machine.lights.get(spec.get("light")) if spec.get("light") else None
            if not lamp:
                continue
            if name not in self._lit:
                lamp.remove_from_stack_by_key(self.name)
                continue
            flashing = name in self._hot if self._hot else True
            lamp.color(self.color if self._bright or not flashing else low, key=self.name, priority=self.priority)

    def _wash(self, on):
        """The general lighting takes a tint of the episode's colour while it runs."""
        for lamp in self.machine.lights.items_tagged("gi"):
            if on:
                lamp.color(shade(self.color, 0.55, toward="ffe9c4"), key=self.name, priority=self.priority)
            else:
                lamp.remove_from_stack_by_key(self.name)

    def mode_stop(self, **kwargs):
        self.light(())
        self._wash(False)
        self.stage = None
        if self.state == "running":           # the ball drained mid-episode
            left = self.player[self._key("resumes")] or 0
            if left > 0:
                self.player[self._key("resumes")] = left - 1
            else:
                self.state = "lost"
                say(self.machine, "groan", must=True)
                self.machine.events.post("episode_lost", episode=self.name)
        for key, blank in HUD.items():
            self.player[key] = blank
