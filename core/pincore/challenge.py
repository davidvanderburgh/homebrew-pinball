"""Challenge: play any one episode or wizard mode by itself, on one ball, for its own high score.

With no game on, hold both flippers for a second and a half: a menu of every
episode and wizard mode comes up. The flippers step through it and the start
button plays the one showing. Twenty seconds untouched puts the menu away.

A challenge is a one-player, one-ball game. The chosen mode starts as the ball
is served; nothing is chosen on the television and nothing follows it. When
the mode is over, won or lost, the flippers go dead and the game ends when the
ball has drained. The score of the whole ball goes on that mode's challenge
board (pincore.records), separate from the boards of a normal game.

For the display: the machine value `pincore_challenge` is "index|MENU" while
the menu is up, MENU being WHO:TITLE|colour|blurb;... in the picker's form,
one entry each; "" otherwise. In a challenge game the player value
`challenge` is 1. The flippers and the start button are found by tag.
"""
BASE_MODE = "base"
MENU = "pincore_challenge"
HOLD = 1500            # ms both flippers are held to open the menu
IDLE = 20000           # ms untouched before the menu goes away
_OPEN, _IDLE = "pincore_challenge_open", "pincore_challenge_idle"


class Challenge:

    def __init__(self, machine):
        self.machine = machine
        self.open = False
        self.at = 0
        self.mode = None       # the mode of the challenge game in progress
        self._game = None
        machine.variables.configure_machine_var(MENU, persist=False)
        machine.variables.set_machine_var(MENU, "")
        for by, tag in ((-1, "left_flipper"), (1, "right_flipper")):
            machine.events.add_handler("sw_%s_active" % tag, self._pressed, by=by)
            machine.events.add_handler("sw_%s_inactive" % tag, self._released)
        machine.events.add_handler("game_started", self._game_started, priority=1000)
        machine.events.add_handler("game_ended", self._game_ended)

    # ---- what can be played ----
    def modes(self):
        settings = self.machine.modes[BASE_MODE].config.get("mode_settings", {})
        out = [(entry["who"].upper(), mode) for entry in settings.get("episodes", []) for mode in entry["modes"]]
        return out + [("MULTIBALL", wizard["mode"]) for wizard in settings.get("wizards", [])]

    def playing(self, game=None):
        """The mode being played as a challenge in this game, or None."""
        game = game or self.machine.game
        return self.mode if game is not None and game is self._game else None

    # ---- the menu, in attract ----
    def _held(self):
        switches = self.machine.switch_controller
        return all(any(switches.is_active(s) for s in self.machine.switches.items_tagged(tag))
                   for tag in ("left_flipper", "right_flipper"))

    def _pressed(self, by=1, **kwargs):
        if self.machine.game is not None:
            return
        if self._held():
            if not self.open:
                self.machine.delay.reset(name=_OPEN, ms=HOLD, callback=self._open)
            return
        if self.open:
            self.at = (self.at + by) % len(self.modes())
            self._show()

    def _released(self, **kwargs):
        self.machine.delay.remove(_OPEN)

    def _open(self):
        if self.machine.game is None and self._held():
            self.open = True
            self._show()

    def _show(self):
        cards = []
        for who, mode in self.modes():
            episode = self.machine.modes[mode]
            cards.append("%s:%s|%s|%s" % (who, getattr(episode, "title", mode.upper()), getattr(episode, "color", "ffffff"),
                                          getattr(episode, "blurb", "")))
        self.machine.variables.set_machine_var(MENU, "%d|%s" % (self.at, ";".join(cards)))
        self.machine.delay.reset(name=_IDLE, ms=IDLE, callback=self._close)

    def _close(self):
        self.open = False
        self.machine.delay.remove(_IDLE)
        self.machine.variables.set_machine_var(MENU, "")

    # ---- the game ----
    def _game_started(self, **kwargs):
        game = self.machine.game
        if not self.open or game is None:
            return
        self.mode = self.modes()[self.at][1]
        self._game = game
        game.balls_per_game = 1
        game.max_players = 1
        self._close()

    def _game_ended(self, **kwargs):
        self.mode, self._game = None, None

    def over(self):
        """The challenge's mode has ended: the flippers go dead and the ball drains."""
        for flipper in self.machine.flippers.values():
            flipper.disable()
        self.machine.events.post("challenge_over", mode=self.mode)


def listen(machine):
    """Offer challenges on this machine (once per machine)."""
    if getattr(machine, "pincore_challenge", None) is None:
        machine.pincore_challenge = Challenge(machine)
    return machine.pincore_challenge