"""The game menu, and challenges.

With no game on, hold both flippers for a second and a half: a menu of the kinds of game comes up.
The flippers step through it and the start button takes the one showing:

  NORMAL GAME   one to four players, each with a season of their own.
  CO-OP         the players share one season (pincore.picker): `coop()` is true for that game.
  CHALLENGE     the start button opens a second list, of every episode and wizard mode, and starts no
                game yet. The flippers step through that, the start button plays the one showing, and
                both flippers together go back to the first list.

Twenty seconds untouched puts the menu away.

A challenge is a one-player, one-ball game. The chosen mode starts as the ball
is served; nothing is chosen on the television and nothing follows it. When
the mode is over, won or lost, the flippers go dead and the game ends when the
ball has drained. The score of the whole ball goes on that mode's challenge
board (pincore.records), separate from the boards of a normal game.

For the display: the machine value `pincore_challenge` is "index|MENU" while
a list is up, MENU being WHO:TITLE|colour|blurb;... in the picker's form,
one entry each; "" otherwise. `pincore_challenge_title` is "TITLE|how to use it" for that list.
In a challenge game the player value `challenge` is 1. The flippers and the start button are found by tag.
"""
BASE_MODE = "base"
MENU = "pincore_challenge"
HOLD = 1500            # ms both flippers are held to open the menu
IDLE = 20000           # ms untouched before the menu goes away
TITLE = "pincore_challenge_title"
_OPEN, _IDLE = "pincore_challenge_open", "pincore_challenge_idle"
KINDS = (("normal", "1 TO 4 PLAYERS:NORMAL GAME|45e6eb|EVERY PLAYER HAS A SEASON OF THEIR OWN"),
         ("coop", "2 TO 4 PLAYERS:CO-OP|ffdc4d|ONE SEASON FOR THE WHOLE TABLE. TAKE TURNS AND CARRY IT ON"),
         ("challenge", "1 PLAYER:CHALLENGE|ff6680|ONE EPISODE OR MULTIBALL ON ONE BALL. ITS OWN HIGH SCORES"))


class Challenge:

    def __init__(self, machine):
        self.machine = machine
        self.open = False
        self.listing = False   # the second list is up: the modes to play as a challenge
        self.at = 0            # where the first list is
        self.at_mode = 0       # and the second
        self.mode = None       # the mode of the challenge game in progress
        self._game = None
        self._coop_game = None  # the game that was started as co-op
        for name in (MENU, TITLE):
            machine.variables.configure_machine_var(name, persist=False)
            machine.variables.set_machine_var(name, "")
        machine.events.add_handler("request_to_start_game", self._asked_to_start, priority=1000)
        for by, tag in ((-1, "left_flipper"), (1, "right_flipper")):
            machine.events.add_handler("sw_%s_active" % tag, self._pressed, by=by)
            machine.events.add_handler("sw_%s_inactive" % tag, self._released)
        machine.events.add_handler("game_started", self._game_started, priority=1000)
        machine.events.add_handler("game_ended", self._game_ended)
        machine.events.add_handler("service_mode_entered", self._game_ended)     # the service menu ends a game without game_ended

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
            elif self.listing:                         # both flippers in the list of modes: back to the kinds of game
                self.listing = False
                self._show()
            return
        if self.open and self.listing:
            self.at_mode = (self.at_mode + by) % len(self.modes())
            self._show()
        elif self.open:
            self.at = (self.at + by) % len(KINDS)
            self._show()

    def _released(self, **kwargs):
        self.machine.delay.remove(_OPEN)

    def _open(self):
        if self.machine.game is None and self._held():
            self.open, self.listing, self.at = True, False, 0
            self._show()

    def _asked_to_start(self, **kwargs):
        """The start button. On CHALLENGE in the first list it opens the list of modes, and no game starts."""
        if self.open and not self.listing and KINDS[self.at][0] == "challenge":
            self.listing = True
            self._show()
            return False
        return True

    def coop(self, game=None):
        """Was this game started as CO-OP from the menu?"""
        game = game or self.machine.game
        return game is not None and game is self._coop_game

    def _show(self):
        self.machine.delay.reset(name=_IDLE, ms=IDLE, callback=self._close)
        if not self.listing:
            self.machine.variables.set_machine_var(TITLE, "Choose a game|FLIPPERS CHOOSE  -  START TO PLAY")
            self.machine.variables.set_machine_var(MENU, "%d|%s" % (self.at, ";".join(card for _, card in KINDS)))
            return
        self.machine.variables.set_machine_var(TITLE, "Challenge|FLIPPERS CHOOSE  -  START PLAYS IT  -  BOTH FLIPPERS: BACK")
        cards = []
        for who, mode in self.modes():
            episode = self.machine.modes[mode]
            cards.append("%s:%s|%s|%s" % (who, getattr(episode, "title", mode.upper()), getattr(episode, "color", "ffffff"),
                                          getattr(episode, "blurb", "")))
        self.machine.variables.set_machine_var(MENU, "%d|%s" % (self.at_mode, ";".join(cards)))

    def _close(self):
        self.open = self.listing = False
        self.machine.delay.remove(_IDLE)
        self.machine.variables.set_machine_var(MENU, "")

    # ---- the game ----
    def _game_started(self, **kwargs):
        game = self.machine.game
        if not self.open or game is None:
            return
        if self.listing:                               # a challenge: one mode, one ball, one player
            self.mode = self.modes()[self.at_mode][1]
            self._game = game
            game.balls_per_game = 1
            game.max_players = 1
        elif KINDS[self.at][0] == "coop":
            self._coop_game = game
        self._close()

    def _game_ended(self, **kwargs):
        self.mode, self._game, self._coop_game = None, None, None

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