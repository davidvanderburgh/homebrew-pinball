"""High score boards: one for the whole game and one for every episode and wizard mode.

Each board keeps its best few, with three initials. A player's best award in
each episode is noted as they win it (`episode_won`). When the game ends,
each player who has made a board enters initials once, for all of theirs: the
flippers change the letter, the launch or start button enters it, and 30
seconds untouched enters what is showing. The game waits while they do.

The boards are kept over power-off in the machine value `pincore_records`
(JSON): {"grand": [[name, score], ...], "modes": {mode: {"title": ..., "top":
[[name, award], ...]}}, "challenge": {mode: the same}}. A challenge game
(pincore.challenge) is scored on its mode's challenge board only: the score
of the whole ball. While initials are being entered the machine value
`pincore_initials` is "player|letters|place|BOARD, BOARD": letters has _ for
those not reached, place is the one being chosen. It is "" otherwise. The
switches are found by tag: left_flipper, right_flipper, launch, start.
"""
import json

BOARDS, INITIALS = "pincore_records", "pincore_initials"
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ "
PLACES = 3             # per episode
GRAND_PLACES = 4
SECONDS = 30
_DELAY = "pincore_initials"


class Records:

    def __init__(self, machine):
        self.machine = machine
        machine.variables.configure_machine_var(BOARDS, persist=True)
        machine.variables.configure_machine_var(INITIALS, persist=False)
        try:
            self.boards = json.loads(machine.variables.get_machine_var(BOARDS) or "")
        except (TypeError, ValueError):
            self.boards = {}
        self.boards.setdefault("grand", [])
        self.boards.setdefault("modes", {})
        self.boards.setdefault("challenge", {})
        machine.variables.set_machine_var(BOARDS, json.dumps(self.boards))
        machine.variables.set_machine_var(INITIALS, "")
        self._queue = None
        self._asking = []
        self._spent = False        # the Start press that entered the last initial is still down
        machine.events.add_handler("request_to_start_game", self._asked_to_start, priority=2000)
        machine.events.add_handler("episode_won", self._won)
        machine.events.add_handler("game_ending", self._game_ending, priority=50)
        machine.events.add_handler("sw_left_flipper_active", self._turn, by=-1)
        machine.events.add_handler("sw_right_flipper_active", self._turn, by=1)
        machine.events.add_handler("sw_launch_active", self._enter)
        machine.events.add_handler("sw_start_active", self._enter, start=True)

    # ---- during the game ----
    def _won(self, episode="", award=0, **kwargs):
        game = self.machine.game
        if not game or not game.player or not episode:
            return
        best = game.player["records_best"]
        if not isinstance(best, dict):
            best = game.player["records_best"] = {}
        best[episode] = max(int(award), best.get(episode, 0))

    # ---- the boards ----
    def _where(self, name):
        """A board's name is "grand", a mode, or "challenge:<mode>": (the dict it is kept in, its key)."""
        if name.startswith("challenge:"):
            return self.boards["challenge"], name.split(":", 1)[1]
        return self.boards["modes"], name

    def _board(self, name):
        if name == "grand":
            return self.boards["grand"]
        kept, mode = self._where(name)
        return kept.setdefault(mode, {"title": getattr(self.machine.modes[mode], "title", mode.upper()), "top": []})["top"]

    def makes(self, name, value):
        """Would `value` go on this board?"""
        if value <= 0:
            return False
        if name == "grand":
            top = self.boards["grand"]
        else:
            kept, mode = self._where(name)
            top = kept.get(mode, {}).get("top", [])
        return len(top) < (GRAND_PLACES if name == "grand" else PLACES) or value > top[-1][1]

    def _add(self, name, who, value):
        top = self._board(name)
        top.append([who, int(value)])
        top.sort(key=lambda entry: -entry[1])
        del top[GRAND_PLACES if name == "grand" else PLACES:]

    def _title(self, name):
        if name == "grand":
            return "GRAND CHAMPION"
        mode = self._where(name)[1]
        title = getattr(self.machine.modes[mode], "title", mode.upper())
        return "CHALLENGE: " + title if name.startswith("challenge:") else title

    # ---- initials, when the game ends ----
    def _game_ending(self, queue=None, **kwargs):
        game = self.machine.game
        if not game or queue is None:
            return
        self._asking = []
        challenge = getattr(self.machine, "pincore_challenge", None)
        challenge = challenge.playing(game) if challenge else None
        for player in game.player_list:
            if challenge:                             # a challenge game counts on its own board and no other
                board = "challenge:" + challenge
                made = [(board, player.score)] if self.makes(board, player.score) else []
            else:
                best = player["records_best"] if isinstance(player["records_best"], dict) else {}
                made = [("grand", player.score)] if self.makes("grand", player.score) else []
                made += [(mode, award) for mode, award in best.items() if self.makes(mode, award)]
            if made and player["profile"]:           # a saved player: their name, without asking
                for name, value in made:
                    if self.makes(name, value):
                        self._add(name, str(player["profile"]), value)
                self.machine.variables.set_machine_var(BOARDS, json.dumps(self.boards), persist=True)
            elif made:
                self._asking.append((player, made))
        if not self._asking:
            return
        self._queue = queue
        queue.wait()
        self._ask()

    def _ask(self):
        if not self._asking:
            return self._finish()
        self._letters, self._place = ["A"], 0
        self._show()
        self.machine.delay.reset(name=_DELAY, ms=SECONDS * 1000, callback=self._commit)

    def _show(self):
        player, made = self._asking[0]
        self.machine.variables.set_machine_var(INITIALS, "%d|%s|%d|%s" % (
            player.number, "".join(self._letters).ljust(3, "_"), self._place, ", ".join(self._title(n) for n, _ in made)))

    def _turn(self, by=1, **kwargs):
        if not self._asking or self._queue is None:
            return
        at = LETTERS.index(self._letters[self._place])
        self._letters[self._place] = LETTERS[(at + by) % len(LETTERS)]
        self._show()
        self.machine.delay.reset(name=_DELAY, ms=SECONDS * 1000, callback=self._commit)

    def _enter(self, start=False, **kwargs):
        if not self._asking or self._queue is None:
            self._spent = False                   # a new press: this one may start a game
            return
        self._place += 1
        if self._place >= 3:
            self._spent = start
            return self._commit()
        self._letters.append(self._letters[-1])
        self._show()
        self.machine.delay.reset(name=_DELAY, ms=SECONDS * 1000, callback=self._commit)

    def _asked_to_start(self, **kwargs):
        """The press that enters the last initial is not also a press to start the next game."""
        return self._queue is None and not self._spent

    def _commit(self):
        self.machine.delay.remove(_DELAY)
        player, made = self._asking.pop(0)
        who = "".join(self._letters + [self._letters[-1]] * (3 - len(self._letters)))      # not all entered: the last repeats
        for name, value in made:
            if self.makes(name, value):           # an earlier player of this game may have taken the place
                self._add(name, who, value)
        self.machine.events.post("record_entered", player=player.number, initials=who)
        self._ask()

    def _finish(self):
        self.machine.variables.set_machine_var(BOARDS, json.dumps(self.boards), persist=True)
        self.machine.variables.set_machine_var(INITIALS, "")
        queue, self._queue = self._queue, None
        if queue:
            queue.clear()


def listen(machine):
    """Keep this machine's high score boards (once per machine)."""
    if getattr(machine, "pincore_records", None) is None:
        machine.pincore_records = Records(machine)
    return machine.pincore_records