"""Saved players and their trophies: the machine remembers who plays it.

SAVED PLAYERS. Hold the left flipper while pressing Start and that player
picks who they are before their first ball: the flippers step through the
saved players and NEW PLAYER, both flippers together pick. NEW PLAYER enters
three initials the same way (flippers change the letter, both enter it).
Thirty seconds untouched, or launching the ball, takes what is showing. A
player who does not hold the flipper plays as a guest and earns no trophies.
A saved player's name is on their score, and goes on any high score board
they make without asking for initials.

TROPHIES. A game lists them in its base mode:

    mode_settings:
      trophies:
        - {id: pilot, name: PILOT EPISODE, text: Win an episode, event: episode_won}
        - {id: regular, name: SEASON REGULAR, text: Win 25 episodes, event: episode_won, count: 25}
        - {id: hat_trick, name: HAT TRICK, text: Win 3 episodes in one game, event: episode_won, count: 3, per_game: true}
        - {id: finale, name: THAT'S A WRAP, text: Play the Season Finale, event: episode_started, when: {episode: finale}}
        - {id: club, name: HUNDRED MILLION CLUB, text: Score 100 million in a game, score: 100000000}

`event` is counted every time it is posted while a saved player is at the
flippers (over their whole career, or this game with per_game); `when` limits
it to events with those values (a value may be a list). `score` trophies are
given when a game ends. Each is won once per player.

Kept over power-off in the machine value `pincore_players` (JSON):
{"players": [{"name", "games", "best", "counts": {id: n}, "trophies": [id, ...]}]}.
`pincore_trophies` is "id|NAME|text;..." for the display's trophy room.

ATTRACT. With no game on, the flippers step through the display's screens
(the opening, how to play, the high score boards, the trophy room): the
machine value `pincore_attract_step` goes up by one for the right flipper and
down by one for the left, and the display moves that many screens. Not while
the other flipper is held (both together open the challenge menu). For the display in a game: player
values profile (the name, or ""), profile_choosing, profile_pick,
profile_menu ("NAME|trophies;...;NEW PLAYER|-1"), profile_entry
("letters|place" while initials are entered), and trophy_count / trophy_last
("NAME|text") which change when one is won.
"""
import json

from pincore.shaker import shake
from pincore.voice import fx

BASE_MODE = "base"
SAVED, LIST, STEP = "pincore_players", "pincore_trophies", "pincore_attract_step"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ "
NEW = "NEW PLAYER"
BOTH = 0.6             # seconds: a second flipper this soon after the first is "both together"
SECONDS = 30
_DELAY = "pincore_players_idle"


