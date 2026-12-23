"""Skill shots: what the first shot of a ball can be worth.

A game lists them in its base mode:

    mode_settings:
      skill:
        start: s_shooter_lane_inactive      # the ball has left the shooter lane
        lanes: [s_lane_left_active, s_lane_middle_active, s_lane_right_active]
        lane_award: 1000000        # and 500,000 more for each one made this game
        shots: {ramp: [SUPER SKILL SHOT, 3000000], captive: [SECRET SKILL SHOT, 5000000]}
        seconds: 10

When a ball is launched one of the lanes is lit, drawn at random, and the
flippers move it. Three different skill shots are then on at once:
  - the lit lane: the lane award, and one more bonus multiplier;
  - a listed shot made before anything else: its own, larger award;
  - any other lane or shot, or `seconds` gone, and they are all off.
Only the first launch of a ball arms them, never a ball added in a multiball.

The events skill_shot_on and skill_shot_off say when they are on (pincore.post raises a post for them).

For the display: player values skill_on, skill_lane (0 from the left),
skill_made (this game), and skill_count / skill_last ("NAME|points") which
change when one is made.
"""
from pincore.dice import dice
from pincore.lamps import flash
from pincore.shaker import shake
from pincore.voice import fx, say

STEP = 500000


class Skill:

    def __init__(self, mode, settings, flippers):
        self.mode, self.settings = mode, settings
        self.armed = False          # this ball's launch has been seen
        mode.add_mode_event_handler(settings["start"], self._launched)
        for n, event in enumerate(settings.get("lanes", [])):
            mode.add_mode_event_handler(event, self._lane, lane=n)
        for name in mode.machine.modes[mode.name].config.get("mode_settings", {}).get("shots", {}):
            mode.add_mode_event_handler("shot_" + name, self._shot, shot=name)
        for by, event in flippers.items():
            mode.add_mode_event_handler(event, self._move, by=by)
        mode.player["skill_on"] = 0
        self._lamp()

    @property
    def player(self):
        return self.mode.player

    def _launched(self, **kwargs):
        machine = self.mode.machine
        if self.armed or getattr(machine, "pincore_skill_off", False) or not machine.game or machine.game.balls_in_play > 1:
            return
        self.armed = True
        self.player["skill_lane"] = dice(machine).randrange(max(1, len(self.settings.get("lanes", []))))
        self.player["skill_on"] = 1
        self._lamp()
        machine.events.post("skill_shot_on")
        self.mode.delay.reset(name="skill_over", ms=int(self.settings.get("seconds", 10) * 1000), callback=self.over)

    def over(self):
        self.mode.delay.remove("skill_over")
        was = self.player["skill_on"]
        self.player["skill_on"] = 0
        self._lamp()
        if was == 1:
            self.mode.machine.events.post("skill_shot_off")

    def _move(self, by=1, **kwargs):
        if self.player["skill_on"] == 1:
            self.player["skill_lane"] = (self.player["skill_lane"] + by) % len(self.settings["lanes"])
            self._lamp()

    def _lamp(self, on=True):
        """The lit lane's lamp blinks while the skill shot is on."""
        machine, live = self.mode.machine, self.player["skill_on"] == 1
        for n, name in enumerate(self.settings.get("lights", [])):
            lamp = machine.lights.get(name)
            if not lamp:
                continue
            lamp.remove_from_stack_by_key("pincore_skill")
            if live and n == self.player["skill_lane"]:
                lamp.color(self.settings.get("color", "white") if on else "black", key="pincore_skill",
                           priority=self.mode.priority + 100)
        self.mode.delay.remove("skill_blink")
        if live and self.settings.get("lights"):
            self.mode.delay.add(name="skill_blink", ms=160, callback=self._lamp, on=not on)

    def _lane(self, lane=0, **kwargs):
        if self.player["skill_on"] != 1:
            return
        if lane == self.player["skill_lane"]:
            self._award("SKILL SHOT", int(self.settings.get("lane_award", 1000000)) + STEP * (self.player["skill_made"] or 0))
            self.player["bonus_x"] = (self.player["bonus_x"] or 1) + 1
        self.over()

    def _shot(self, shot="", **kwargs):
        if self.player["skill_on"] != 1:
            return
        special = self.settings.get("shots", {}).get(shot)
        if special:
            self._award(special[0], int(special[1]))
        self.over()

    def _award(self, name, points):
        machine = self.mode.machine
        self.player["score"] += points
        self.player["skill_made"] = (self.player["skill_made"] or 0) + 1
        self.player["skill_last"] = "%s|%d" % (name, points)
        self.player["skill_count"] = (self.player["skill_count"] or 0) + 1
        fx(machine, "jackpot")
        say(machine, "cheer", must=True)
        flash(machine, "insert", "white", times=4, ms=60)
        shake(machine, 0.5)
        machine.events.post("skill_shot_made", name=name, points=points)