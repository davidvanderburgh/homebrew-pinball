"""Which episode plays next: a game's base mode, for games that are always in an episode.

The game's base mode lists its characters, each with a lamp and one or more
episodes, and its wizard modes:

    mode_settings:
      episodes:
        - {who: george, light: l_george, modes: [space_car, button]}
        - {who: jane,   light: l_jane,   modes: [shopping, driving]}
      wizards:
        - {after: 3, mode: jetscreamer, light: l_jet_screamer}
        - {locks: {shot: scoop, need: 3, start: saucer, light: <lamp>, start_light: <lamp>}, mode: rivals}
          a multiball started by locking balls: the lock shot locks one (virtual: it comes straight back), any time
          outside a wizard, and with `need` locked the start shot begins it at once. A running episode waits and
          comes back when the multiball is over. Player values locks_made and locks_need.
        - {after: [rivals, orbitcity], start: scoop, mode: jetscreamer}
          with `start`, a wizard that is due is lit instead of coming next, and that shot begins it at once.
        - {after: all, mode: finale}
      choose: {next: s_flipper_right_active, back: s_flipper_left_active, start: s_launch_active, lock_after: 30}
      boost_event: george_complete
      boost: 2000000

and uses this class as its code. Then, for each player:
  - their first ball opens with an INTRO: a fanfare, a rumble, a flash of every
    insert and the event `game_intro` (for a light show), while the display
    shows the game's title for INTRO seconds (player value intro_on; the first
    player's is the long one). Launching the ball cuts it short;
  - before their first ball is launched they CHOOSE an episode: the choice
    starts on one drawn at random (the display spins to it for under two
    seconds, so none is favoured), then the flippers step through every episode of every character,
    and launching starts the one showing. Both flippers together LOCK the
    choice in without launching (the cards stop, so the player can read the
    goal first; both again lets go), and so does `lock_after` seconds with
    no flipper pressed. Player value episode_locked says so
    (the display shows the list: player values episode_choosing, episode_pick,
    episode_variant and episode_menu, which is WHO:TITLE|colour|blurb/TITLE|colour|blurb;WHO:...);
  - they are always in an episode: when one ends, the next character not yet
    won starts by itself, with one of that character's episodes drawn at random;
  - winning any of a character's episodes lights that character's lamp, in the
    episode's colour; the running one's lamp blinks;
  - a wizard mode starts in place of the next episode once `after` characters
    are lit, or, with a list of modes for `after`, once all of those have
    been played;
  - with every character lit the episodes not yet won come round (the other
    one of each character), and with every episode won the `after: all`
    wizard starts: the finale. After it everything can be won again;
  - the boost_event adds `boost` to the running episode's value;
  - `multiplier: {events: [...], step: 10}`: each different one of those events adds `step` percent to what the
    running episode pays (player value episode_x: 100, 110 ...). An episode ending puts it back to 100 and
    posts episode_multiplier_reset, for the game to put its lamps out;
  - EXTRA BALL: `extra_ball: {at: [2, 6], target: <event>, light: <lamp>, again: <lamp>}` lights the
    extra ball target when the player has won that many episodes; hitting it while lit gives an extra
    ball (the `again` lamp is on while one is owed). Player values extra_lit and extra_count;
  - for the display, locks_note says what the next multiball still needs (a multiball opens by
    locking balls: pincore.stages.park), so a player with no locks to make knows how to earn them;
  - CO-OP: with the operator setting "Co-op play" on, or CO-OP chosen from the game menu
    (pincore.challenge: both flippers held in attract), the players of a game share one season:
    episodes won, wizard modes played and the episode in progress (with its
    stage and value) pass from each player's ball to the next player's. Only
    the first player chooses an episode. Scores stay each player's own.
    Player value `coop` is 1 in such a game.

In a CHALLENGE game (pincore.challenge) none of that applies: the one mode
chosen in attract starts by itself, and when it ends nothing follows.

Skill shots (pincore.skill), the orbit's up post (pincore.post), the supers (pincore.supers), combos (pincore.combos) and the end-of-ball
bonus (pincore.bonus) are set up here too, from the same mode_settings.
"""
import copy

from mpf.core.mode import Mode

