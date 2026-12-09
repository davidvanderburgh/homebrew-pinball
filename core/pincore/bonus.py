"""The end-of-ball bonus: counted out a line at a time before the next ball.

A game lists what earns bonus in its base mode:

    mode_settings:
      bonus:
        items:
          - {label: SHOTS MADE, var: bonus_shots, each: 25000}
          - {label: EPISODES WON, var: episodes_won, each: 1000000, keep: true}
        multiplier: bonus_x        # a player value, 1 or more
        most_x: 6

Each item is a player value (the game counts it with a variable_player) times
`each`. When a ball ends the game waits while the lines are shown one by one,
then the multiplier, then the total, which is added to the score. Values are
set back to 0 for the next ball unless `keep`; the multiplier goes back to 1.
Holding both flippers hurries it. A tilted ball earns no bonus.

For the display: player values bonus_on (1 while counting), bonus_lines
("LABEL|count|amount;..."), bonus_x, bonus_step (lines shown so far; one more
for the multiplier, one more for the total) and bonus_total.
"""
from pincore.shaker import shake
from pincore.voice import fx

BASE_MODE = "base"
STEP = 0.55            # seconds a line is on its own before the next
HOLD = 1.3             # seconds the total stays up
HURRIED = 0.08         # a step, with both flippers held


class Bonus:

    def __init__(self, machine):
        self.machine = machine
        self._queue = None
        machine.events.add_handler("ball_ending", self._ball_ending, priority=50)

    @property
    def settings(self):
        return self.machine.modes[BASE_MODE].config.get("mode_settings", {}).get("bonus") or {}

    def _ball_ending(self, queue=None, **kwargs):
        game = self.machine.game
        settings = self.settings
        if not game or not game.player or queue is None or not settings:
            return
        player = game.player
        lines = []
        for item in settings.get("items", []):
            count = int(player[item["var"]] or 0)
            if count > 0:
                lines.append((item["label"], count, count * int(item["each"])))
        x = max(1, min(int(player[settings.get("multiplier", "bonus_x")] or 1), int(settings.get("most_x", 6))))
        if getattr(game, "tilted", False) or not lines:
            self._clear(player)
            return
        self._queue = queue
        queue.wait()
        self._lines, self._x = lines, x
        self._steps = len(lines) + (1 if x > 1 else 0) + 1
        player["bonus_lines"] = ";".join("%s|%d|%d" % line for line in lines)
        player["bonus_x"] = x
        player["bonus_total"] = sum(line[2] for line in lines) * x
        player["bonus_step"] = 0
        player["bonus_on"] = 1
        self._next(player, 1)

    def _hurried(self):
        held = 0
        for tag in ("left_flipper", "right_flipper"):
            held += any(self.machine.switch_controller.is_active(s) for s in self.machine.switches.items_tagged(tag))
        return held == 2

    def _wait(self, seconds, then, **more):
        self.machine.delay.add(ms=int((HURRIED if self._hurried() else seconds) * 1000), callback=then, **more)

    def _next(self, player, step):
        if self.machine.game is None or self.machine.game.player is not player:
            return self._done(None)
        player["bonus_step"] = step
        if step < self._steps:
            fx(self.machine, "hit" if step <= len(self._lines) else "lit")
            self._wait(STEP, self._next, player=player, step=step + 1)
            return
        player["score"] += player["bonus_total"]            # the total: scored now
        fx(self.machine, "jackpot")
        shake(self.machine, 0.4)
        self._wait(HOLD, self._done, player=player)

    def _clear(self, player):
        settings = self.settings
        for item in settings.get("items", []):
            if not item.get("keep"):
                player[item["var"]] = 0
        player[settings.get("multiplier", "bonus_x")] = 1

    def _done(self, player):
        if player is not None:
            player["bonus_on"] = 0
            self._clear(player)
        queue, self._queue = self._queue, None
        if queue:
            queue.clear()


def listen(machine):
    """Count the bonus out at the end of every ball of this machine (once per machine)."""
    if getattr(machine, "pincore_bonus", None) is None:
        machine.pincore_bonus = Bonus(machine)
    return machine.pincore_bonus