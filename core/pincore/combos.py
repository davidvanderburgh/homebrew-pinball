"""Combos: one flowing shot straight after another, and each next one pays more.

A game's base mode lists the shots that count, in mode_settings:

    combos:
      shots: [orbit_left, ramp, loop, orbit_right]
      seconds: 5            how long the next shot has
      most: 5               the most a shot is multiplied by
      color: ffe45c         what the arrows flash in
      super: combos         the super (pincore.supers) that combos count toward
      through: {orbit_left: orbit_right, orbit_right: orbit_left}
      through_seconds: 3    a ball leaves an orbit past the other orbit's switch: that is not a shot

Make one of those shots and the arrows of all of them flash: the next one made in time is a COMBO and pays
twice what it otherwise would. The one after that pays three times, and so on up to `most`. What is
multiplied is everything the shot scored and everything it added to the running episode's value, but not
the award of an episode that the shot happened to win. Each combo
starts the clock again; the clock waits while a ball is in the shooter lane or the pop bumpers (pincore.hold).
A run ends when the clock runs out or the ball ends.

Every combo posts `combo_made` (with `way`, the shots in the run so far, and `times`), which the super named
by `super` counts. While that super runs the arrows chase in every colour and every one of these shots pays
the supers' `times`, combo or not.

Combos rest while more than one ball is in play: a multiball would make them by accident. A run going
when the second ball arrives ends there, and the super they count toward is marked as resting for the
display (pincore.supers: `rest`).

Player values, for the display:
    combo           shots in the run so far (0: none)
    combo_x         what the next shot will be multiplied by (0: nothing is waiting)
    combo_seconds   how long the clock runs, and combo_serial goes up each time it starts again
    combo_held      1 while the clock is waiting
    combo_count     combos made this game
    combo_last      "3 WAY COMBO|3|what the 3X added", of the newest one
    combo_best      the longest run this game
"""
from pincore.hold import held
from pincore.lamps import flash
from pincore.shaker import shake
from pincore.voice import fx

KEY = "pincore_combo"
STEP = 90            # ms between the arrows' steps
BOUNCE = 0.8         # seconds: the same shot again this soon is the same ball still on its switch
RAINBOW = ("ff4d4d", "ffb84d", "fff04d", "5cff7a", "4dd2ff", "b06cff", "ff5ac8")