from pincore.bonus import listen as bonus_listen
from pincore.challenge import listen as challenge_listen
from pincore.combos import Combos
from pincore.dice import dice
from pincore.guide import listen as guide_listen
from pincore.lamps import flash
from pincore.mystery import Lanes, Mystery
from pincore.players import listen as players_listen
from pincore.post import Post
from pincore.records import listen as records_listen
from pincore.shaker import listen as shaker_listen, shake
from pincore.skill import Skill
from pincore.supers import Supers
from pincore.tilt import listen as tilt_listen
from pincore.voice import fx, listen as voice_listen, say

KEY = "pincore_picker"
#: per episode or wizard mode, what a co-op game passes from player to player
SHARED_PER_MODE = ("state", "stage", "picks", "resumes", "memory", "value")
SHARED = ("episodes_won", "episodes_done", "episode_pick", "episode_variant", "episode_chosen", "episode_next")
BLINK = 0.3            # seconds a lamp is on, then off
PAUSE = 3.0            # seconds between one episode ending and the next starting
INTRO = 3.0            # seconds the first player's intro lasts; the others get half
TICKS = (0, 80, 170, 270, 380, 510, 660, 840, 1060, 1340, 1700)      # ms: the opening spin's clicks, slowing
BOTH = 0.6             # seconds: a second flipper this soon after the first, with the first still held, is "both"
SPIN = 1800            # ms the display's opening spin takes: the flippers do not choose until it has landed


