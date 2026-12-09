"""Which episode is next: a game's base mode, for games whose episodes each have a lamp.

The game's base mode lists its episodes in order, each with its lamp:

    mode_settings:
      episodes:
        - {mode: space_car, light: l_george}
        - {mode: shopping,  light: l_jane}
      pick_events: s_sling_left_active, s_sling_right_active
      start_shot: scoop

and uses this class as its code. Then, for each player:
  - the lamp of every episode they have won stays lit in that episode's colour;
  - one episode not yet won is "next": its lamp blinks, and the pick_events move
    it on to the following one (a slingshot changes the channel);
  - when an episode is ready (player value episode_ready) the start_shot starts
    the one that is next, by posting start_episode_<mode>;
  - the running episode's lamp blinks fast;
  - with every episode won it posts all_episodes_won and they can all be won again.
The HUD reads episode_next (the next one's title).
"""
from mpf.core.mode import Mode

from pincore.lamps import flash
from pincore.shaker import listen as shaker_listen
from pincore.voice import fx, listen as voice_listen

KEY = "pincore_picker"
BLINK = 0.3            # seconds a lamp is on, then off


class Picker(Mode):

    def mode_init(self):
        shaker_listen(self.machine)
        voice_listen(self.machine)

    # ---- what the game said about its episodes ----
    @property
    def episodes(self):
        return self.config.get("mode_settings", {}).get("episodes") or []

    def _won(self, entry):
        return self.player["%s_state" % entry["mode"]] == "won"

    def _running(self):
        for entry in self.episodes:
            if self.player["%s_state" % entry["mode"]] == "running":
                return entry
        return None

    def _open(self):
        return [n for n, entry in enumerate(self.episodes) if not self._won(entry)]

    # ---- the mode ----
    def mode_start(self, **kwargs):
        settings = self.config.get("mode_settings", {})
        for event in str(settings.get("pick_events") or "").replace(",", " ").split():
            self.add_mode_event_handler(event, self._next)
        self.add_mode_event_handler("shot_%s" % settings.get("start_shot", "scoop"), self._start)
        for event in ("episode_started", "episode_won", "episode_lost"):
            self.add_mode_event_handler(event, self._changed, priority=-10)
        self._phase = False
        self._settle()
        self.delay.add(int(BLINK * 1000), self._blink, "picker_blink")

    def mode_stop(self, **kwargs):
        self.delay.remove("picker_blink")
        for entry in self.episodes:
            lamp = self.machine.lights.get(entry["light"])
            if lamp:
                lamp.remove_from_stack_by_key(KEY)

    def _settle(self):
        """Make the pick a legal one, and tell the HUD its title."""
        open_ones = self._open()
        if not open_ones:                           # every episode is won
            self.machine.events.post("all_episodes_won")
            for entry in self.episodes:
                self.player["%s_state" % entry["mode"]] = ""
            open_ones = self._open()
        pick = self.player["episode_pick"] or 0
        if pick not in open_ones and open_ones:
            pick = next((n for n in open_ones if n > pick), open_ones[0])
        self.player["episode_pick"] = pick
        if self.episodes:
            self.player["episode_next"] = getattr(self.machine.modes[self.episodes[pick]["mode"]], "title", "")
        self._paint()

    def _changed(self, **kwargs):
        self._settle()

    def _next(self, **kwargs):
        """Move the pick to the next episode not yet won. Not while one is running."""
        if self._running():
            return
        open_ones = self._open()
        if len(open_ones) < 2:
            return
        pick = self.player["episode_pick"] or 0
        self.player["episode_pick"] = next((n for n in open_ones if n > pick), open_ones[0])
        fx(self.machine, "spin")
        self._settle()

    def _start(self, **kwargs):
        if self.player["episode_ready"] == 1 and not self._running() and self.episodes:
            entry = self.episodes[self.player["episode_pick"] or 0]
            flash(self.machine, [entry["light"]], getattr(self.machine.modes[entry["mode"]], "color", "white"), times=4)
            self.machine.events.post("start_episode_%s" % entry["mode"])

    # ---- the lamps ----
    def _blink(self):
        self._phase = not self._phase
        self._paint()
        self.delay.add(int(BLINK * 1000 / (2 if self._running() else 1)), self._blink, "picker_blink")

    def _paint(self):
        running = self._running()
        pick = self.player["episode_pick"] or 0
        for n, entry in enumerate(self.episodes):
            lamp = self.machine.lights.get(entry["light"])
            if not lamp:
                continue
            color = getattr(self.machine.modes[entry["mode"]], "color", "ffffff")
            blinking = entry is running or (running is None and n == pick)
            if self._won(entry) or (blinking and self._phase):
                lamp.color(color, key=KEY, priority=self.priority)
            else:
                lamp.remove_from_stack_by_key(KEY)
