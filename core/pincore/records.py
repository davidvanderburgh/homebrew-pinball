"""High score boards: one for the whole game and one for every episode and wizard mode.

Each board keeps its best few, with three initials. A player's best award in
each episode is noted as they win it (`episode_won`). When the game ends,
each player who has made a board enters initials once, for all of theirs: the
flippers change the letter, the launch or start button enters it, and 30
seconds untouched enters what is showing. The game waits while they do.

The boards are kept over power-off in the machine value `pincore_records`
(JSON): {"grand": [[name, score], ...], "modes": {mode: {"title": ..., "top":
[[name, award], ...]}}}. While initials are being entered the machine value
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
        machine.variables.set_machine_var(BOARDS, json.dumps(self.boards))
        machine.variables.set_machine_var(INITIALS, "")
        self._queue = None
        self._asking = []
        machine.events.add_handler("episode_won", self._won)
        machine.events.add_handler("game_ending", self._game_ending, priority=50)
        machine.events.add_handler("sw_left_flipper_active", self._turn, by=-1)
        machine.events.add_handler("sw_right_flipper_active", self._turn, by=1)
        machine.events.add_handler("sw_launch_active", self._enter)
        machine.events.add_handler("sw_start_active", self._enter)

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
    def _board(self, name):
        return self.boards["grand"] if name == "grand" else self.boards["modes"].setdefault(
            name, {"title": getattr(self.machine.modes[name], "title", name.upper()), "top": []})["top"]

    def makes(self, name, value):
        """Would `value` go on this board?"""
        if value <= 0:
            return False
        top = self.boards["grand"] if name == "grand" else self.boards["modes"].get(name, {}).get("top", [])
        return len(top) < (GRAND_PLACES if name == "grand" else PLACES) or value > top[-1][1]

    def _add(self, name, who, value):
        top = self._board(name)
        top.append([who, int(value)])
        top.sort(key=lambda entry: -entry[1])
        del top[GRAND_PLACES if name == "grand" else PLACES:]

    def _title(self, name):
        return "GRAND CHAMPION" if name == "grand" else getattr(self.machine.modes[name], "title", name.upper())

    # ---- initials, when the game ends ----
    def _game_ending(self, queue=None, **kwargs):
        game = self.machine.game
        if not game or queue is None:
            return
        self._asking = []
        for player in game.player_list:
            best = player["records_best"] if isinstance(player["records_best"], dict) else {}
            made = [("grand", player.score)] if self.makes("grand", player.score) else []
            made += [(mode, award) for mode, award in best.items() if self.makes(mode, award)]
            if made:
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

    def _enter(self, **kwargs):
        if not self._asking or self._queue is None:
            return
        self._place += 1
        if self._place >= 3:
            return self._commit()
        self._letters.append(self._letters[-1])
        self._show()
        self.machine.delay.reset(name=_DELAY, ms=SECONDS * 1000, callback=self._commit)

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