class Players:

    def __init__(self, machine, trophies):
        self.machine = machine
        self.trophies = list(trophies or [])
        variables = machine.variables
        variables.configure_machine_var(SAVED, persist=True)
        variables.configure_machine_var(LIST, persist=False)
        variables.configure_machine_var(STEP, persist=False)
        try:
            self.data = json.loads(variables.get_machine_var(SAVED) or "")
        except (TypeError, ValueError):
            self.data = {}
        self.data.setdefault("players", [])
        variables.set_machine_var(SAVED, json.dumps(self.data))
        variables.set_machine_var(LIST, ";".join("%s|%s|%s" % (t["id"], t["name"], t["text"]) for t in self.trophies))
        variables.set_machine_var(STEP, 0)
        self._who = None           # (player, what to do when they have picked) while someone is picking
        self._letters = None       # the initials being entered, for NEW PLAYER
        self._stepped = (0, 0.0)
        events = machine.events
        events.add_handler("player_added", self._added)
        for by, tag in ((-1, "left_flipper"), (1, "right_flipper")):
            events.add_handler("sw_%s_active" % tag, self._flipper, by=by)
        events.add_handler("sw_launch_active", self._launch, priority=100)
        events.add_handler("game_ending", self._game_ending, priority=60)
        for event in sorted({t["event"] for t in self.trophies if t.get("event")}):
            events.add_handler(event, self._counted, counted=event)

    # ---- the saved players ----
    def find(self, name):
        return next((p for p in self.data["players"] if p["name"] == name), None)

    def of(self, player):
        """The saved player this game's player is, or None for a guest."""
        name = player["profile"] if player is not None else ""
        return self.find(name) if name else None

    def save(self):
        self.machine.variables.set_machine_var(SAVED, json.dumps(self.data), persist=True)

    def _held(self, tag):
        switches = self.machine.switch_controller
        return any(switches.is_active(s) for s in self.machine.switches.items_tagged(tag))

    def _added(self, player=None, **kwargs):
        if player is not None and self._held("left_flipper") and not self._held("right_flipper"):
            player["profile_wanted"] = 1

    # ---- picking who you are, before a player's first ball ----
    def wants(self, player):
        return player["profile_wanted"] == 1 and player["profile_asked"] != 1

    def choose(self, player, done):
        player["profile_asked"] = 1
        self._who, self._letters, self._at = (player, done), None, 0
        self._show()

    def _show(self):
        player = self._who[0]
        player["profile_menu"] = ";".join(["%s|%d" % (p["name"], len(p["trophies"])) for p in self.data["players"]] + [NEW + "|-1"])
        player["profile_pick"] = self._at
        player["profile_entry"] = "%s|%d" % ("".join(self._letters).ljust(3, "_"), len(self._letters) - 1) if self._letters else ""
        player["profile_choosing"] = 1
        self.machine.delay.reset(name=_DELAY, ms=SECONDS * 1000, callback=self._take)

    def _flipper(self, by=1, **kwargs):
        if self.machine.game is None:                 # attract: the flippers step through the display's screens
            menu = getattr(self.machine, "pincore_challenge", None)
            if not self._held("left_flipper" if by == 1 else "right_flipper") and not (menu and menu.open):
                self.machine.variables.set_machine_var(STEP, (self.machine.variables.get_machine_var(STEP) or 0) + by)
            return
        if not self._who:
            return
        now = self.machine.clock.get_time()
        was, when = self._stepped
        if self._held("left_flipper" if by == 1 else "right_flipper"):          # both together: pick
            if was == -by and now - when < BOTH:
                self._step(by)                        # the first flipper of the pair stepped: put that back
            self._stepped = (0, 0.0)
            return self._pick()
        self._stepped = (by, now)
        self._step(by)

    def _step(self, by):
        if self._letters:
            at = LETTERS.index(self._letters[-1])
            self._letters[-1] = LETTERS[(at + by) % len(LETTERS)]
        else:
            self._at = (self._at + by) % (len(self.data["players"]) + 1)
        fx(self.machine, "spin")
        self._show()

    def _pick(self):
        if self._letters:
            if len(self._letters) < 3:
                self._letters.append(self._letters[-1])
                return self._show()
            return self._done("".join(self._letters))
        if self._at >= len(self.data["players"]):
            self._letters = ["A"]
            return self._show()
        self._done(self.data["players"][self._at]["name"])

    def _take(self):
        """Out of time, or the ball was launched: whoever is showing, or a guest."""
        if self._who and not self._letters and self._at < len(self.data["players"]):
            return self._done(self.data["players"][self._at]["name"])
        self._done("")

    def _launch(self, **kwargs):
        if self._who:
            self._take()
            self.machine.modes[BASE_MODE]._chosen()          # the ball is on its way: start the episode it landed on

    def _done(self, name):
        player, done = self._who
        self._who, self._letters = None, None
        self.machine.delay.remove(_DELAY)
        if name and not self.find(name):
            self.data["players"].append({"name": name, "games": 0, "best": 0, "counts": {}, "trophies": []})
            self.save()
        player["profile"] = name
        player["profile_choosing"] = 0
        player["profile_entry"] = ""
        if name:
            fx(self.machine, "lit")
        done()

    # ---- trophies ----
    def _counted(self, counted="", **kwargs):
        game = self.machine.game
        saved = self.of(game.player) if game and game.player else None
        if not saved:
            return
        in_game = game.player["trophy_counts"]
        if not isinstance(in_game, dict):
            in_game = game.player["trophy_counts"] = {}
        for trophy in self.trophies:
            if trophy.get("event") != counted or trophy["id"] in saved["trophies"]:
                continue
            when = trophy.get("when") or {}
            if any(kwargs.get(key) not in (want if isinstance(want, list) else [want]) for key, want in when.items()):
                continue
            counts = in_game if trophy.get("per_game") else saved["counts"]
            counts[trophy["id"]] = counts.get(trophy["id"], 0) + 1
            if counts[trophy["id"]] >= int(trophy.get("count", 1)):
                self._win(game.player, saved, trophy)

    def _win(self, player, saved, trophy):
        saved["trophies"].append(trophy["id"])
        self.save()
        player["trophy_last"] = "%s|%s" % (trophy["name"], trophy["text"])
        player["trophy_count"] = (player["trophy_count"] or 0) + 1
        fx(self.machine, "fanfare")
        shake(self.machine, 0.5)
        self.machine.events.post("trophy_won", trophy=trophy["id"], player=saved["name"])

    def _game_ending(self, **kwargs):
        game = self.machine.game
        if not game:
            return
        for player in game.player_list:
            saved = self.of(player)
            if not saved:
                continue
            saved["games"] += 1
            saved["best"] = max(saved["best"], player.score)
            for trophy in self.trophies:
                if trophy.get("score") and player.score >= int(trophy["score"]) and trophy["id"] not in saved["trophies"]:
                    saved["trophies"].append(trophy["id"])
        self.save()


def listen(machine, trophies=None):
    """Remember this machine's players and their trophies (once per machine)."""
    if getattr(machine, "pincore_players", None) is None:
        machine.pincore_players = Players(machine, trophies)
    return machine.pincore_players