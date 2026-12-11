"""Lanes, the mystery award and the video mode: three things a game's base mode can ask for in mode_settings.

LANES. A set of lanes with a lamp each. A ball through one lights it; the flippers move the lit ones along
(left flipper left, right flipper right), so a ball can be steered to an unlit lane. All lit: they go out
and `complete` is posted.

    lanes:
      events: [s_outlane_left_active, s_inlane_left_active, s_inlane_right_active, s_outlane_right_active]
      lights: [l_jane_j, l_jane_a, l_jane_n, l_jane_e]
      color: ff8ad1
      score: 3000
      complete: jane_complete

MYSTERY. `lit_by` lights it; the next `shot` collects it. The ball is held there (the game's config has a
ball hold for it, enabled by mystery_lit and released by mystery_release) while the display spins through
the awards and lands on one, drawn by weight. Then the award happens.

    mystery:
      lit_by: jane_complete
      shot: scoop
      light: l_scoop_arrow
      awards:
        - {kind: points, name: A SUSPICIOUSLY LARGE NUMBER, line: "...", points: 5000000, weight: 3}

  kinds: points (points)                 nothing
         letter                          the next multiplier target, as if it had been hit
         super (id)                      that super starts now
         extra                           the extra ball is lit
         bonus (by)                      the bonus multiplier goes up
         clock (seconds)                 more time on the running stage
         double (seconds, times)         everything scores `times` as much for a while
         dark (seconds, times)           the same, with the lamps out
         music (sound)                   that music plays until the game next changes it
         sounds                          the game's effects come from their _alt groups for the rest of the ball
         shake (seconds, points)         the shaker, and a little something
         video                           the video mode

VIDEO MODES. The display plays them and says how it went; this keeps the score and lets the ball go.
  `video: {games: [{id, name}, ...]}`: they are played in turn from a shuffled playlist, so the one that
  starts is never the one played last time. video_try_<id> starts one for trying out. A game's `music` is its own
  music, and its effects are the sounds video_<id>_move, _star, _points, _crash and _win where it has them.
  player values: video_on is 1 while one runs, video_game and video_name say which; video_lane (0 top) moves
  with the flippers, and video_left and video_right count every press.
  The display also posts video_points (points=N) for what a game's own things are worth.
  The display posts video_star (one collected), video_crash, and video_done (success=1 for getting through).
  It has its own music (`video: {music: music_video}`) and effects (the groups video_star, video_move,
  video_crash, video_win); the running episode's music comes back afterwards.
  With no word from the display it ends by itself.

To try an award: post mystery_next_<kind> (the dev console's event box). It lights the mystery, and the next
one collected is that kind.

Player values for the display: lanes_lit ("1,0,1,0"), mystery_lit, mystery_count, mystery_last ("NAME|line"),
mystery_reel ("NAME;NAME;..." to spin through), score_x and score_x_left (the multiplier and its seconds).
"""
from pincore.dice import dice
from pincore.hold import held
from pincore.lamps import flash
from pincore.shaker import shake
from pincore.voice import _groups, fx, say

KEY = "pincore_mystery"
REVEAL = 2200           # ms the display spins before the award lands
CARD = 2500             # ms its card then stays up


class Lanes:

    def __init__(self, mode, settings, flippers):
        self.mode, self.settings = mode, settings
        self.count = len(settings["events"])
        self.var = settings.get("var", "lanes")         # a second set of lanes keeps its own player values
        for n, event in enumerate(settings["events"]):
            mode.add_mode_event_handler(event, self._through, lane=n)
        for by, event in flippers.items():
            mode.add_mode_event_handler(event, self._move, by=by)
        if not isinstance(mode.player[self.var + "_made"], list) or len(mode.player[self.var + "_made"]) != self.count:
            mode.player[self.var + "_made"] = [0] * self.count
        self._paint()

    def _through(self, lane, **kwargs):
        made = list(self.mode.player[self.var + "_made"])
        self.mode.player["score"] += int(self.settings.get("score", 0))
        if not made[lane]:
            made[lane] = 1
            fx(self.mode.machine, "lit")
        if all(made):
            made = [0] * self.count
            self.mode.player[self.var + "_sets"] = (self.mode.player[self.var + "_sets"] or 0) + 1     # for the display
            flash(self.mode.machine, list(self.settings.get("lights", [])), self.settings.get("color", "white"), times=4)
            self.mode.machine.events.post(self.settings.get("complete", "lanes_set_complete"))
        self.mode.player[self.var + "_made"] = made
        self._paint()

    def _move(self, by, **kwargs):
        made = list(self.mode.player[self.var + "_made"])
        if any(made) and not all(made):
            self.mode.player[self.var + "_made"] = made[-by:] + made[:-by]          # right flipper: every lit lane one to the right
            self._paint()

    def _paint(self):
        made = self.mode.player[self.var + "_made"]
        self.mode.player[self.var + "_lit"] = ",".join(str(int(m)) for m in made)
        for n, name in enumerate(self.settings.get("lights", [])):
            lamp = self.mode.machine.lights.get(name)
            if lamp and made[n]:
                lamp.color(self.settings.get("color", "white"), key=KEY + "_" + self.var, priority=self.mode.priority)
            elif lamp:
                lamp.remove_from_stack_by_key(KEY + "_" + self.var)