class Picker(Mode):

    def mode_init(self):
        bonus_listen(self.machine)
        records_listen(self.machine)
        challenge_listen(self.machine)
        players_listen(self.machine, self.settings.get("trophies"))
        self.machine.events.add_handler("ball_ending", self._share_out, priority=-100)     # after the modes have stopped
        shaker_listen(self.machine)
        tilt_listen(self.machine)
        voice_listen(self.machine)
        guide_listen(self)

    # ---- what the game said ----
    @property
    def settings(self):
        return self.config.get("mode_settings", {})

    def _remark(self, remark, **kwargs):
        if self._running() in remark.get("modes", []):
            say(self.machine, remark["say"], must=True)

    @property
    def episodes(self):
        return self.settings.get("episodes") or []

    @property
    def wizards(self):
        return self.settings.get("wizards") or []

    def _state(self, mode):
        return self.player["%s_state" % mode] or ""

    def _won(self, entry):
        return any(self._state(mode) == "won" for mode in entry["modes"])

    def _lit(self):
        return sum(1 for entry in self.episodes if self._won(entry))

    def _running(self):
        """The mode name of the episode or wizard in progress, or None."""
        names = [m for entry in self.episodes for m in entry["modes"]] + [w["mode"] for w in self.wizards]
        return next((m for m in names if self._state(m) == "running"), None)

    def _card(self, mode):
        """TITLE|colour|blurb: what the choosing screen shows for an episode."""
        episode = self.machine.modes[mode]
        return "|".join((self._title(mode), getattr(episode, "color", "ffffff"), getattr(episode, "blurb", "")))

    def _title(self, mode):
        return getattr(self.machine.modes[mode], "title", mode.upper())

    def _challenge(self):
        """The mode this game is a challenge of, or None in a normal game."""
        return self.machine.pincore_challenge.playing()

    # ---- co-op: one season for the whole table ----
    def _shared_keys(self):
        modes = [m for entry in self.episodes for m in entry["modes"]] + [w["mode"] for w in self.wizards]
        return ["%s_%s" % (mode, what) for mode in modes for what in SHARED_PER_MODE] + list(SHARED)

    def _coop(self):
        """Is this a co-op game? Decided as its first ball is served."""
        game = self.machine.game
        if getattr(self, "_coop_game", None) is not game:          # a new game
            try:
                wanted = int(self.machine.settings.get_setting_value("coop")) == 1
            except Exception:           # no such setting in this machine
                wanted = False
            self._coop_game = game
            self._coop_on = (wanted or self.machine.pincore_challenge.coop(game)) and not self._challenge()
            self._shared = None
        return self._coop_on

    def _share_in(self):
        """This player picks the season up where the last player left it."""
        if self._shared:
            for key, value in self._shared.items():
                self.player[key] = copy.deepcopy(value)
            running = self._running()                 # the episode the last player left in progress: carry it on
            if running and not self.machine.modes[running].active:
                self.machine.modes[running].start()

    def _share_out(self, **kwargs):
        game = self.machine.game
        if game and game.player and getattr(self, "_coop_game", None) is game and self._coop_on:
            self._shared = {key: copy.deepcopy(game.player[key]) for key in self._shared_keys()}

    # ---- the mode ----
    def mode_start(self, **kwargs):
        choose = self.settings.get("choose") or {}
        self._flippers = {1: choose.get("next", "s_flipper_right_active"), -1: choose.get("back", "s_flipper_left_active")}
        self._stepped = (0, 0.0)                      # the last step: which way, and when
        self.player["coop"] = 1 if self._coop() else 0
        if self.player["coop"]:
            self._share_in()
        if self.settings.get("skill"):
            self.skill = Skill(self, self.settings["skill"], self._flippers)
        if self.settings.get("post"):
            self.post = Post(self, self.settings["post"])
        if self.settings.get("supers"):
            self.supers = Supers(self, self.settings["supers"])
        if self.settings.get("combos"):
            self.combos = Combos(self, self.settings["combos"])
        if self.settings.get("lanes"):
            self.lanes = Lanes(self, self.settings["lanes"], self._flippers)
        for remark in self.settings.get("remarks") or []:        # a line for something that happens in certain episodes
            for event in remark["events"]:
                self.add_mode_event_handler(event, self._remark, remark=remark)
        if self.settings.get("top_lanes"):
            self.top_lanes = Lanes(self, dict(self.settings["top_lanes"], var="top_lanes"), self._flippers)
        if self.settings.get("mystery"):
            self.mystery = Mystery(self, self.settings["mystery"])
        self.add_mode_event_handler(self._flippers[1], self._step, by=1)
        self.add_mode_event_handler(self._flippers[-1], self._step, by=-1)
        self.add_mode_event_handler(choose.get("start", "s_launch_active"), self._chosen)
        for event in ("episode_won", "episode_lost"):
            self.add_mode_event_handler(event, self._ended, priority=-10)
        extra = self.settings.get("extra_ball") or {}
        if extra:
            self.add_mode_event_handler("episode_won", self._extra_due, priority=-20)
            self.add_mode_event_handler(extra["target"], self._extra_hit)
        self.add_mode_event_handler("episode_started", self._paint_soon, priority=-10)
        for n, event in enumerate((self.settings.get("multiplier") or {}).get("events", [])):
            self.add_mode_event_handler(event, self._letter, letter=n)
        if self.settings.get("multiplier"):
            self.add_mode_event_handler("episode_won", self._letters_off)
            self.add_mode_event_handler("episode_lost", self._letters_off)
        if self.settings.get("boost_event"):
            self.add_mode_event_handler(self.settings["boost_event"], self._boost)
        for wizard in self.wizards:                       # a multiball started by locking balls
            locks = wizard.get("locks")
            if locks:
                self.add_mode_event_handler("shot_" + locks["shot"], self._ball_lock, wizard=wizard)
                self.add_mode_event_handler("shot_" + locks["start"], self._locks_start, wizard=wizard)
                self.player["locks_need"] = int(locks.get("need", 3))
            elif wizard.get("start"):                     # lit when it is due, and started by a shot
                self.add_mode_event_handler("shot_" + wizard["start"], self._lit_start, wizard=wizard)
        self.player["episode_menu"] = ";".join(
            "%s:%s" % (entry["who"].upper(), "/".join(self._card(m) for m in entry["modes"])) for entry in self.episodes)
        self._phase = False
        self._paint()
        self.delay.add(int(BLINK * 1000), self._blink, "picker_blink")
        if self.player["intro_seen"] != 1:            # this player's first ball: the intro, then the rest
            self.player["intro_seen"] = 1
            self.player["intro_on"] = 1
            fx(self.machine, "fanfare")
            shake(self.machine, 0.7)
            flash(self.machine, "insert", "white", times=6, ms=90)
            self.machine.events.post("game_intro", player=self.player.number)
            first = self.player.number == 1
            self.delay.add(int(INTRO * 1000 * (1.0 if first else 0.5)), self._after_intro, "picker_intro")
        else:
            self._after_intro()

    def _after_intro(self):
        self.delay.remove("picker_intro")
        self.player["intro_on"] = 0
        players = self.machine.pincore_players
        if players.wants(self.player):                # a saved player says who they are first (pincore.players)
            players.choose(self.player, self._enter)
        else:
            self._enter()

    def _enter(self):
        """The ball is ready to be played: a challenge's mode, the choice of episode, or the next one."""
        challenge = self._challenge()
        self.player["challenge"] = 1 if challenge else 0
        if challenge:                                 # one mode, started as the ball is served; nothing to choose
            if not self._state(challenge):
                self.player["episode_chosen"] = 1
                self.player["episode_next"] = self._title(challenge)
                self.delay.add(1000, self._begin, "picker_next", mode=challenge)
        elif self.player["episode_chosen"] != 1:
            self.player["episode_choosing"] = 1
            self._land()
            self._show_pick()
        elif not self._running():
            self.delay.add(1000, self._next, "picker_next")      # a new ball with nothing running: straight into the next
        self._paint()

    def mode_stop(self, **kwargs):
        self.delay.remove("picker_blink")
        self.delay.remove("picker_next")
        self.delay.remove("picker_spin")
        self.delay.remove("picker_lock")
        self.delay.remove("picker_intro")
        for n in range(len(TICKS)):
            self.delay.remove("picker_tick_%d" % n)
        for part in ("combos", "supers", "post"):         # their lamps go back to what they were, and the post goes down
            if getattr(self, part, None):
                getattr(self, part).stop()
        for entry in self.episodes + self.wizards:
            lamp = self.machine.lights.get(entry.get("light") or "")
            if lamp:
                lamp.remove_from_stack_by_key(KEY)

    # ---- choosing, before the first launch ----
    def _flat(self):
        return [(c, v) for c, entry in enumerate(self.episodes) for v in range(len(entry["modes"]))]

    def _land(self):
        """Start the choice on an episode drawn at random, with the clicks of the display's spin."""
        self.player["episode_pick"], self.player["episode_variant"] = dice(self.machine).choice(self._flat())
        for n, ms in enumerate(TICKS):
            self.delay.add(ms + 1, self._tick, "picker_tick_%d" % n)
        self._spinning = True
        self.delay.reset(name="picker_spin", ms=SPIN, callback=self._landed)

    def _landed(self):
        self._spinning = False
        if self.player["episode_choosing"] == 1:
            fx(self.machine, "lit")
            self._idle()

    def _idle(self):
        """Start the walk-away clock again: this long with no flipper pressed locks the choice in."""
        seconds = (self.settings.get("choose") or {}).get("lock_after", 30)
        if seconds:
            self.delay.reset(name="picker_lock", ms=int(seconds * 1000), callback=self._lock)

    def _held(self, by):
        """Is the flipper that steps `by` being held?"""
        name = self._flippers[by].rsplit("_active", 1)[0]
        switch = self.machine.switches.get(name)
        return bool(switch) and self.machine.switch_controller.is_active(switch)

    def _lock(self, on=True):
        if self.player["episode_choosing"] != 1:
            return
        self.player["episode_locked"] = 1 if on else 0
        self.delay.remove("picker_lock")
        if on:
            fx(self.machine, "lit")
            shake(self.machine, 0.25)
            entry = self.episodes[self.player["episode_pick"] or 0]
            flash(self.machine, [entry["light"]], getattr(
                self.machine.modes[entry["modes"][self.player["episode_variant"] or 0]], "color", "white"), times=3)
        else:
            self._idle()
        self._paint()

    def _tick(self):
        if self.player["episode_choosing"] == 1:
            fx(self.machine, "spin")

    def _step(self, by=1, **kwargs):
        if self.player["episode_choosing"] != 1 or getattr(self, "_spinning", False):
            return
        now = self.machine.clock.get_time()
        was, when = self._stepped
        if self._held(-by):                           # both flippers: lock the choice in, or let it go
            if was == -by and now - when < BOTH and self.player["episode_locked"] != 1:
                self._move(by)                        # the first flipper of the pair stepped: put that back
            self._stepped = (0, 0.0)
            self._lock(self.player["episode_locked"] != 1)
            return
        if self.player["episode_locked"] == 1:
            return
        self._stepped = (by, now)
        self._move(by)
        fx(self.machine, "spin")
        self._idle()

    def _move(self, by):
        flat = self._flat()
        at = flat.index((self.player["episode_pick"] or 0, self.player["episode_variant"] or 0))
        self.player["episode_pick"], self.player["episode_variant"] = flat[(at + by) % len(flat)]
        self._show_pick()

    def _show_pick(self):
        entry = self.episodes[self.player["episode_pick"] or 0]
        self.player["episode_next"] = self._title(entry["modes"][self.player["episode_variant"] or 0])
        self._paint()

    def _chosen(self, **kwargs):
        if self.player["intro_on"] == 1:              # launched during the intro: cut it short and go
            self._after_intro()
        if self.player["episode_choosing"] != 1:
            return
        self.player["episode_choosing"] = 0
        self.player["episode_locked"] = 0
        self.delay.remove("picker_lock")
        self.player["episode_chosen"] = 1
        entry = self.episodes[self.player["episode_pick"] or 0]
        self._begin(entry["modes"][self.player["episode_variant"] or 0], entry.get("light"))

    # ---- always in an episode ----
    def _begin(self, mode, light=None):
        if light:
            flash(self.machine, [light], getattr(self.machine.modes[mode], "color", "white"), times=4)
        self.machine.events.post("start_episode_%s" % mode)

    def _ended(self, **kwargs):
        self._paint()
        if self._challenge():                         # a challenge is its one mode: over
            self.delay.reset(name="picker_next", ms=int(PAUSE * 1000), callback=self.machine.pincore_challenge.over)
            return
        self.delay.reset(name="picker_next", ms=int(PAUSE * 1000), callback=self._next)

    # ---- ball locks ----
    def _locking(self, wizard):
        """May this wizard's locks be made now? Not once it has been played, nor while any wizard runs."""
        running = self._running()
        return (not self._state(wizard["mode"]) and running not in [w["mode"] for w in self.wizards]
                and self.player["episode_choosing"] != 1 and self.player["intro_on"] != 1)

    def claims(self, shot):
        """Would this shot start a multiball right now? Then it is not free for anything else (the mystery waits)."""
        for wizard in self.wizards:
            if not self._locking(wizard):
                continue
            locks = wizard.get("locks")
            if locks and locks["start"] == shot and (self.player["locks_made"] or 0) >= int(locks.get("need", 3)):
                return True
            if not locks and wizard.get("start") == shot and self._due(wizard):
                return True
        return False

    def _ball_lock(self, wizard, **kwargs):
        """The lock shot was made: one more ball is locked. The locks are virtual: the ball comes straight back."""
        need = int(wizard["locks"].get("need", 3))
        made = self.player["locks_made"] or 0
        if not self._locking(wizard) or made >= need:
            return
        made += 1
        self.player["locks_made"] = made
        self.player["score"] += int(wizard["locks"].get("points", 0))
        fx(self.machine, "fanfare" if made >= need else "lit")
        flash(self.machine, "insert", getattr(self.machine.modes[wizard["mode"]], "color", "white"), times=4 if made >= need else 2)
        shake(self.machine, 0.6 if made >= need else 0.3)
        self.machine.events.post("ball_locked", locked=made, need=need)
        self._paint()

    def _locks_start(self, wizard, **kwargs):
        """The start shot with every lock made: the multiball begins now. A running episode waits and comes back after it."""
        if not self._locking(wizard) or (self.player["locks_made"] or 0) < int(wizard["locks"].get("need", 3)):
            return
        self.player["locks_made"] = 0
        self._interrupt(wizard)

    def _due(self, wizard):
        """Has what this wizard waits for happened? (Not for one started by locks.)"""
        after = wizard.get("after")
        if isinstance(after, (list, tuple)):              # once these modes have been played
            return all(self._state(mode) for mode in after)
        return after not in (None, "all") and self._lit() >= after

    def _lit_start(self, wizard, **kwargs):
        """The start shot of a wizard that is lit: it begins now."""
        if self._due(wizard) and self._locking(wizard):
            self._interrupt(wizard)

    def _interrupt(self, wizard):
        """Begin this wizard at once. A running episode waits and comes back after it."""
        running = self._running()
        self.delay.remove("picker_next")

        def go(**kwargs):
            self._begin(wizard["mode"], wizard.get("light"))
            self._paint()
        if running:
            self.machine.modes[running].state = "paused"      # not lost, and no resume spent
            self.player["episode_paused"] = running
            self.machine.modes[running].stop(callback=go)     # the wizard starts once the episode has put its things away
        else:
            go()

    def _next(self):
        """Start whatever comes next: an episode a multiball interrupted, a wizard that is due, or the next character not yet lit."""
        if self._running() or self.player["episode_choosing"] == 1 or not self.machine.game:
            return
        paused = self.player["episode_paused"]
        if paused and self._state(paused) == "paused":
            self.player["episode_paused"] = ""
            self.machine.modes[paused].player = self.player
            self.machine.modes[paused].state = "running"
            self._begin(paused)
            return
        lit = self._lit()
        for wizard in self.wizards:
            if wizard.get("locks") or wizard.get("start"):       # started by its locks or its shot, never by coming next
                continue
            if self._due(wizard) and not self._state(wizard["mode"]):
                self._begin(wizard["mode"], wizard.get("light"))
                return
        open_ones = [n for n, entry in enumerate(self.episodes) if not self._won(entry)]
        if not open_ones:                           # every character is lit: the episodes not yet won come round
            open_ones = [n for n, entry in enumerate(self.episodes)
                         if any(self._state(mode) != "won" for mode in entry["modes"])]
        if not open_ones:                           # every episode is won: the finale
            finale = next((w for w in self.wizards if w.get("after") == "all" and not self._state(w["mode"])), None)
            if finale:
                flash(self.machine, "insert", getattr(self.machine.modes[finale["mode"]], "color", "white"), times=8)
                self._begin(finale["mode"], finale.get("light"))
                return
        if not open_ones:                           # and after the finale: go round again
            for entry in self.episodes:
                for mode in entry["modes"]:
                    self.player["%s_state" % mode] = ""
            for wizard in self.wizards:
                self.player["%s_state" % wizard["mode"]] = ""
            self.machine.events.post("all_episodes_won")
            open_ones = list(range(len(self.episodes)))
        last = self.player["episode_pick"] or 0
        pick = next((n for n in open_ones if n > last), open_ones[0])
        entry = self.episodes[pick]
        fresh = [v for v, mode in enumerate(entry["modes"]) if self._state(mode) != "won"]
        variant = dice(self.machine).choice(fresh or list(range(len(entry["modes"]))))
        self.player["episode_pick"], self.player["episode_variant"] = pick, variant
        self.player["episode_next"] = self._title(entry["modes"][variant])
        self._begin(entry["modes"][variant], entry.get("light"))

    # ---- the extra ball ----
    def _extra_due(self, **kwargs):
        """An episode was won: is that the count that lights the extra ball?"""
        marks = self.player["extra_marks"]
        if not isinstance(marks, list):
            marks = self.player["extra_marks"] = []
        won = self.player["episodes_won"] or 0
        for at in (self.settings.get("extra_ball") or {}).get("at", []):
            if won >= at and at not in marks:
                marks.append(at)
                self.player["extra_lit"] = 1
                fx(self.machine, "lit")
                self.machine.events.post("extra_ball_lit")
        self._paint()

    def _extra_hit(self, **kwargs):
        if self.player["extra_lit"] != 1:
            return
        self.player["extra_lit"] = 0
        self.player.extra_balls += 1
        self.player["extra_count"] = (self.player["extra_count"] or 0) + 1
        fx(self.machine, "jackpot")
        say(self.machine, "bravo", must=True)
        shake(self.machine, 0.8)
        flash(self.machine, "insert", "white", times=6)
        self.machine.events.post("extra_ball_collected")
        self._paint()

    def _locks_note(self):
        """What the next multiball still needs, for a player with no locks to make yet."""
        lit = self._lit()
        for wizard in self.wizards:
            if self._state(wizard["mode"]):
                continue
            title, after = self._title(wizard["mode"]), wizard.get("after")
            locks = wizard.get("locks")
            if locks:
                left = int(locks.get("need", 3)) - (self.player["locks_made"] or 0)
                if left > 0:
                    return "LOCK %d MORE AT THE %s" % (left, locks["shot"].upper())
                return "SHOOT THE %s: %s" % (locks["start"].upper(), title)
            if isinstance(after, (list, tuple)):
                left = [self._title(mode) for mode in after if not self._state(mode)]
                if left:
                    return "PLAY %s FOR %s" % (" AND ".join(left), title)
                return "SHOOT THE %s: %s" % (wizard["start"].upper(), title) if wizard.get("start") else "%s IS NEXT" % title
            if after == "all":
                return "WIN EVERY EPISODE FOR %s" % title
            if lit >= after:
                return "%s IS NEXT" % title
            return "LIGHT %d MORE CHARACTER%s FOR %s" % (after - lit, "" if after - lit == 1 else "S", title)
        return ""

    def _letter(self, letter, **kwargs):
        """One of the multiplier's targets: each different one adds a step to what the running episode pays."""
        made = list(self.player["episode_x_made"] or [])
        if letter in made:
            return
        made.append(letter)
        self.player["episode_x_made"] = made
        self.player["episode_x"] = 100 + int((self.settings["multiplier"].get("step", 10))) * len(made)

    def _letters_off(self, **kwargs):
        """An episode is over: the multiplier goes back to 1X for the next one."""
        self.player["episode_x_made"] = []
        self.player["episode_x"] = 100
        self.machine.events.post("episode_multiplier_reset")

    def _boost(self, **kwargs):
        running = self._running()
        if running:
            mode = self.machine.modes[running]
            mode.value += int(self.settings.get("boost", 2000000))
            flash(self.machine, "insert", mode.color, times=3)
            shake(self.machine, 0.4)
            say(self.machine, "cheer")

    # ---- the lamps ----
    def _paint_soon(self, **kwargs):
        self._paint()

    def _blink(self):
        self._phase = not self._phase
        self._paint()
        self.delay.add(int(BLINK * 1000 / (2 if self._running() else 1)), self._blink, "picker_blink")

    def _paint(self):
        self.player["locks_note"] = self._locks_note()
        extra = self.settings.get("extra_ball") or {}
        for lamp, on in ((extra.get("light"), self.player["extra_lit"] == 1 and self._phase),
                         (extra.get("again"), self.player.extra_balls > 0)):
            lamp = self.machine.lights.get(lamp or "")
            if lamp and on:
                lamp.color("white", key=KEY + "_extra", priority=self.priority)
            elif lamp:
                lamp.remove_from_stack_by_key(KEY + "_extra")
        for wizard in self.wizards:                       # the lock lamp is on while a ball can be locked; the start lamp blinks when all are
            locks = wizard.get("locks")
            if wizard.get("start") and wizard.get("light"):       # lit and waiting for its shot: its own lamp blinks
                lamp = self.machine.lights.get(wizard["light"])
                waiting = self.machine.game is not None and self._due(wizard) and self._locking(wizard)
                if lamp and waiting and self._phase:
                    lamp.color(getattr(self.machine.modes[wizard["mode"]], "color", "white"), key=KEY + "_lit", priority=self.priority + 1)
                elif lamp:
                    lamp.remove_from_stack_by_key(KEY + "_lit")
            if not locks:
                continue
            ready = (self.player["locks_made"] or 0) >= int(locks.get("need", 3))
            open_ = self.machine.game is not None and self._locking(wizard)
            for lamp, on in ((locks.get("light"), open_ and not ready), (locks.get("start_light"), open_ and ready and self._phase)):
                lamp = self.machine.lights.get(lamp or "")
                if lamp and on:
                    lamp.color(getattr(self.machine.modes[wizard["mode"]], "color", "white"), key=KEY + "_locks", priority=self.priority + 1)
                elif lamp:
                    lamp.remove_from_stack_by_key(KEY + "_locks")
        running = self._running()
        choosing = self.player["episode_choosing"] == 1
        pick = self.player["episode_pick"] or 0
        for n, entry in enumerate(self.episodes):
            lamp = self.machine.lights.get(entry["light"])
            if not lamp:
                continue
            won = next((m for m in entry["modes"] if self._state(m) == "won"), None)
            shown = running if running in entry["modes"] else (won or entry["modes"][0])
            color = getattr(self.machine.modes[shown], "color", "ffffff")
            blinking = running in entry["modes"] or (choosing and n == pick)
            if won or (blinking and self._phase):
                lamp.color(color, key=KEY, priority=self.priority)
            else:
                lamp.remove_from_stack_by_key(KEY)
        for wizard in self.wizards:
            lamp = self.machine.lights.get(wizard.get("light") or "")
            if not lamp:
                continue
            state = self._state(wizard["mode"])
            if state == "won" or (state == "running" and self._phase):
                lamp.color(getattr(self.machine.modes[wizard["mode"]], "color", "ffffff"), key=KEY, priority=self.priority)
            else:
                lamp.remove_from_stack_by_key(KEY)
