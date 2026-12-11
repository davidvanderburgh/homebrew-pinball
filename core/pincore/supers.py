"""Supers: small modes that run beside everything else. Hit enough of one kind of thing and it pays more for a while.

A game's base mode lists them in mode_settings:

    supers:
      times: 10          what each hit is worth while its super runs: this many times its plain score
      seconds: 30        how long a super runs
      grow: 1.5          how much harder the next one of the same kind is to start
      list:
        - {id: spinners, name: SUPER SPINNERS, things: SPINNERS, need: 40, worth: 500, color: 4dd2ff,
           events: [s_spinner_left_active, s_spinner_right_active]}

      together:          things that pay more while more than one of them is going at once
        - {name: DOUBLE RIP, times: 3, worth: 500, window: 0.35, super: spinners,
           events: {left: s_spinner_left_active, right: s_spinner_right_active}}

`worth` is the plain score of one hit, which the game's own scoring still pays; a running super adds the
rest on top. Hits count toward the next super only while that super is not running. What is counted, what is
needed and a running super's clock belong to the player and carry over from ball to ball.

While any super runs the general lighting (lamps tagged `gi`) pulses in its `color`, turn about when more
than one is running.

Player values, for the display:
    supers          NAME|THINGS|made|need|seconds left|colour|look|resting;...   one entry a super, in the list's order
                    (`resting` is 1 while its things cannot be made: combos in a multiball. See `rest`)
                    (`look` is what the display does while it runs: the game's own word, "rays" if it gives none)
    super_count     how many supers this player has started
    super_last      NAME|what it does, of the newest one
    super_together  "NAME  3X" while things are paying more together, or ""
A running super multiplies what `together` adds, so a double rip in Super Spinners is worth thirty times a turn.
The clocks wait while a ball is in the shooter lane or the pop bumpers (pincore.hold).
Events: super_started and super_ended, with `id` and `name`.
"""
from pincore.hold import held
from pincore.lamps import flash, shade
from pincore.shaker import shake
from pincore.voice import fx, say

KEY = "pincore_super"
GLOW = 130           # ms between steps of the general lighting's pulse
LEVELS = (1.0, 0.8, 0.5, 0.25, 0.12, 0.25, 0.5, 0.8)