class Mystery:

    def __init__(self, mode, settings):
        self.mode, self.settings = mode, settings
        self.awards = list(settings.get("awards") or [])
        self._own = []                          # extras this has added and not yet heard back about
        self._waiting = False
        mode.add_mode_event_handler(settings["lit_by"], self._light)
        mode.add_mode_event_handler("shot_" + settings["shot"], self._collect, priority=10)
        mode.add_mode_event_handler("player_score", self._scored)
        mode.add_mode_event_handler("video_star", self._video_star)
        mode.add_mode_event_handler("video_done", self._video_done)
        mode.add_mode_event_handler("video_points", self._video_points)
        self._video_paid = 0
        for game in (settings.get("video") or {}).get("games") or []:          # for trying one out: post video_try_<id>
            mode.add_mode_event_handler("video_try_" + game["id"], self._video_start, game=game["id"])
        mode.add_mode_event_handler("video_crash", lambda **kwargs: self._video_fx("crash"))
        mode.add_mode_event_handler("video_bonus", lambda **kwargs: self._video_fx("win"))
        for by, event in mode._flippers.items():
            mode.add_mode_event_handler(event, self._video_move, by=by)
        self._forced = None
        self._picked = None
        for kind in sorted({a["kind"] for a in self.awards}):          # for trying one out: post mystery_next_<kind>
            mode.add_mode_event_handler("mystery_next_" + kind, self._force, kind=kind)
        player = mode.player
        player["alt_fx"] = 0                    # a new ball: the ordinary effects again
        player["video_on"] = 0
        if (player["score_x_left"] or 0) > 0:     # a multiplier was running when the last ball ended
            mode.delay.reset(name="mystery_x", ms=1000, callback=self._x_tick)
        else:
            player["score_x"] = 1
        self._blink_on = False
        if player["mystery_lit"] == 1:
            mode.machine.events.post("mystery_lit")
        mode.delay.reset(name="mystery_blink", ms=260, callback=self._blink)

    @property
    def player(self):
        return self.mode.player

    # ---- lit, and collected ----
    def _light(self, **kwargs):
        if self.player["mystery_lit"] == 1:
            return
        self.player["mystery_lit"] = 1
        fx(self.mode.machine, "fanfare")
        self.mode.machine.events.post("mystery_lit")

    def _blink(self):
        self._blink_on = not self._blink_on
        lamp = self.mode.machine.lights.get(self.settings.get("light") or "")
        if lamp and self.player["mystery_lit"] == 1 and self._blink_on:
            lamp.color("b08cff", key=KEY, priority=self.mode.priority + 500)
        elif lamp:
            lamp.remove_from_stack_by_key(KEY)
        self.mode.delay.reset(name="mystery_blink", ms=260, callback=self._blink)

    def _collect(self, **kwargs):
        if self.player["mystery_lit"] != 1 or self._waiting or not self.awards:
            return
        if self._picked is None and self.mode.claims(self.settings["shot"]):      # this shot starts a multiball now: the mystery stays lit
            return
        machine = self.mode.machine
        self.player["mystery_lit"] = 0
        award = self._draw()
        names = [a["name"] for a in self.awards if a is not award]
        dice(machine).shuffle(names)
        self.player["mystery_reel"] = ";".join(names[:12])
        self.player["mystery_last"] = "%s|%s" % (award["name"], award.get("line", ""))
        self.player["mystery_count"] = (self.player["mystery_count"] or 0) + 1
        fx(machine, "stage")
        self._waiting = True
        self.mode.delay.reset(name="mystery_award", ms=REVEAL, callback=self._give, award=award)

    def _force(self, kind, **kwargs):
        self._forced = kind
        self._light()

    def give(self, index):
        """Give the award at this place in the list now, spin and all: the dev console's buttons."""
        if self._waiting or not 0 <= index < len(self.awards):
            return
        self._picked = self.awards[index]
        self.player["mystery_lit"] = 1
        self._collect()

    def _draw(self):
        """One award by weight. One that cannot happen now (a super already running, a second video mode) is left out."""
        able = [a for a in self.awards if self._can(a)]
        if self._picked is not None:                        # the dev console asked for this very one
            award, self._picked = self._picked, None
            return award
        if self._forced:
            wanted, self._forced = [a for a in self.awards if a["kind"] == self._forced], None
            if wanted:
                return wanted[0]
        total = sum(int(a.get("weight", 1)) for a in able)
        pick = dice(self.mode.machine).randrange(max(1, total))
        for award in able:
            pick -= int(award.get("weight", 1))
            if pick < 0:
                return award
        return able[-1]

    def _can(self, award):
        kind, mode = award["kind"], self.mode
        if kind == "letter":
            return bool(self._next_letter())
        if kind == "super":
            return hasattr(mode, "supers") and any(s["id"] == award.get("id") and mode.supers._get(s, "left") == 0 for s in mode.supers.list)
        if kind == "extra":
            return self.player["extra_lit"] != 1
        if kind == "clock":
            running = mode._running()
            return bool(running) and mode.machine.modes[running]._left > 0
        if kind in ("double", "dark"):
            return (self.player["score_x_left"] or 0) == 0
        return True

    def _next_letter(self):
        events = (self.mode.settings.get("multiplier") or {}).get("events", [])
        made = self.player["episode_x_made"] or []
        return next((event for n, event in enumerate(events) if n not in made), None)

    # ---- the awards ----
    def _give(self, award):
        self._waiting = False
        machine, player, mode, kind = self.mode.machine, self.player, self.mode, award["kind"]
        release = True
        if kind == "points":
            player["score"] += int(award.get("points", 0))
        elif kind == "letter":
            machine.events.post(self._next_letter())
        elif kind == "super":
            mode.supers._start(next(s for s in mode.supers.list if s["id"] == award["id"]))
            mode.supers._show()
        elif kind == "extra":
            player["extra_lit"] = 1
            machine.events.post("extra_ball_lit")
        elif kind == "bonus":
            player["bonus_x"] = (player["bonus_x"] or 1) + int(award.get("by", 1))
        elif kind == "clock":
            running = machine.modes[mode._running()]
            running._left += int(award.get("seconds", 15))
            player["episode_time"] = running._left
        elif kind in ("double", "dark"):
            player["score_x"] = int(award.get("times", 2))
            player["score_x_left"] = int(award.get("seconds", 20))
            if kind == "dark":
                for lamp in machine.lights.items_tagged("gi"):
                    lamp.color("000000", key=KEY + "_dark", priority=20000)
            mode.delay.reset(name="mystery_x", ms=1000, callback=self._x_tick)
        elif kind == "music":
            machine.events.post("play_" + award["sound"])
        elif kind == "sounds":
            player["alt_fx"] = 1
        elif kind == "shake":
            shake(machine, float(award.get("seconds", 2)))
            player["score"] += int(award.get("points", 0))
        elif kind == "video":
            release = False
            self.mode.delay.reset(name="mystery_video_go", ms=CARD, callback=self._video_start)       # once the award's card has gone
        if kind != "nothing":
            fx(machine, "jackpot" if kind in ("extra", "double", "dark", "super") else "lit")
            flash(machine, "insert", "b08cff", times=3)
        else:
            say(machine, "groan")
        machine.events.post("mystery_awarded", kind=kind, name=award["name"])
        if release:
            machine.events.post("mystery_release")

    # ---- everything scores more for a while ----
    def _scored(self, change=0, **kwargs):
        if self._own and self._own[0] == change:      # the extra this added itself: it is not scored again
            self._own.pop(0)
            return
        times = self.player["score_x"] or 1
        if times <= 1 or change <= 0:
            return
        extra = int(change) * (times - 1)
        self._own.append(extra)
        self.player["score"] += extra

    def _x_tick(self):
        if not held(self.mode.machine):
            left = (self.player["score_x_left"] or 0) - 1
            self.player["score_x_left"] = max(0, left)
            if left <= 0:
                self.player["score_x"] = 1
                for lamp in self.mode.machine.lights.items_tagged("gi"):
                    lamp.remove_from_stack_by_key(KEY + "_dark")
                return
        self.mode.delay.reset(name="mystery_x", ms=1000, callback=self._x_tick)

    # ---- the video modes ----
    def _video_game(self, wanted=None):
        """Which video mode: the one asked for, else the next of a shuffled playlist. Every game comes up once
        before any comes round again, and the same one never plays twice running. The playlist is the
        machine's, not a player's: it is whoever is watching that should not see a repeat."""
        games = (self.settings.get("video") or {}).get("games") or [{"id": "rush", "name": "VIDEO MODE"}]
        machine = self.mode.machine
        if wanted:
            chosen = next((g for g in games if g["id"] == wanted), games[0])
        else:
            deck = getattr(machine, "_pincore_video_deck", None)
            if not deck:
                deck = [g["id"] for g in games]
                dice(machine).shuffle(deck)
                if len(deck) > 1 and deck[-1] == getattr(machine, "_pincore_video_last", None):
                    deck.insert(0, deck.pop())               # the new round would open with the last one played: move it back
            pick = deck.pop()
            chosen = next(g for g in games if g["id"] == pick)
            machine._pincore_video_deck = deck
        machine._pincore_video_last = chosen["id"]
        return chosen

    def _video_fx(self, what):
        """A video mode's effect: the running game's own (video_<game>_<what>) if it has one, else the plain one."""
        groups = _groups(self.mode.machine)
        for group in ("video_%s_%s" % (self.player["video_game"], what), "video_" + what, "video_star"):
            if group in groups:
                return fx(self.mode.machine, group)

    def _video_start(self, game=None, **kwargs):
        video = self.settings.get("video") or {}
        chosen = self._video_game(game)
        player = self.player
        player["video_game"] = chosen["id"]
        player["video_name"] = chosen.get("name", "VIDEO MODE")
        player["video_lane"] = 1
        player["video_left"] = player["video_right"] = 0
        player["video_stars"] = 0
        self._video_paid = 0
        player["video_on"] = 1
        self.mode.machine.events.post("play_" + str(chosen.get("music") or video.get("music", "music_video")))
        self.mode.machine.events.post("video_mode_started", game=chosen["id"])
        self.mode.delay.reset(name="mystery_video", ms=int(video.get("longest", 34)) * 1000, callback=self._video_done)

    def _video_move(self, by, **kwargs):
        if self.player["video_on"] != 1:
            return
        side = "video_right" if by > 0 else "video_left"          # every press is counted: some games only want to know that
        self.player[side] = (self.player[side] or 0) + 1
        lanes = int((self.settings.get("video") or {}).get("lanes", 3))
        was = self.player["video_lane"] or 0
        self.player["video_lane"] = max(0, min(lanes - 1, was + by))
        self._video_fx("move")

    def _video_star(self, **kwargs):
        if self.player["video_on"] == 1:
            self.player["video_stars"] = (self.player["video_stars"] or 0) + 1
            self._video_fx("star")
            self.player["score"] += int((self.settings.get("video") or {}).get("star", 250000))

    def _video_points(self, points=0, **kwargs):
        """The display says something in the game was worth this. It is believed, within reason."""
        if self.player["video_on"] != 1:
            return
        video = self.settings.get("video") or {}
        points = max(0, min(int(points or 0), int(video.get("most_each", 2000000)), int(video.get("most", 40000000)) - self._video_paid))
        if points:
            self._video_paid += points
            self.player["score"] += points
            self._video_fx("points")

    def _video_done(self, success=0, **kwargs):
        if self.player["video_on"] != 1:
            return
        self.mode.delay.remove("mystery_video")
        self.player["video_on"] = 0
        if int(success or 0) == 1:
            self.player["score"] += int((self.settings.get("video") or {}).get("finish", 3000000))
            self._video_fx("win")
        running = self.mode._running()                      # the music that was on comes back
        music = getattr(self.mode.machine.modes[running], "music", "") if running else ""
        self.mode.machine.events.post("play_" + (music or str((self.settings.get("video") or {}).get("after", "music_main"))))
        self.mode.machine.events.post("video_mode_ended", success=int(success or 0), stars=self.player["video_stars"] or 0)
        self.mode.machine.events.post("mystery_release")