class Combos:

    def __init__(self, mode, settings):
        self.mode = mode
        self.shots = list(settings.get("shots") or [])
        self.seconds = float(settings.get("seconds", 5))
        self.most = int(settings.get("most", 5))
        self.color = settings.get("color", "ffe45c")
        self.super = settings.get("super")
        self.through = dict(settings.get("through") or {})
        self.through_seconds = float(settings.get("through_seconds", 3))
        declared = mode.settings.get("shots") or {}
        self.lamps = [mode.machine.lights[declared[shot]["light"]] for shot in self.shots
                      if declared.get(shot, {}).get("light") in mode.machine.lights]
        self._last = (None, -99.0)            # the last shot made, and when
        self._mark = None                     # the score and episode value as a shot began
        self._phase = 0
        for shot in self.shots:
            mode.add_mode_event_handler("shot_" + shot, self._before, priority=100000, shot=shot)
            mode.add_mode_event_handler("shot_" + shot, self._after, priority=-100000, shot=shot)
        mode.add_mode_event_handler("combo_settle", self._settle)
        mode.add_mode_event_handler("episode_won", self._award)
        mode.add_mode_event_handler("balls_in_play", self._balls)
        self._awards = 0                      # episode awards paid since the last shot was settled
        mode.add_mode_event_handler("super_started", self._super_began)
        mode.add_mode_event_handler("super_ended", self._step_soon)
        self._break()
        self._balls()

    # ---- what is going on ----
    def _super(self):
        supers = getattr(self.mode, "supers", None)
        return bool(self.super and supers and supers.running(self.super))

    def _resting(self):
        machine = self.mode.machine
        return not machine.game or machine.game.balls_in_play > 1 or getattr(machine, "pincore_combos_off", False)

    def _episode(self):
        running = self.mode._running() if hasattr(self.mode, "_running") else None
        return self.mode.machine.modes[running] if running else None

    def _value(self):
        episode = self._episode()
        return int(getattr(episode, "value", 0) or 0) if episode else 0

    def _balls(self, **kwargs):
        """A ball more or a ball fewer: a multiball ends the run, and the display is told combos are resting."""
        resting = self._resting()
        supers = getattr(self.mode, "supers", None)
        if self.super and supers:
            supers.rest(self.super, resting)
        if resting and (self.mode.player["combo"] or 0):
            self._break()
        self._step()

    # ---- a shot ----
    def _before(self, shot, **kwargs):
        """Before anything has scored it: note where the score stands."""
        machine, now = self.mode.machine, self.mode.machine.clock.get_time()
        was, when = self._last
        self._mark = None
        if self._resting():
            return
        if was == shot and now - when < BOUNCE:
            return
        if self.through.get(was) == shot and now - when < self.through_seconds:      # the same ball, on its way out
            return
        self._awards = 0
        self._mark = (self.mode.player["score"], self._value())

    def _after(self, shot, **kwargs):
        """Everything has scored it: this shot is the next of a run, or the first of one."""
        if self._mark is None:
            return
        player, machine = self.mode.player, self.mode.machine
        score, value = self._mark
        self._mark = None
        self._last = (shot, machine.clock.get_time())
        run = player["combo"] or 0
        times = min(run + 1, self.most) if run else 1
        if self._super():
            times = max(times, self.mode.supers.times)
        if times > 1:                       # paid once whatever this shot set off has scored too
            machine.events.post("combo_settle", times=times, score=score, value=value, way=run + 1 if run else 0)
        player["combo"] = run + 1
        player["combo_best"] = max(player["combo_best"] or 0, run + 1)
        if run:
            player["combo_count"] = (player["combo_count"] or 0) + 1
            fx(machine, "lit")
            flash(machine, self.lamps, self.color, times=2, ms=60)
            shake(machine, min(0.15 * run, 0.6))
            machine.events.post("combo_made", way=run + 1, times=times)
        self._wait()

    def _award(self, award=0, **kwargs):
        self._awards += int(award or 0)

    def _settle(self, times, score, value, way=0, **kwargs):
        player = self.mode.player
        more = max(0, player["score"] - score - self._awards) * (times - 1)
        self._awards = 0
        episode = self._episode()
        built = max(0, self._value() - value) * (times - 1)
        if built and episode:
            episode.value += built
        if more:
            player["score"] += more
        if way:
            player["combo_last"] = "%d WAY COMBO|%d|%d" % (way, times, more + built)
        elif more + built:
            player["combo_last"] = "SUPER COMBOS|%d|%d" % (times, more + built)

    # ---- the clock ----
    def _wait(self):
        player = self.mode.player
        player["combo_x"] = max(min((player["combo"] or 0) + 1, self.most), self.mode.supers.times if self._super() else 0)
        player["combo_seconds"] = self.seconds
        player["combo_serial"] = (player["combo_serial"] or 0) + 1
        player["combo_held"] = 0
        self.mode.delay.reset(name="combo_clock", ms=int(self.seconds * 1000), callback=self._out)
        self._step()

    def _out(self):
        if held(self.mode.machine) and not self._resting():        # the clock waits
            self.mode.player["combo_held"] = 1
            self.mode.delay.reset(name="combo_clock", ms=300, callback=self._out)
            return
        self._break()

    def _break(self):
        player = self.mode.player
        player["combo"] = 0
        player["combo_x"] = 0
        player["combo_held"] = 0
        self.mode.delay.remove("combo_clock")
        self._step()

    # ---- the arrows ----
    def _super_began(self, **kwargs):
        if (self.mode.player["combo"] or 0) > 0 and self._super():      # the shot that is waiting is worth more now
            self._wait()
        else:
            self._step()

    def _step_soon(self, **kwargs):
        self._step()

    def _step(self):
        """The arrows: a quick chase in the combo colour while a shot is waiting, every colour in the super."""
        self.mode.delay.remove("combo_step")
        waiting = (self.mode.player["combo_x"] or 0) > 1 and not self._resting()
        rainbow = self._super() and not self._resting()
        self._phase += 1
        for n, lamp in enumerate(self.lamps):
            if rainbow:
                lamp.color(RAINBOW[(self._phase + n * 2) % len(RAINBOW)], key=KEY, priority=9000)
            elif waiting and (self._phase + n) % 2 == 0:
                lamp.color(self.color, key=KEY, priority=9000)
            else:
                lamp.remove_from_stack_by_key(KEY)                 # between flashes whatever lit it shows through
        if waiting or rainbow:
            self.mode.delay.add(name="combo_step", ms=STEP, callback=self._step)

    def stop(self):
        for lamp in self.lamps:
            lamp.remove_from_stack_by_key(KEY)