class Supers:

    def __init__(self, mode, settings):
        self.mode = mode
        self.times = int(settings.get("times", 10))
        self.seconds = int(settings.get("seconds", 30))
        self.grow = float(settings.get("grow", 1.5))
        self.list = list(settings.get("list") or [])
        for entry in self.list:
            for event in entry["events"]:
                mode.add_mode_event_handler(event, self._hit, entry=entry)
            if not self._get(entry, "need"):
                self._set(entry, "need", int(entry["need"]))
        self.together = list(settings.get("together") or [])
        self._turned = {}                     # (which together, part): when it last went
        for n, entry in enumerate(self.together):
            for part, event in entry["events"].items():
                mode.add_mode_event_handler(event, self._part, n=n, part=part)
        mode.player["super_together"] = ""
        held(mode.machine)
        self._beat = 0
        self._resting = {}                    # id: its things cannot be made just now
        self._show()
        if any(self._get(entry, "left") for entry in self.list):         # one was running when the last ball ended
            mode.delay.reset(name="supers_tick", ms=1000, callback=self._tick)
            self._glow()

    def running(self, which=None):
        """Is this super running (by id), or any of them?"""
        return any(self._get(entry, "left") > 0 for entry in self.list if which in (None, entry["id"]))

    def rest(self, which, resting):
        """Say that this super's things cannot be made for now (or can again), for the display to grey its line."""
        if self._resting.get(which, False) != bool(resting):
            self._resting[which] = bool(resting)
            self._show()

    def _glow(self):
        """The general lighting while a super runs: a pulse in its colour, each running one a pulse in turn."""
        self.mode.delay.remove("supers_glow")
        on = [entry for entry in self.list if self._get(entry, "left") > 0]
        lamps = list(self.mode.machine.lights.items_tagged("gi"))
        if not on or not lamps:
            self.stop()
            return
        self._beat += 1
        color = on[(self._beat // len(LEVELS)) % len(on)].get("color", "ffd84d")
        for n, lamp in enumerate(lamps):                  # the two sides take turns being the bright one
            level = LEVELS[(self._beat + n * len(LEVELS) // 2) % len(LEVELS)]
            lamp.color(shade(color, level), fade_ms=GLOW, key=KEY, priority=5000)
        self.mode.delay.add(name="supers_glow", ms=GLOW, callback=self._glow)

    def stop(self):
        for lamp in self.mode.machine.lights.items_tagged("gi"):
            lamp.remove_from_stack_by_key(KEY)

    def _get(self, entry, what):
        return self.mode.player["super_%s_%s" % (entry["id"], what)] or 0

    def _set(self, entry, what, value):
        self.mode.player["super_%s_%s" % (entry["id"], what)] = value

    def _hit(self, entry, **kwargs):
        player = self.mode.player
        if self._get(entry, "left") > 0:
            player["score"] += int(entry["worth"]) * (self.times - 1)
            return
        self._set(entry, "made", self._get(entry, "made") + 1)
        if self._get(entry, "made") >= self._get(entry, "need"):
            self._start(entry)
        self._show()

    def _part(self, n, part, **kwargs):
        """One of the things that pay more together (two spinners) went. If another has gone just now, this one pays more."""
        entry, now = self.together[n], self.mode.machine.clock.get_time()
        self._turned[(n, part)] = now
        window = float(entry.get("window", 0.35))
        if sum(1 for (which, _), at in self._turned.items() if which == n and now - at <= window) < 2:
            return
        times = int(entry.get("times", 3))
        riding = next((s for s in self.list if s["id"] == entry.get("super")), None)      # the super of the same things
        boost = self.times if riding and self._get(riding, "left") > 0 else 1
        self.mode.player["score"] += int(entry["worth"]) * (times - 1) * boost
        self.mode.player["super_together"] = "%s  %dX" % (entry["name"], times)
        self.mode.delay.reset(name="supers_together", ms=600, callback=self._apart)

    def _apart(self):
        self.mode.player["super_together"] = ""

    def _start(self, entry):
        machine, player = self.mode.machine, self.mode.player
        self._set(entry, "made", 0)
        self._set(entry, "need", int(round(self._get(entry, "need") * self.grow)))
        self._set(entry, "left", self.seconds)
        player["super_last"] = "%s|%dX FOR %d SECONDS" % (entry["name"], self.times, self.seconds)
        player["super_count"] = (player["super_count"] or 0) + 1
        self.mode.delay.reset(name="supers_tick", ms=1000, callback=self._tick)
        fx(machine, "fanfare")
        say(machine, "cheer")
        flash(machine, "insert", "ffd84d", times=4, ms=70)
        shake(machine, 0.6)
        machine.events.post("super_started", id=entry["id"], name=entry["name"])
        self._glow()

    def _tick(self):
        if held(self.mode.machine):           # a ball in the shooter lane or the pop bumpers: the clocks wait
            self.mode.delay.reset(name="supers_tick", ms=1000, callback=self._tick)
            return
        running = False
        for entry in self.list:
            left = self._get(entry, "left")
            if left > 0:
                self._set(entry, "left", left - 1)
                if left == 1:
                    self.mode.machine.events.post("super_ended", id=entry["id"], name=entry["name"])
                else:
                    running = True
        self._show()
        if running:
            self.mode.delay.reset(name="supers_tick", ms=1000, callback=self._tick)

    def _show(self):
        self.mode.player["supers"] = ";".join("%s|%s|%d|%d|%d|%s|%s|%d" % (
            entry["name"], entry.get("things", entry["name"]), self._get(entry, "made"), self._get(entry, "need"),
            self._get(entry, "left"), entry.get("color", "ffd84d"), entry.get("look", "rays"),
            1 if self._resting.get(entry["id"]) else 0) for entry in self.list)
