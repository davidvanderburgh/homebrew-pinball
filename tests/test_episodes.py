"""Every episode and wizard mode, and the picker that keeps the player in one, on virtual hardware."""
from unittest.mock import MagicMock

from test_space_car import GEORGE, SpaceCarCase

#: character index: (the two episode modes, their titles)
CHARACTERS = (
    (("space_car", "button"), ("THE SPACE CAR", "PUSH THE BUTTON")),
    (("shopping", "driving"), ("SHOPPING SPREE", "DRIVING LESSON")),
    (("concert", "diary"), ("THE BIG CONCERT", "DEAR DIARY")),
    (("science", "cadet"), ("SCIENCE FAIR", "SPACE CADET")),
    (("walkies", "catchase"), ("WALKIES", "CAT CHASE")),
    (("cleaning", "dayoff"), ("SPRING CLEANING", "THE DAY OFF")),
    (("repairs", "hideseek"), ("REPAIR JOB", "HIDE AND SEEK")),
)
SWITCH = {"scoop": "s_scoop", "captive": "s_captive_ball", "orbit_left": "s_orbit_left", "ramp": "s_ramp",
          "loop": "s_elroy_loop", "saucer": "s_saucer", "orbit_right": "s_orbit_right"}


class EpisodeCase(SpaceCarCase):

    def begin(self, who, variant=0, turn=None):
        """A game started with character `who`'s episode `variant` chosen and the ball launched."""
        self.start()
        self.player["episode_pick"], self.player["episode_variant"] = who, variant
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        mode = CHARACTERS[who][0][variant]
        if turn is not None:
            self.player["%s_picks" % mode] = [None, turn]
        return mode

    def shoot(self, shot):
        if shot in ("scoop", "saucer"):                 # a ball lands there and the game kicks it out
            self.hit_switch_and_run(SWITCH[shot], 5)
        else:
            self.tap(SWITCH[shot], 0.3)

    def play_out(self, mode):
        """Shoot whatever is lit, never the same shot twice running, until `mode` is over."""
        last = None
        for _ in range(300):               # a timed stage runs its whole clock
            if self.player["%s_state" % mode] != "running":
                return
            lit = [s for s in (self.player["episode_lit"] or "").split(",") if s]
            quick = [s for s in lit if s not in ("scoop", "saucer")]     # those two hold the ball for seconds
            lit = quick or lit
            choice = next((s for s in lit if s != last), lit[0] if lit else None)
            if choice is None:
                self.advance_time_and_run(1)
                continue
            last = choice
            self.shoot(choice)
        self.fail("%s never ended" % mode)


class TestIntro(EpisodeCase):

    def test_a_game_opens_with_an_intro_before_the_choice(self):
        self.home()
        self.machine.pincore_skill_off = True
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(1.5)
        self.assertEqual(1, self.player["intro_on"])
        self.assertEqual(0, self.player["episode_choosing"])                 # not yet
        self.advance_time_and_run(2)
        self.assertEqual(0, self.player["intro_on"])
        self.assertEqual(1, self.player["episode_choosing"])

    def test_launching_cuts_the_intro_short(self):
        self.home()
        self.machine.pincore_skill_off = True
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(1.5)
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.assertEqual(0, self.player["intro_on"])
        self.assertEqual(1, self.player["episode_on"])                       # straight into the episode it landed on
        self.assertEqual(1, self.machine.playfield.balls)

    def test_the_intro_is_once_a_player_not_every_ball(self):
        self.begin(0)
        self.drain()
        self.advance_time_and_run(4)
        self.assertEqual(2, self.player.ball)
        self.assertEqual(0, self.player["intro_on"])


class TestChoosing(EpisodeCase):

    def test_the_flippers_step_through_every_episode_before_the_first_launch(self):
        self.start()
        self.assertEqual(1, self.player["episode_choosing"])
        titles = [t for _, pair in CHARACTERS for t in pair]
        first = titles.index(self.player["episode_next"])
        seen = []
        for _ in range(14):
            seen.append(self.player["episode_next"])
            self.tap("s_flipper_right", 0.1)
        self.assertEqual(titles[first:] + titles[:first], seen)
        self.assertEqual(titles[first], self.player["episode_next"])         # and round again
        self.tap("s_flipper_left", 0.1)
        self.assertEqual(titles[first - 1], self.player["episode_next"])

    def test_the_choice_starts_on_an_episode_drawn_at_random(self):
        from pincore.dice import seed
        self.start()
        base = self.machine.modes["base"]
        landed = set()
        for n in range(40):
            seed(self.machine, n)
            base._land()
            landed.add((self.player["episode_pick"], self.player["episode_variant"]))
        self.assertGreater(len(landed), 9, "the spin keeps landing on the same few episodes")

    def test_launching_starts_the_one_chosen(self):
        self.start()
        for _ in range(14):
            if self.player["episode_next"] == "DRIVING LESSON":
                break
            self.tap("s_flipper_right", 0.1)
        self.assertEqual("DRIVING LESSON", self.player["episode_next"])
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.assertEqual("DRIVING LESSON", self.player["episode_title"])
        self.assertEqual("running", self.player["driving_state"])
        self.tap("s_flipper_right", 0.1)                                     # the flippers are flippers again
        self.assertEqual("DRIVING LESSON", self.player["episode_title"])

    def test_both_flippers_lock_the_choice_in_and_launching_starts_it(self):
        self.start()
        self.tap("s_flipper_right", 0.1)
        self.assertEqual("PUSH THE BUTTON", self.player["episode_next"])
        self.hit_switch_and_run("s_flipper_left", 0.1)                       # the first of the pair steps back...
        self.hit_switch_and_run("s_flipper_right", 0.1)                      # ...and the second puts it right and locks
        self.release_switch_and_run("s_flipper_left", 0.1)
        self.release_switch_and_run("s_flipper_right", 0.1)
        self.assertEqual(1, self.player["episode_locked"])
        self.assertEqual("PUSH THE BUTTON", self.player["episode_next"])
        self.tap("s_flipper_right", 0.1)                                     # locked: the flippers do not choose
        self.assertEqual("PUSH THE BUTTON", self.player["episode_next"])
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.assertEqual("running", self.player["button_state"])
        self.assertEqual(0, self.player["episode_locked"])

    def test_both_flippers_again_let_the_choice_go(self):
        self.start()
        for _ in range(2):
            self.hit_switch_and_run("s_flipper_left", 0.1)
            self.hit_switch_and_run("s_flipper_right", 0.1)
            self.release_switch_and_run("s_flipper_left", 0.1)
            self.release_switch_and_run("s_flipper_right", 0.1)
        self.assertEqual(0, self.player["episode_locked"])
        self.assertEqual("THE SPACE CAR", self.player["episode_next"])
        self.tap("s_flipper_right", 0.1)
        self.assertEqual("PUSH THE BUTTON", self.player["episode_next"])

    def test_thirty_seconds_untouched_locks_the_choice_in(self):
        self.start()
        self.tap("s_flipper_right", 0.1)                                     # the clock starts again at each press
        self.advance_time_and_run(25)
        self.assertEqual(0, self.player["episode_locked"])
        self.advance_time_and_run(6)
        self.assertEqual(1, self.player["episode_locked"])
        self.assertEqual(1, self.player["episode_choosing"])                 # locked, not launched

    def test_the_menu_lists_every_character_and_both_episodes(self):
        self.start()
        names = ("GEORGE", "JANE", "JUDY", "ELROY", "ASTRO", "ROSIE", "ORBITTY")
        rows = self.player["episode_menu"].split(";")
        self.assertEqual(7, len(rows))
        for n, row in enumerate(rows):
            who, cards = row.split(":")
            self.assertEqual(names[n], who)
            cards = [card.split("|") for card in cards.split("/")]
            self.assertEqual(list(CHARACTERS[n][1]), [card[0] for card in cards])
            for title, colour, blurb in cards:
                self.assertEqual(6, len(colour))
                self.assertTrue(blurb, "%s has no blurb" % title)


class TestAlwaysInAnEpisode(EpisodeCase):

    def test_winning_one_starts_the_next_character(self):
        mode = self.begin(1)
        self.play_out(mode)
        self.assertEqual("won", self.player["shopping_state"])
        self.advance_time_and_run(4)
        self.assertEqual(1, self.player["episode_on"])
        self.assertIn(self.player["episode_title"], CHARACTERS[2][1])        # Judy, either of her two

    def test_each_george_target_adds_a_tenth_to_what_the_episode_pays(self):
        mode = self.begin(1)
        self.assertEqual(100, self.player["episode_x"])
        self.tap(GEORGE[0], 0.2)
        self.tap(GEORGE[0], 0.2)                          # the same one again adds nothing
        self.assertEqual(110, self.player["episode_x"])
        for target in GEORGE[1:]:
            self.tap(target, 0.2)
        self.assertEqual(160, self.player["episode_x"])
        self.assertEqual(1, self.player["george_6"])      # all six stay lit for the rest of the episode
        won = []
        self.machine.events.add_handler("episode_won", lambda award=0, **kwargs: won.append(award))
        before = self.player["score"]
        self.play_out(mode)
        least = self.machine.modes[mode].least
        self.assertGreaterEqual(won[0], least * 160 // 100)
        self.assertGreaterEqual(self.player["score"] - before, least * 160 // 100)
        self.assertEqual(100, self.player["episode_x"])   # and the next episode starts again at 1X
        self.assertEqual(0, self.player["george_1"])


class TestRemarks(EpisodeCase):

    def heard(self):
        heard = []
        for name in ("ruhroh_1", "ruhroh_2"):
            self.machine.events.add_handler("play_" + name, lambda name=name, **kwargs: heard.append(name))
        return heard

    def test_astro_says_ruh_roh_when_a_ball_goes_down_an_outlane_in_his_episode(self):
        self.assertIn(self.begin(4), ("walkies", "catchase"))
        heard = self.heard()
        self.tap("s_outlane_left", 0.3)
        self.assertEqual(1, len(heard))
        self.tap("s_inlane_left", 0.3)                                       # an inlane is no trouble
        self.assertEqual(1, len(heard))

    def test_nobody_says_it_in_another_episode(self):
        self.begin(0)
        heard = self.heard()
        self.tap("s_outlane_right", 0.3)
        self.assertEqual([], heard)


class TestBonus(EpisodeCase):

    def lamp(self, name):
        return self.machine.lights[name].get_color() != [0, 0, 0]

    def test_the_jet_letters_light_move_with_the_flippers_and_go_out_when_all_three_are_made(self):
        self.begin(0)
        self.tap("s_lane_left", 0.1)
        self.assertEqual("1,0,0", self.player["top_lanes_lit"])
        self.assertTrue(self.lamp("l_lane_j"))
        self.assertFalse(self.lamp("l_lane_e"))
        self.tap("s_lane_left", 0.1)                                         # already lit: nothing new
        self.assertEqual("1,0,0", self.player["top_lanes_lit"])
        self.tap("s_flipper_right", 0.1)                                     # the lit letter moves right
        self.assertEqual("0,1,0", self.player["top_lanes_lit"])
        self.assertFalse(self.lamp("l_lane_j"))
        self.assertTrue(self.lamp("l_lane_e"))
        self.tap("s_flipper_left", 0.1)
        self.tap("s_flipper_left", 0.1)                                      # and round the end
        self.assertEqual("0,0,1", self.player["top_lanes_lit"])
        self.tap("s_lane_left", 0.1)
        self.assertEqual(1, self.player["bonus_x"])
        self.tap("s_lane_middle", 0.1)                                       # all three: bonus x 2, and they go out
        self.assertEqual(2, self.player["bonus_x"])
        self.assertEqual("0,0,0", self.player["top_lanes_lit"])
        self.advance_time_and_run(2)
        for name in ("l_lane_j", "l_lane_e", "l_lane_t"):
            self.assertFalse(self.lamp(name))

    def test_the_bonus_is_counted_out_and_added_before_the_next_ball(self):
        self.begin(0)
        for lane in ("s_lane_left", "s_lane_middle", "s_lane_right"):
            self.tap(lane, 0.1)                                              # all three lanes: bonus x 2
        self.tap("s_ramp", 0.2)
        self.tap("s_pop_left", 0.2)
        self.tap("s_target_g1", 0.2)
        self.assertEqual(2, self.player["bonus_x"])
        score = self.player["score"]
        player = self.player
        empty = [s for s in ("s_trough_1", "s_trough_2", "s_trough_3")
                 if not self.machine.switch_controller.is_active(self.machine.switches[s])]
        self.hit_switch_and_run(empty[0], 1)
        self.assertEqual(1, player["bonus_on"])
        self.assertEqual("SHOTS MADE|1|25000;GEORGE TARGETS|1|10000;POP BUMPERS|1|5000", player["bonus_lines"])
        self.assertEqual(80000, player["bonus_total"])
        self.assertEqual(1, player.ball)                                     # the game waits for the count
        self.advance_time_and_run(8)
        self.assertEqual(0, player["bonus_on"])
        self.assertEqual(score + 80000, player["score"])
        self.assertEqual(2, player.ball)
        self.assertEqual(1, player["bonus_x"])                               # and it starts again for the next ball
        self.assertEqual(0, player["bonus_shots"])

    def test_both_flippers_hurry_the_bonus(self):
        self.begin(0)
        self.tap("s_ramp", 0.2)
        self.hit_switch_and_run("s_flipper_left", 0.1)
        self.hit_switch_and_run("s_flipper_right", 0.1)
        empty = [s for s in ("s_trough_1", "s_trough_2", "s_trough_3")
                 if not self.machine.switch_controller.is_active(self.machine.switches[s])]
        self.hit_switch_and_run(empty[0], 1.5)
        self.assertEqual(0, self.player["bonus_on"])


class TestSkillShots(EpisodeCase):
    skill_shots = True

    def launched(self):
        self.begin(0)
        self.assertEqual(1, self.player["skill_on"])
        return self.player["score"]

    def test_the_up_post_is_up_for_the_skill_shot_and_down_after_it(self):
        post = self.machine.coils["c_up_post"]
        post.enable, post.disable = MagicMock(), MagicMock()
        self.launched()
        post.enable.assert_called_once()
        post.disable.assert_not_called()
        self.advance_time_and_run(6)                    # the skill shot runs out (ten seconds from the launch)
        self.assertEqual(0, self.player["skill_on"])
        post.disable.assert_not_called()                # the ball may still be on its way round
        self.advance_time_and_run(3)
        post.disable.assert_called_once()

    def test_an_orbit_shot_raises_the_post_only_while_a_stage_wants_the_top_fed(self):
        mode = self.launched_and_over()
        post = self.machine.coils["c_up_post"]
        post.enable, post.disable = MagicMock(), MagicMock()
        self.tap("s_orbit_left", 0.3)
        post.enable.assert_not_called()
        self.machine.modes[mode].stage.feed_top = True
        self.tap("s_orbit_right", 0.3)
        post.enable.assert_called_once()
        self.advance_time_and_run(3)
        post.disable.assert_called_once()

    def launched_and_over(self):
        mode = self.begin(0)
        self.advance_time_and_run(15)                   # the skill shot is over and the post is down
        return mode

    def test_the_lit_lane_letter_blinks_until_the_skill_shot_is_over(self):
        self.launched()
        letters = ("l_lane_j", "l_lane_e", "l_lane_t")
        stack = lambda n: [e.key for e in self.machine.lights[letters[n]].stack]
        at = self.player["skill_lane"]
        self.assertIn("pincore_skill", stack(at))
        self.assertNotIn("pincore_skill", stack((at + 1) % 3))
        self.tap("s_flipper_right", 0.1)
        self.assertNotIn("pincore_skill", stack(at))
        self.assertIn("pincore_skill", stack((at + 1) % 3))
        self.advance_time_and_run(11)                                        # the skill shot runs out
        for n in range(3):
            self.assertNotIn("pincore_skill", stack(n))

    def test_the_lit_lane_is_a_skill_shot_and_the_flippers_move_it(self):
        score = self.launched()
        lanes = ("s_lane_left", "s_lane_middle", "s_lane_right")
        at = self.player["skill_lane"]
        self.tap("s_flipper_right", 0.1)
        self.assertEqual((at + 1) % 3, self.player["skill_lane"])
        self.tap(lanes[self.player["skill_lane"]], 0.2)
        self.assertEqual(score + 1000000 + 2500, self.player["score"])
        self.assertEqual(2, self.player["bonus_x"])
        self.assertEqual("SKILL SHOT|1000000", self.player["skill_last"])
        self.assertEqual(0, self.player["skill_on"])

    def test_they_are_not_on_until_the_ball_is_launched(self):
        self.start()
        self.advance_time_and_run(12)                                        # however long the player takes to choose
        self.assertEqual(0, self.player["skill_on"])
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(3)
        self.assertEqual(1, self.player["skill_on"])

    def test_the_wrong_lane_ends_it(self):
        score = self.launched()
        lanes = ("s_lane_left", "s_lane_middle", "s_lane_right")
        self.tap(lanes[(self.player["skill_lane"] + 1) % 3], 0.2)
        self.assertEqual(score + 2500, self.player["score"])
        self.assertEqual(0, self.player["skill_on"])

    def test_the_ramp_first_is_the_super_and_the_captive_ball_the_secret(self):
        score = self.launched()
        self.tap("s_ramp", 0.2)
        self.assertGreaterEqual(self.player["score"] - score, 3000000)
        self.assertEqual("SUPER SKILL SHOT|3000000", self.player["skill_last"])
        self.tap("s_captive_ball", 0.2)                                      # only the first shot counts
        self.assertEqual("SUPER SKILL SHOT|3000000", self.player["skill_last"])

    def test_ten_seconds_and_it_is_gone(self):
        score = self.launched()
        self.advance_time_and_run(11)
        self.assertEqual(0, self.player["skill_on"])
        self.tap("s_captive_ball", 0.2)
        self.assertLess(self.player["score"] - score, 1000000)


class TestCoop(EpisodeCase):

    def start_two(self, coop):
        self.home()
        self.machine.pincore_skill_off = True
        if coop:
            self.hit_switch_and_run("s_flipper_left", 0.1)                   # both flippers held: the game menu
            self.hit_switch_and_run("s_flipper_right", 1.7)
            self.release_switch_and_run("s_flipper_left", 0.1)
            self.release_switch_and_run("s_flipper_right", 0.1)
            self.tap("s_flipper_right", 0.1)                                 # the second kind of game: CO-OP
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(1)
        self.hit_and_release_switch("s_start")                               # a second player
        self.advance_time_and_run(4)
        self.assertEqual(2, self.machine.game.num_players)
        self.player["episode_pick"], self.player["episode_variant"] = 1, 0   # Shopping Spree
        self.machine.modes["base"]._show_pick()
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)

    def test_in_co_op_the_next_player_carries_the_season_on(self):
        self.start_two(coop=True)
        self.assertEqual(1, self.player["coop"])
        self.play_out("shopping")
        self.advance_time_and_run(4)                                         # on to Judy
        running = self.player["episode_title"]
        self.shoot("ramp")
        self.drain()
        self.advance_time_and_run(4)
        self.assertEqual(2, self.player.number)
        self.assertEqual(0, self.player["episode_choosing"])                 # no choosing: the season is under way
        self.assertEqual("won", self.player["shopping_state"])
        self.assertEqual(1, self.player["episodes_won"])
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.assertEqual(running, self.player["episode_title"])              # the same episode, picked up
        self.assertEqual(0, self.player["score"] // 10000000)                # but the score is each player's own

    def test_without_co_op_each_player_has_their_own_season(self):
        self.start_two(coop=False)
        self.assertEqual(0, self.player["coop"])
        self.play_out("shopping")
        self.advance_time_and_run(4)
        self.drain()
        self.advance_time_and_run(4)
        self.assertEqual(2, self.player.number)
        self.assertEqual(1, self.player["episode_choosing"])
        self.assertEqual(0, self.player["episodes_won"])


class TestChallenge(EpisodeCase):

    def open_menu(self):
        self.home()
        self.machine.pincore_skill_off = True
        self.hit_switch_and_run("s_flipper_left", 0.1)
        self.hit_switch_and_run("s_flipper_right", 1.0)
        self.assertEqual("", self.machine.variables.get_machine_var("pincore_challenge"))     # not yet: a second and a half
        self.advance_time_and_run(0.7)
        self.release_switch_and_run("s_flipper_left", 0.1)
        self.release_switch_and_run("s_flipper_right", 0.1)
        return self.machine.variables.get_machine_var("pincore_challenge")

    def modes_list(self):
        """From the game menu to the list of modes: CHALLENGE is the third kind, and start opens it."""
        self.tap("s_flipper_right", 0.1)
        self.tap("s_flipper_right", 0.1)
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(0.5)
        self.assertIsNone(self.machine.game)                                 # no game yet: only the list
        return self.machine.variables.get_machine_var("pincore_challenge")

    def test_both_flippers_held_in_attract_open_the_game_menu(self):
        menu = self.open_menu()
        at, cards = menu.split("|", 1)
        self.assertEqual("0", at)
        self.assertEqual(["NORMAL GAME", "CO-OP", "CHALLENGE"], [c.split("|")[0].split(":")[1] for c in cards.split(";")])
        self.assertTrue(self.machine.variables.get_machine_var("pincore_challenge_title").startswith("Choose a game|"))
        self.hit_and_release_switch("s_start")                               # NORMAL GAME: an ordinary game
        self.advance_time_and_run(2)
        self.assertEqual(3, self.machine.game.balls_per_game)
        self.assertEqual(0, self.player["coop"])
        self.assertEqual(0, self.player["challenge"])
        self.hit_and_release_switch("s_start")                               # and others can join
        self.advance_time_and_run(1)
        self.assertEqual(2, self.machine.game.num_players)

    def test_both_flippers_in_the_list_of_modes_go_back_to_the_game_menu(self):
        self.open_menu()
        self.modes_list()
        self.hit_switch_and_run("s_flipper_left", 0.1)
        self.hit_switch_and_run("s_flipper_right", 0.1)
        self.release_switch_and_run("s_flipper_left", 0.1)
        self.release_switch_and_run("s_flipper_right", 0.1)
        self.assertEqual(3, len(self.machine.variables.get_machine_var("pincore_challenge").split(";")))

    def test_challenge_in_the_game_menu_opens_a_list_of_every_mode(self):
        self.open_menu()
        menu = self.modes_list()
        at, cards = menu.split("|", 1)
        self.assertEqual("0", at)
        cards = cards.split(";")
        self.assertEqual(18, len(cards))                                     # fourteen episodes and four multiballs
        self.assertTrue(cards[0].startswith("GEORGE:THE SPACE CAR|"))
        self.assertTrue(cards[-1].startswith("MULTIBALL:SEASON FINALE|"))
        self.tap("s_flipper_left", 0.1)                                      # round to the last
        self.assertTrue(self.machine.variables.get_machine_var("pincore_challenge").startswith("17|"))
        self.advance_time_and_run(21)                                        # left alone, it goes away
        self.assertEqual("", self.machine.variables.get_machine_var("pincore_challenge"))
        self.assertIsNone(self.machine.game)

    def test_a_challenge_is_one_mode_on_one_ball_with_its_own_board(self):
        self.open_menu()
        self.modes_list()
        for _ in range(3):
            self.tap("s_flipper_right", 0.1)                                 # the fourth: Driving Lesson
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(5)
        self.assertEqual("", self.machine.variables.get_machine_var("pincore_challenge"))
        self.assertEqual(1, self.machine.game.balls_per_game)
        self.assertEqual(1, self.player["challenge"])
        self.assertEqual(0, self.player["episode_choosing"])                 # nothing to choose
        self.assertEqual("DRIVING LESSON", self.player["episode_title"])     # running already
        self.hit_and_release_switch("s_start")                               # nobody else can join
        self.advance_time_and_run(1)
        self.assertEqual(1, self.machine.game.num_players)
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.play_out("driving")
        self.assertEqual("won", self.player["driving_state"])
        self.advance_time_and_run(5)
        self.assertEqual(0, self.player["episode_on"])                       # nothing follows it
        self.assertFalse(self.machine.flippers["f_left"]._enabled)           # and the flippers are dead
        score = self.player["score"]
        self.drain()
        self.advance_time_and_run(4)
        asking = self.machine.variables.get_machine_var("pincore_initials")
        self.assertTrue(asking.endswith("|CHALLENGE: DRIVING LESSON"), asking)
        for _ in range(3):
            self.tap("s_launch", 0.2)
        self.advance_time_and_run(2)
        self.assertIsNone(self.machine.game)                                 # one ball: the game is over
        boards = self.machine.pincore_records.boards
        self.assertEqual([["AAA", score + 0]], [[n, s] for n, s in boards["challenge"]["driving"]["top"]][:1] and
                         [[boards["challenge"]["driving"]["top"][0][0], score]])
        self.assertGreaterEqual(boards["challenge"]["driving"]["top"][0][1], score)
        self.assertEqual([], boards["grand"])                                # a challenge is not on the normal boards
        self.assertEqual({}, boards["modes"])

    def test_a_multiball_can_be_played_as_a_challenge(self):
        self.open_menu()
        self.modes_list()
        for _ in range(2):
            self.tap("s_flipper_left", 0.1)                                  # back two: Jet Screamer Live
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(5)
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(8)
        self.assertEqual("JET SCREAMER LIVE", self.player["episode_title"])
        self.hit_switch_and_run("s_scoop", 10)                               # its one lock
        self.assertEqual(2, self.machine.game.balls_in_play)

    def test_a_normal_start_is_not_a_challenge(self):
        self.start()
        self.assertEqual(0, self.player["challenge"])
        self.assertEqual(3, self.machine.game.balls_per_game)
        self.assertEqual(1, self.player["episode_choosing"])


class TestSavedPlayers(EpisodeCase):

    def both(self):
        """Both flippers together: the left a moment before the right."""
        self.hit_switch_and_run("s_flipper_left", 0.05)
        self.hit_switch_and_run("s_flipper_right", 0.05)
        self.release_switch_and_run("s_flipper_left", 0.05)
        self.release_switch_and_run("s_flipper_right", 0.05)

    def start_as(self, held=True):
        """Start a game, holding the left flipper to be asked who is playing."""
        self.home()
        self.machine.pincore_skill_off = True
        if held:
            self.hit_switch_and_run("s_flipper_left", 0.1)
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(1)
        if held:
            self.release_switch_and_run("s_flipper_left", 0.1)
        self.advance_time_and_run(4)

    def become(self, letter_steps=1):
        """A new player whose initials are all the letter `letter_steps` after A."""
        self.both()                                                          # NEW PLAYER is the only choice yet
        self.assertEqual("A__|0", self.player["profile_entry"])
        for _ in range(letter_steps):
            self.tap("s_flipper_right", 0.05)
        for _ in range(3):
            self.both()
        self.advance_time_and_run(0.5)

    def pick_first_episode(self, who, variant=0):
        self.player["episode_pick"], self.player["episode_variant"] = who, variant
        self.machine.modes["base"]._show_pick()
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        return CHARACTERS[who][0][variant]

    def test_the_left_flipper_at_start_asks_who_is_playing(self):
        self.start_as()
        self.assertEqual(1, self.player["profile_choosing"])
        self.assertEqual(0, self.player["episode_choosing"])                 # that comes after
        self.assertEqual("NEW PLAYER|-1", self.player["profile_menu"])
        self.become(1)
        self.assertEqual("BBB", self.player["profile"])
        self.assertEqual(0, self.player["profile_choosing"])
        self.assertEqual(1, self.player["episode_choosing"])                 # now the episode
        self.assertEqual(["BBB"], [p["name"] for p in self.machine.pincore_players.data["players"]])

    def test_a_plain_start_is_a_guest_who_wins_no_trophies(self):
        self.start_as(held=False)
        self.assertEqual(0, self.player["profile_choosing"])
        self.assertEqual(1, self.player["episode_choosing"])
        self.play_out(self.pick_first_episode(1))
        self.assertEqual(0, self.player["trophy_count"])
        self.assertEqual([], self.machine.pincore_players.data["players"])

    def test_a_saved_player_wins_trophies_and_is_on_the_boards_by_name(self):
        import json
        self.start_as()
        self.become(1)
        self.play_out(self.pick_first_episode(1))                            # Shopping Spree
        saved = self.machine.pincore_players.data["players"][0]
        self.assertEqual(["pilot", "jane"], saved["trophies"])
        self.assertEqual(2, self.player["trophy_count"])
        self.assertEqual("CHARGE IT|Win a Jane episode", self.player["trophy_last"])
        for _ in range(3):
            if self.machine.playfield.balls == 0:
                self.hit_and_release_switch("s_launch")
                self.advance_time_and_run(5)
            self.drain()
            self.advance_time_and_run(4)
        self.advance_time_and_run(3)
        self.assertIsNone(self.machine.game)                                 # no initials asked: the name is known
        boards = self.machine.pincore_records.boards
        self.assertEqual("BBB", boards["grand"][0][0])
        self.assertEqual("BBB", boards["modes"]["shopping"]["top"][0][0])
        kept = json.loads(self.machine.variables.get_machine_var("pincore_players"))["players"][0]
        self.assertEqual(1, kept["games"])
        self.assertGreater(kept["best"], 10000000)
        # the next game: the saved player is there to pick
        self.hit_switch_and_run("s_flipper_left", 0.1)
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(1)
        self.release_switch_and_run("s_flipper_left", 0.1)
        self.advance_time_and_run(4)
        self.assertEqual("BBB|2;NEW PLAYER|-1", self.player["profile_menu"])
        self.both()
        self.assertEqual("BBB", self.player["profile"])
        self.play_out(self.pick_first_episode(1, 1))                         # the other Jane episode
        self.assertEqual(["pilot", "jane"], saved["trophies"])               # each trophy once

    def test_launching_while_asked_plays_as_a_guest(self):
        self.start_as()
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.assertEqual("", self.player["profile"])
        self.assertEqual(0, self.player["profile_choosing"])
        self.assertEqual(1, self.player["episode_on"])                       # and an episode is under way
        self.assertEqual(1, self.machine.playfield.balls)

    def test_the_flippers_step_through_the_attract_screens(self):
        self.home()
        step = lambda: self.machine.variables.get_machine_var("pincore_attract_step")
        before = step()
        self.tap("s_flipper_right", 0.1)
        self.tap("s_flipper_right", 0.1)
        self.assertEqual(before + 2, step())
        self.tap("s_flipper_left", 0.1)
        self.assertEqual(before + 1, step())
        self.hit_switch_and_run("s_flipper_left", 0.1)                       # both together is the challenge menu: no step for the second
        at = step()
        self.hit_switch_and_run("s_flipper_right", 0.1)
        self.assertEqual(at, step())
        self.release_switch_and_run("s_flipper_left", 0.1)
        self.release_switch_and_run("s_flipper_right", 0.1)
        self.start()
        at = step()
        self.tap("s_flipper_right", 0.1)                                     # in a game the flippers are flippers
        self.assertEqual(at, step())
        self.assertEqual(24, len(self.machine.variables.get_machine_var("pincore_trophies").split(";")))


class TestLocksAndExtraBall(EpisodeCase):

    def test_the_scoop_locks_a_ball_any_time_and_the_display_counts_them(self):
        self.begin(1)
        self.assertEqual("LOCK 3 MORE AT THE SCOOP", self.player["locks_note"])
        self.hit_switch_and_run("s_scoop", 6)
        self.assertEqual(1, self.player["locks_made"])
        self.assertEqual("LOCK 2 MORE AT THE SCOOP", self.player["locks_note"])
        self.assertEqual(1, self.machine.game.balls_in_play)             # a virtual lock: the ball came straight back
        self.hit_switch_and_run("s_saucer", 6)                           # not ready yet: the saucer starts nothing
        self.assertNotEqual("SPACELY VS COGSWELL", self.player["episode_title"])

    def test_locks_are_kept_through_a_drain(self):
        self.begin(1)
        self.hit_switch_and_run("s_scoop", 6)
        self.hit_switch_and_run("s_scoop", 6)
        self.drain()
        self.advance_time_and_run(6)
        self.assertEqual(2, self.player.ball)
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.assertEqual(2, self.player["locks_made"])
        self.assertEqual("LOCK 1 MORE AT THE SCOOP", self.player["locks_note"])

    def test_three_locks_then_the_saucer_start_the_multiball_and_the_episode_comes_back_after(self):
        mode = self.begin(1)
        title = self.player["episode_title"]
        for _ in range(3):
            self.hit_switch_and_run("s_scoop", 6)
        self.assertEqual(3, self.player["locks_made"])
        self.assertEqual("SHOOT THE SAUCER: SPACELY VS COGSWELL", self.player["locks_note"])
        self.hit_switch_and_run("s_scoop", 6)                            # a fourth changes nothing
        self.assertEqual(3, self.player["locks_made"])
        self.hit_switch_and_run("s_saucer", 20)                          # the multiball serves its balls from the trough
        self.assertEqual("SPACELY VS COGSWELL", self.player["episode_title"])
        self.assertEqual(3, self.machine.game.balls_in_play)
        self.assertEqual("paused", self.player["%s_state" % mode])       # the episode waits, not lost
        self.advance_time_and_run(20)                                    # past the ball save
        while self.machine.game.balls_in_play > 1:
            self.drain()
        self.assertEqual("won", self.player["rivals_state"])
        self.advance_time_and_run(5)
        self.assertEqual(title, self.player["episode_title"])            # and carries on where it was
        self.assertEqual("running", self.player["%s_state" % mode])
        self.assertEqual(0, self.player["locks_made"])
        self.hit_switch_and_run("s_scoop", 6)                            # played once: no more locks this time round
        self.assertEqual(0, self.player["locks_made"])

    def test_two_episodes_light_the_extra_ball_and_the_target_gives_it(self):
        self.begin(1)
        self.player["episodes_won"] = 1
        self.tap("s_extra_ball", 0.2)
        self.assertEqual(0, self.player.extra_balls)                         # not lit: nothing
        self.play_out("shopping")
        self.assertEqual(1, self.player["extra_lit"])
        self.tap("s_extra_ball", 0.2)
        self.assertEqual(0, self.player["extra_lit"])
        self.assertEqual(1, self.player.extra_balls)
        self.assertEqual(1, self.player["extra_count"])
        self.tap("s_extra_ball", 0.2)                                        # once
        self.assertEqual(1, self.player.extra_balls)
        self.advance_time_and_run(4)
        self.drain()
        self.advance_time_and_run(6)
        self.assertEqual(1, self.player.ball)                                # the same ball again
        self.assertEqual(0, self.player.extra_balls)


class TestRecords(EpisodeCase):

    def end_the_game(self):
        for _ in range(3):
            if self.machine.game.player["episode_choosing"] == 1 or self.machine.playfield.balls == 0:
                self.hit_and_release_switch("s_launch")
                self.advance_time_and_run(5)
            self.drain()
            self.advance_time_and_run(4)

    def test_a_record_asks_for_initials_and_goes_on_both_boards(self):
        import json
        mode = self.begin(1)                                                 # Shopping Spree
        self.play_out(mode)
        records = self.machine.pincore_records
        self.assertEqual({"shopping"}, set(self.player["records_best"]))
        self.end_the_game()
        asking = self.machine.variables.get_machine_var("pincore_initials")
        self.assertTrue(asking.startswith("1|A__|0|GRAND CHAMPION, SHOPPING SPREE"), asking)
        self.assertIsNotNone(self.machine.game)                              # the game waits
        self.tap("s_flipper_right", 0.1)                                     # B
        self.tap("s_launch", 0.1)
        self.tap("s_flipper_left", 0.1)                                      # starts where the last was: B, back to A
        self.tap("s_launch", 0.1)
        self.assertEqual("1|BAA|2|GRAND CHAMPION, SHOPPING SPREE", self.machine.variables.get_machine_var("pincore_initials"))
        self.tap("s_launch", 2)
        self.assertEqual("", self.machine.variables.get_machine_var("pincore_initials"))
        self.assertIsNone(self.machine.game)
        boards = json.loads(self.machine.variables.get_machine_var("pincore_records"))
        self.assertEqual("BAA", boards["grand"][0][0])
        self.assertEqual("SHOPPING SPREE", boards["modes"]["shopping"]["title"])
        self.assertEqual("BAA", boards["modes"]["shopping"]["top"][0][0])
        self.assertGreaterEqual(boards["modes"]["shopping"]["top"][0][1], 10000000)
        self.assertFalse(records.makes("shopping", 0))
        self.assertTrue(records.makes("grand", 1))                           # the board has room

    def test_start_entering_the_last_initial_does_not_start_a_game(self):
        self.begin(0)
        self.tap("s_ramp", 0.2)
        self.end_the_game()
        self.assertNotEqual("", self.machine.variables.get_machine_var("pincore_initials"))
        for _ in range(2):
            self.tap("s_start", 0.3)
        self.hit_switch_and_run("s_start", 5)                                # held until the game is over
        self.assertEqual("", self.machine.variables.get_machine_var("pincore_initials"))
        self.assertIsNone(self.machine.game)
        self.release_switch_and_run("s_start", 3)
        self.assertIsNone(self.machine.game)                                 # that press only entered the letter
        self.tap("s_start", 1)
        self.assertIsNotNone(self.machine.game)                              # a press after that starts one

    def test_initials_left_alone_are_entered_after_thirty_seconds(self):
        self.begin(0)
        self.tap("s_ramp", 0.2)
        self.end_the_game()
        self.assertNotEqual("", self.machine.variables.get_machine_var("pincore_initials"))
        self.advance_time_and_run(32)
        self.assertIsNone(self.machine.game)
        self.assertEqual("AAA", self.machine.pincore_records.boards["grand"][0][0])


class TestMultiballs(EpisodeCase):
    """The three wizard multiballs and the finale: each is reached by winning the episode before it."""

    EVERY = ("scoop", "captive", "orbit_left", "ramp", "loop", "saucer", "orbit_right")

    def reach(self, won, last):
        """A game where the modes in `won` are won already, and character/variant `last` has just been won too."""
        self.start()
        for mode in won:
            self.player["%s_state" % mode] = "won"
        self.player["episode_pick"], self.player["episode_variant"] = last
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.play_out(CHARACTERS[last[0]][0][last[1]])
        self.advance_time_and_run(10)                 # the pause, then the wizard starts and serves its balls

    def scored(self, shot):
        before = self.player["score"]
        self.shoot(shot)
        return self.player["score"] - before

    def down_to_one(self):
        self.advance_time_and_run(20)                 # past the multiball's ball save
        while self.machine.game.balls_in_play > 1:
            self.drain()

    def test_jet_screamer_is_lit_by_both_multiballs_and_the_scoop_starts_it(self):
        self.begin(1)
        self.player["rivals_state"] = self.player["orbitcity_state"] = "won"     # both multiballs played
        self.advance_time_and_run(1)
        self.assertNotEqual("JET SCREAMER LIVE", self.player["episode_title"])   # lit, not started: an episode is on
        self.assertEqual("SHOOT THE SCOOP: JET SCREAMER LIVE", self.player["locks_note"])
        paused = self.player["episode_title"]
        self.hit_switch_and_run("s_scoop", 20)            # the scoop starts it, and a second ball is served
        self.assertEqual("JET SCREAMER LIVE", self.player["episode_title"])
        self.assertEqual("ON STAGE", self.player["episode_stage_title"])
        self.assertEqual(2, self.machine.game.balls_in_play)
        self.assertEqual(2, self.machine.playfield.balls)
        paid = [self.scored(shot) for shot in self.EVERY]
        self.assertGreaterEqual(min(paid), 2250000)                          # every one a jackpot ...
        self.assertGreater(paid[-1], paid[0])                                # ... each worth more than the last
        self.assertIn("ENCORE", self.player["episode_goal"])
        self.assertGreaterEqual(self.scored("scoop"), 10000000)
        self.advance_time_and_run(8)
        self.assertEqual(3, self.machine.game.balls_in_play)                 # the first encore adds a ball
        self.assertEqual("running", self.player["jetscreamer_state"])
        self.down_to_one()
        self.assertEqual("won", self.player["jetscreamer_state"])
        self.advance_time_and_run(4)
        self.assertEqual(1, self.player["episode_on"])                       # back to the episode it interrupted, one ball
        self.assertEqual(paused, self.player["episode_title"])

    def test_spacely_vs_cogswell_pays_more_for_each_change_of_side(self):
        self.begin(1)
        for _ in range(3):                                                   # three locks at the scoop ...
            self.hit_switch_and_run("s_scoop", 6)
        self.hit_switch_and_run("s_saucer", 20)                              # ... and the saucer starts it
        self.assertEqual("SPACELY VS COGSWELL", self.player["episode_title"])
        self.assertEqual(3, self.machine.game.balls_in_play)
        self.assertEqual(3, self.machine.playfield.balls)
        self.assertGreaterEqual(self.scored("orbit_left"), 2000000)          # Spacely's side
        self.assertLess(self.scored("orbit_left"), 100000)                   # the same boss twice: nothing, run over
        self.assertGreaterEqual(self.scored("orbit_right"), 2000000)         # now Cogswell's is lit
        self.assertGreaterEqual(self.scored("orbit_left"), 4000000)
        self.assertGreaterEqual(self.scored("orbit_right"), 6000000)
        self.assertIn("RAMP", self.player["episode_goal"])
        self.assertGreaterEqual(self.scored("ramp"), 15000000)               # the merger: the whole run
        self.down_to_one()
        self.assertEqual("won", self.player["rivals_state"])

    def test_orbit_city_starts_with_three_balls_when_the_seventh_character_is_lit(self):
        self.reach(("space_car", "shopping", "concert", "science", "walkies", "cleaning", "rivals"), (6, 0))
        self.advance_time_and_run(12)                     # the multiball serves its balls from the trough, one after another
        self.assertEqual("ORBIT CITY MULTIBALL", self.player["episode_title"])
        self.assertEqual("THE CITY TOUR", self.player["episode_stage_title"])    # nothing to lock first
        self.assertEqual(3, self.machine.playfield.balls)
        self.assertEqual(3, self.machine.game.balls_in_play)
        self.assertEqual("scoop", self.player["episode_lit"])
        self.assertGreaterEqual(self.scored("scoop"), 12000000)              # a jackpot for each of three balls
        self.assertEqual("captive", self.player["episode_lit"])              # and the tour moves on
        self.advance_time_and_run(20)                                        # past the ball save
        self.drain()
        self.drain()                                                         # one ball left: it is over ...
        self.assertEqual("won", self.player["orbitcity_state"])
        self.advance_time_and_run(5)
        self.assertNotEqual("JET SCREAMER LIVE", self.player["episode_title"])   # ... and Jet Screamer is lit, waiting for the scoop
        self.assertEqual("SHOOT THE SCOOP: JET SCREAMER LIVE", self.player["locks_note"])

    def test_the_finale_follows_the_last_episode_of_all(self):
        every = [mode for modes, _ in CHARACTERS for mode in modes if mode != "hideseek"]
        self.reach(every + ["jetscreamer", "rivals", "orbitcity"], (6, 1))
        self.advance_time_and_run(12)                     # the multiball serves its balls from the trough, one after another
        self.assertEqual("SEASON FINALE", self.player["episode_title"])
        self.assertEqual("CAST CALL", self.player["episode_stage_title"])    # nothing to lock first
        self.assertEqual(3, self.machine.game.balls_in_play)
        for shot in self.EVERY:
            self.assertGreaterEqual(self.scored(shot), 10000000)
        self.assertEqual("THE BIG NUMBER", self.player["episode_stage_title"])
        self.assertGreaterEqual(self.scored("ramp"), 9000000)
        self.advance_time_and_run(26)
        self.assertEqual("CURTAIN CALL", self.player["episode_stage_title"])
        self.assertGreaterEqual(self.scored("captive"), 100000000)
        self.assertEqual("won", self.player["finale_state"])
        self.advance_time_and_run(5)                                         # everything can be won again
        self.assertEqual(1, self.player["episode_on"])
        self.assertEqual("", self.player["finale_state"])

    def test_with_every_character_lit_the_other_episodes_come_round(self):
        firsts = [modes[0] for modes, _ in CHARACTERS]
        self.reach([m for m in firsts if m != "space_car"] + ["jetscreamer", "rivals", "orbitcity"], (0, 0))
        self.assertEqual(1, self.player["episode_on"])
        self.assertIn(self.player["episode_title"], [titles[1] for _, titles in CHARACTERS])

class TestEveryEpisode(EpisodeCase):
    """One test per episode and middle stage, each on its own fresh machine (made below)."""

    def wins(self, who, variant, turn):
        title = CHARACTERS[who][1][variant]
        mode = self.begin(who, variant, turn)
        self.assertEqual(title, self.player["episode_title"])
        score = self.player["score"]
        self.play_out(mode)
        self.assertEqual("won", self.player["%s_state" % mode])
        self.assertEqual(1, self.player["episodes_won"])
        paid = self.player["score"] - score
        self.assertGreaterEqual(paid, 10000000)
        self.assertLess(paid, 40000000 + 15000000)        # the award is capped; shots on the way score a little too
        self.assertEqual(self.machine.modes[mode].color, self.player["episodes_done"])


def _add(who, variant, mode):
    for turn in (0, 1):
        setattr(TestEveryEpisode, "test_%s_can_be_won_with_middle_stage_%d" % (mode, turn + 1),
                lambda self, turn=turn: self.wins(who, variant, turn))


for _who, (_modes, _titles) in enumerate(CHARACTERS):
    for _variant, _mode in enumerate(_modes):
        _add(_who, _variant, _mode)


class TestLighting(EpisodeCase):
    """Lit shots flash in the episode's colour, and the general lighting is on."""

    def lamp(self, name):
        return tuple(self.machine.lights[name].get_color())[:3]

    def test_general_lighting_is_on_and_takes_the_episodes_tint(self):
        self.assertEqual((255, 233, 196), self.lamp("l_gi_left"))            # before any game
        self.begin(0)
        tinted = self.lamp("l_gi_left")
        self.assertNotEqual((255, 233, 196), tinted)
        self.assertEqual(tinted, self.lamp("l_gi_right"))

    def test_a_lit_shot_flashes_in_the_episodes_colour(self):
        mode = self.machine.modes[self.begin(0)]
        shot = mode._lit[0]
        light = mode.shots[shot]["light"]
        full = tuple(int(mode.color[n:n + 2], 16) for n in (0, 2, 4))
        seen = set()
        for _ in range(12):
            self.advance_time_and_run(0.11)
            seen.add(self.lamp(light))
        self.assertIn(full, seen)                       # bright in its colour ...
        self.assertEqual(2, len(seen))                  # ... and low in between
        self.assertNotIn((255, 255, 255), seen)

    def test_with_a_bigger_shot_lit_only_that_one_flashes(self):
        mode = self.machine.modes[self.begin(0)]
        first, second = list(mode.shots)[:2]
        mode.light((first, second), hot=(second,))
        steady, flashing = set(), set()
        for _ in range(12):
            self.advance_time_and_run(0.11)
            steady.add(self.lamp(mode.shots[first]["light"]))
            flashing.add(self.lamp(mode.shots[second]["light"]))
        self.assertEqual(1, len(steady))
        self.assertEqual(2, len(flashing))


class TestSpinnerSound(EpisodeCase):
    """Each turn of a spinner plays the next step up; a rest starts the climb again."""

    def test_a_rip_climbs_and_a_rest_starts_it_again(self):
        self.begin(0)
        played = []
        for n in range(1, 13):
            self.machine.events.add_handler("play_spin_%d" % n, lambda n=n, **kwargs: played.append(n))
        for _ in range(14):
            self.hit_and_release_switch("s_spinner_left")
            self.advance_time_and_run(0.05)
        self.assertEqual(list(range(1, 13)) + [12, 12], played)          # up the twelve, then it stays on top
        self.advance_time_and_run(1.5)
        self.hit_and_release_switch("s_spinner_right")
        self.advance_time_and_run(0.05)
        self.assertEqual(1, played[-1])

    def test_both_spinners_at_once_add_a_second_voice_and_a_flourish(self):
        self.begin(0)
        heard = []
        for name in ["stack_1"] + ["duo_%d" % n for n in range(1, 13)]:
            self.machine.events.add_handler("play_" + name, lambda name=name, **kwargs: heard.append(name))
        for _ in range(4):                               # one spinner alone: nothing extra
            self.hit_and_release_switch("s_spinner_left")
            self.advance_time_and_run(0.05)
        self.assertEqual([], heard)
        for _ in range(3):                               # the other joins
            self.hit_and_release_switch("s_spinner_right")
            self.advance_time_and_run(0.05)
            self.hit_and_release_switch("s_spinner_left")
            self.advance_time_and_run(0.05)
        self.assertEqual(1, heard.count("stack_1"))      # the flourish once ...
        self.assertEqual(["duo_%d" % n for n in range(5, 11)], [name for name in heard if name != "stack_1"])    # ... and the second voice on every turn
        self.advance_time_and_run(0.6)                   # the right one has stopped
        del heard[:]
        self.hit_and_release_switch("s_spinner_left")
        self.advance_time_and_run(0.05)
        self.assertEqual([], heard)


class TestSupers(EpisodeCase):
    """Enough spinner turns, pop bumper hits or targets and each is worth ten times as much for a while."""

    def supers(self):
        return {f[0]: tuple(int(v) for v in f[2:5]) for f in (e.split("|") for e in self.player["supers"].split(";"))}

    def test_enough_pops_start_super_pops_and_each_then_pays_ten_times(self):
        self.begin(0)
        self.assertEqual((0, 30, 0), self.supers()["SUPER POPS"])
        for _ in range(29):
            self.tap("s_pop_left", 0.02)
        self.assertEqual((29, 30, 0), self.supers()["SUPER POPS"])
        before = self.player["score"]
        self.tap("s_pop_right", 0.02)                              # the thirtieth starts it, at its plain score
        self.assertEqual(1000, self.player["score"] - before)
        made, need, left = self.supers()["SUPER POPS"]
        self.assertEqual((0, 45), (made, need))                    # the next one takes half as many again
        self.assertGreater(left, 27)
        self.assertEqual("SUPER POPS|10X FOR 30 SECONDS", self.player["super_last"])
        before = self.player["score"]
        self.tap("s_pop_lower", 0.02)
        self.assertEqual(10000, self.player["score"] - before)
        self.assertEqual(0, self.supers()["SUPER POPS"][0])        # hits do not count toward the next while it runs
        before = self.player["score"]
        self.tap("s_spinner_left", 0.02)                           # the others are not super
        self.assertEqual(500, self.player["score"] - before)

    def test_a_super_ends_when_its_clock_runs_out(self):
        self.begin(0)
        for _ in range(40):
            self.tap("s_spinner_left", 0.02)
        self.assertGreater(self.supers()["SUPER SPINNERS"][2], 0)
        self.advance_time_and_run(31)
        self.assertEqual(0, self.supers()["SUPER SPINNERS"][2])
        before = self.player["score"]
        self.tap("s_spinner_left", 0.02)
        self.assertEqual(500, self.player["score"] - before)
        self.assertEqual(1, self.supers()["SUPER SPINNERS"][0])

    def test_pop_bumper_sounds_climb(self):
        self.begin(0)
        played = []
        for n in range(1, 11):
            self.machine.events.add_handler("play_pop_%d" % n, lambda n=n, **kwargs: played.append(n))
        for _ in range(4):
            self.tap("s_pop_left", 0.1)
        self.advance_time_and_run(1.2)
        self.tap("s_pop_right", 0.1)
        self.assertEqual([1, 2, 3, 4, 1], played)


class TestCombos(EpisodeCase):
    """One flowing shot straight after another pays more, and enough of them start Super Combos."""

    combos = True
    GOLD = (255, 228, 92)

    def lamp(self, name):
        return tuple(self.machine.lights[name].get_color())[:3]

    def scored(self, switch, wait=0.3):
        before = self.player["score"]
        self.tap(switch, wait)
        return self.player["score"] - before

    def test_each_shot_of_a_run_pays_one_more_time_over(self):
        self.begin(0)                                   # The Space Car: the ramp and the loop are not lit, so they pay plain
        self.assertEqual(7500, self.scored("s_ramp"))
        self.assertEqual((1, 2), (self.player["combo"], self.player["combo_x"]))
        self.assertEqual(10000, self.scored("s_elroy_loop"))                  # 5,000 twice
        self.assertEqual("2 WAY COMBO|2|5000", self.player["combo_last"])
        self.assertEqual(22500, self.scored("s_ramp"))                        # 7,500 three times
        self.assertEqual(20000, self.scored("s_elroy_loop"))
        self.assertEqual(37500, self.scored("s_ramp"))
        self.assertEqual(25000, self.scored("s_elroy_loop"))                  # five times is the most
        self.assertEqual((6, 5, 5), (self.player["combo"], self.player["combo_x"], self.player["combo_count"]))

    def test_the_run_ends_when_its_clock_runs_out(self):
        self.begin(0)
        self.tap("s_ramp", 0.3)
        self.advance_time_and_run(5.5)
        self.assertEqual((0, 0), (self.player["combo"], self.player["combo_x"]))
        self.assertEqual(5000, self.scored("s_elroy_loop"))

    def test_the_arrows_flash_while_a_combo_is_waiting(self):
        self.begin(0)
        self.tap("s_ramp", 0.3)
        seen = set()
        for _ in range(8):
            self.advance_time_and_run(0.05)
            seen.add(self.lamp("l_elroy_arrow"))
        self.assertEqual({self.GOLD, (0, 0, 0)}, seen)
        self.advance_time_and_run(6)
        seen = set()
        for _ in range(8):
            self.advance_time_and_run(0.05)
            seen.add(self.lamp("l_elroy_arrow"))
        self.assertEqual({(0, 0, 0)}, seen)

    def test_a_ball_leaving_the_orbit_by_the_other_end_is_not_a_combo(self):
        self.begin(0)
        self.tap("s_orbit_left", 1)
        self.tap("s_orbit_right", 0.3)                  # the same ball, on its way out
        self.assertEqual(1, self.player["combo"])
        self.tap("s_ramp", 0.3)
        self.assertEqual(2, self.player["combo"])

    def test_the_clock_waits_for_the_pop_bumpers(self):
        self.begin(0)
        self.tap("s_elroy_loop", 0.3)                   # the loop feeds the top lanes and the pop bumpers
        for _ in range(6):
            self.tap("s_pop_left", 1.5)
        self.assertEqual(1, self.player["combo_held"])
        self.assertEqual(15000, self.scored("s_ramp"))

    def test_eight_combos_start_super_combos(self):
        self.begin(0)
        for n in range(9):
            self.tap("s_ramp" if n % 2 == 0 else "s_elroy_loop", 0.3)
        self.assertEqual("SUPER COMBOS|10X FOR 30 SECONDS", self.player["super_last"])
        self.assertTrue(self.machine.modes["base"].supers.running("combos"))
        self.assertEqual(10, self.player["combo_x"])    # the meter says what the next shot pays now
        self.advance_time_and_run(6)                    # the run is over, but in the super every one pays ten times
        self.assertEqual(0, self.player["combo"])
        self.assertEqual(75000, self.scored("s_ramp"))
        self.assertNotEqual((0, 0, 0), self.lamp("l_orbit_left_arrow"))       # the arrows chase in every colour
        tint = {self.lamp("l_gi_left") for _ in range(10) if not self.advance_time_and_run(0.13)}
        self.assertGreater(len(tint), 3)                # the general lighting pulses
        self.advance_time_and_run(32)
        self.assertFalse(self.machine.modes["base"].supers.running())
        self.assertEqual(1, len({self.lamp("l_gi_left") for _ in range(10) if not self.advance_time_and_run(0.13)}))
        self.advance_time_and_run(6)
        self.assertEqual(7500, self.scored("s_ramp"))

    def test_combos_rest_in_a_multiball_and_the_display_is_told(self):
        self.begin(0)
        self.tap("s_ramp", 0.3)
        self.assertEqual("0", self.player["supers"].split(";")[3].split("|")[7])
        self.machine.game.balls_in_play = 3              # a multiball: the run ends, and the combos line is marked
        self.advance_time_and_run(0.1)
        self.assertEqual(0, self.player["combo"])
        self.assertEqual("1", self.player["supers"].split(";")[3].split("|")[7])
        self.assertEqual(5000, self.scored("s_elroy_loop"))
        self.assertEqual(7500, self.scored("s_ramp"))
        self.assertEqual(0, self.player["combo"])
        self.machine.game.balls_in_play = 1
        self.advance_time_and_run(0.1)
        self.assertEqual("0", self.player["supers"].split(";")[3].split("|")[7])
        self.tap("s_ramp", 0.3)
        self.assertEqual(10000, self.scored("s_elroy_loop"))

    def test_the_award_of_an_episode_won_by_the_shot_is_not_multiplied(self):
        mode = self.machine.modes[self.begin(0)]
        self.tap("s_ramp", 0.3)
        self.tap("s_elroy_loop", 0.3)
        self.machine.events.add_handler("shot_ramp", lambda **kwargs: mode.win(20000000), priority=500)
        paid = self.scored("s_ramp")
        self.assertGreaterEqual(paid, 20000000)
        self.assertLess(paid, 21000000)


class TestTilt(EpisodeCase):
    """A warning makes a sound and drops the lamps for a moment; the third tilts: lamps out until the ball is over."""

    def lamp(self, name):
        return tuple(self.machine.lights[name].get_color())[:3]

    def test_a_warning_buzzes_and_ducks_the_lights_then_they_come_back(self):
        self.begin(0)
        heard = []
        self.machine.events.add_handler("play_warn_1", lambda **kwargs: heard.append("warn"))
        before = self.lamp("l_gi_left")
        self.tap("s_tilt", 0.2)
        self.assertEqual(["warn"], heard)
        self.assertEqual(1, self.player["tilt_warnings"])
        self.assertLess(max(self.lamp("l_gi_left")), 60)             # low ...
        self.advance_time_and_run(2)
        self.assertEqual(before, self.lamp("l_gi_left"))             # ... and back
        self.assertEqual(0, self.player["tilted"])

    def test_the_third_warning_tilts_and_the_lights_stay_out_until_the_next_ball(self):
        self.begin(0)
        heard = []
        self.machine.events.add_handler("play_tilt_1", lambda **kwargs: heard.append("tilt"))
        for _ in range(3):
            self.tap("s_tilt", 1)
        self.assertEqual(["tilt"], heard)
        self.assertEqual(1, self.player["tilted"])
        self.assertTrue(self.machine.game.tilted)
        self.advance_time_and_run(3)
        self.assertEqual((0, 0, 0), self.lamp("l_gi_left"))
        self.drain()
        self.advance_time_and_run(12)
        self.assertEqual(2, self.player.ball)
        self.assertEqual(0, self.player["tilted"])
        self.assertGreater(max(self.lamp("l_gi_left")), 100)


    def test_a_tilt_on_the_last_ball_ends_the_game(self):
        self.begin(0)
        for ball in (2, 3):
            self.drain()
            self.advance_time_and_run(12)
            self.hit_and_release_switch("s_launch")
            self.advance_time_and_run(3)
            self.assertEqual(ball, self.player.ball)
        for _ in range(3):
            self.tap("s_tilt", 1)
        self.assertTrue(self.machine.game.tilted)
        player = self.player
        self.assertEqual(1, player["tilted"])
        self.drain()
        self.advance_time_and_run(2)
        self.assertEqual(0, player["tilted"])        # TILT is off the display: the game's end shows, a record's initials too
        self.advance_time_and_run(40)
        self.assertIsNone(self.machine.game)


class TestDoubleRipAndWaitingClocks(EpisodeCase):

    def test_both_spinners_at_once_pay_three_times_a_turn(self):
        self.begin(0)
        before = self.player["score"]
        self.tap("s_spinner_left", 0.05)
        self.assertEqual(500, self.player["score"] - before)          # one alone: its plain score
        before = self.player["score"]
        self.tap("s_spinner_right", 0.05)
        self.assertEqual(1500, self.player["score"] - before)         # the other joins: three times
        self.assertEqual("DOUBLE RIP  3X", self.player["super_together"])
        self.advance_time_and_run(1)
        self.assertEqual("", self.player["super_together"])
        before = self.player["score"]
        self.tap("s_spinner_left", 0.05)
        self.assertEqual(500, self.player["score"] - before)

    def test_a_double_rip_in_super_spinners_pays_thirty_times(self):
        self.begin(0)
        for _ in range(40):
            self.tap("s_spinner_left", 0.6)                            # slowly, one spinner: never a double rip
        self.assertGreater(int(self.player["supers"].split(";")[0].split("|")[4]), 0)
        self.tap("s_spinner_left", 0.05)
        before = self.player["score"]
        self.tap("s_spinner_right", 0.05)
        self.assertEqual(15000, self.player["score"] - before)

    def left(self, name):
        return {f[0]: int(f[4]) for f in (e.split("|") for e in self.player["supers"].split(";"))}[name]

    def test_clocks_wait_for_the_pop_bumpers(self):
        self.begin(0)
        for _ in range(40):
            self.tap("s_spinner_left", 0.02)
        self.advance_time_and_run(3)
        start = self.left("SUPER SPINNERS")
        for _ in range(8):                                             # four seconds of a ball in the pop bumpers
            self.tap("s_pop_left", 0.5)
        self.assertGreaterEqual(self.left("SUPER SPINNERS"), start - 1)
        self.advance_time_and_run(6)                                   # it is out: the clock runs again
        self.assertLessEqual(self.left("SUPER SPINNERS"), start - 3)

    def test_clocks_wait_for_a_ball_in_the_shooter_lane(self):
        self.begin(0)
        for _ in range(40):
            self.tap("s_spinner_left", 0.02)
        self.advance_time_and_run(3)
        self.drain()
        self.advance_time_and_run(10)                                  # ball 2 is in the shooter lane
        self.assertEqual(2, self.player.ball)
        start = self.left("SUPER SPINNERS")
        self.assertGreater(start, 10)
        self.advance_time_and_run(6)
        self.assertEqual(start, self.left("SUPER SPINNERS"))            # it waits to be launched: the clock waits too
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(8)
        self.assertLess(self.left("SUPER SPINNERS"), start - 3)


class TestLanesMysteryAndVideo(EpisodeCase):
    """J-A-N-E on the bottom lanes lights the mystery at the saucer; one of its awards is the video mode."""

    def only(self, **award):
        """Make the mystery give this award and no other."""
        self.machine.modes["base"].mystery.awards = [dict(award, name=award.get("name", "TEST"), line="")]

    def light(self):
        for lane in ("s_outlane_left", "s_inlane_left", "s_inlane_right"):
            self.tap(lane, 0.1)
        self.tap("s_inlane_left", 0.1)                     # one already lit: nothing new
        self.assertEqual(0, self.player["mystery_lit"])
        self.tap("s_flipper_right", 0.1)                   # the lit ones move right: the dark lane is now the left outlane
        self.assertEqual("0,1,1,1", self.player["lanes_lit"])
        self.tap("s_outlane_left", 0.1)
        self.assertEqual(1, self.player["mystery_lit"])
        self.assertEqual("0,0,0,0", self.player["lanes_lit"])

    def test_the_flippers_move_the_lit_lanes_and_all_four_light_the_mystery(self):
        self.begin(1)
        self.tap("s_inlane_left", 0.1)
        self.assertEqual("0,1,0,0", self.player["lanes_lit"])
        self.tap("s_flipper_left", 0.1)
        self.assertEqual("1,0,0,0", self.player["lanes_lit"])
        self.tap("s_flipper_left", 0.1)                    # and round the end
        self.assertEqual("0,0,0,1", self.player["lanes_lit"])
        self.tap("s_flipper_right", 0.1)
        self.tap("s_flipper_right", 0.1)
        self.assertEqual("0,1,0,0", self.player["lanes_lit"])
        self.light()

    def test_the_saucer_holds_the_ball_while_it_spins_then_gives_the_award(self):
        self.begin(1)
        self.light()
        self.only(kind="points", points=5000000)
        before = self.player["score"]
        self.hit_switch_and_run("s_saucer", 1.5)
        self.assertEqual(0, self.player["mystery_lit"])
        self.assertEqual("TEST|", self.player["mystery_last"])
        self.assertEqual(1, self.machine.ball_devices["bd_saucer"].balls)       # held while the television spins
        self.assertLess(self.player["score"] - before, 5000000)
        self.advance_time_and_run(6)
        self.assertGreaterEqual(self.player["score"] - before, 5000000)
        self.assertEqual(0, self.machine.ball_devices["bd_saucer"].balls)       # and let go
        self.assertEqual(1, self.machine.game.balls_in_play)
        before = self.player["score"]
        self.hit_switch_and_run("s_saucer", 8)                                 # not lit any more: no second award
        self.assertLess(self.player["score"] - before, 1000000)

    def test_double_everything_doubles_a_shot_until_its_clock_runs_out(self):
        self.begin(1)
        self.light()
        self.only(kind="double", seconds=30, times=2)
        self.hit_switch_and_run("s_saucer", 8)
        self.assertEqual(2, self.player["score_x"])
        before = self.player["score"]
        self.tap("s_sling_left", 0.1)
        self.assertEqual(220, self.player["score"] - before)
        self.advance_time_and_run(32)
        self.assertEqual(1, self.player["score_x"])
        before = self.player["score"]
        self.tap("s_sling_left", 0.1)
        self.assertEqual(110, self.player["score"] - before)

    def test_cartoon_physics_swaps_the_effects_for_the_rest_of_the_ball(self):
        self.begin(1)
        self.light()
        self.only(kind="sounds")
        self.hit_switch_and_run("s_saucer", 8)
        heard = []
        for n in (1, 2, 3):
            self.machine.events.add_handler("play_pop_alt_%d" % n, lambda **kwargs: heard.append("alt"))
        self.machine.events.add_handler("play_pop_1", lambda **kwargs: heard.append("plain"))
        self.tap("s_pop_left", 0.1)
        self.assertEqual(["alt"], heard)

    def test_the_video_mode_keeps_the_ball_scores_stars_and_pays_for_getting_through(self):
        self.begin(1)
        self.light()
        self.only(kind="video")
        self.hit_switch_and_run("s_saucer", 6)
        self.assertEqual(1, self.player["video_on"])
        self.assertEqual(1, self.machine.ball_devices["bd_saucer"].balls)       # the ball waits in the saucer
        self.assertIn(self.player["video_game"], ("rush", "shop", "shoot", "run"))
        self.assertEqual(1, self.player["video_lane"])
        self.tap("s_flipper_left", 0.1)
        self.assertEqual(0, self.player["video_lane"])
        self.assertEqual((1, 0), (self.player["video_left"], self.player["video_right"]))
        self.tap("s_flipper_left", 0.1)                                       # no further than the top
        self.assertEqual(0, self.player["video_lane"])
        self.tap("s_flipper_right", 0.1)
        self.tap("s_flipper_right", 0.1)
        self.assertEqual(2, self.player["video_lane"])
        before = self.player["score"]
        self.post_event("video_star")
        self.post_event("video_star")
        self.assertEqual(500000, self.player["score"] - before)
        self.post_event_with_params("video_points", points=400000)
        self.post_event_with_params("video_points", points=999999999)        # the display is believed only so far
        self.assertEqual(500000 + 400000 + 2000000, self.player["score"] - before)
        self.post_event_with_params("video_done", success=1)
        self.advance_time_and_run(6)
        self.assertEqual(0, self.player["video_on"])
        self.assertEqual(5900000, self.player["score"] - before)
        self.assertEqual(0, self.machine.ball_devices["bd_saucer"].balls)
        self.assertEqual(1, self.machine.game.balls_in_play)

    def test_a_video_mode_nobody_finishes_ends_by_itself(self):
        self.begin(1)
        self.light()
        self.only(kind="video")
        self.hit_switch_and_run("s_saucer", 6)
        self.advance_time_and_run(40)
        self.assertEqual(0, self.player["video_on"])
        self.assertEqual(0, self.machine.ball_devices["bd_saucer"].balls)


class TestVideoPlaylist(EpisodeCase):
    def test_every_game_comes_up_before_any_repeats_and_never_twice_running(self):
        self.begin(1)
        mystery = self.machine.modes["base"].mystery
        played = [mystery._video_game()["id"] for _ in range(40)]
        for n in range(0, 40, 4):
            self.assertEqual({"rush", "shop", "shoot", "run"}, set(played[n:n + 4]))
        for one, next_one in zip(played, played[1:]):
            self.assertNotEqual(one, next_one)

    def test_one_tried_from_the_console_is_not_played_again_next(self):
        self.begin(1)
        mystery = self.machine.modes["base"].mystery
        for _ in range(12):
            self.machine._pincore_video_deck = []
            tried = mystery._video_game("shoot")["id"]
            self.assertNotEqual(tried, mystery._video_game()["id"])


class TestMysteryGivesWayToAMultiball(EpisodeCase):
    def test_the_saucer_starts_the_multiball_and_the_mystery_stays_lit(self):
        self.begin(1)
        self.player["locks_made"] = 3
        self.post_event("jane_complete")
        self.advance_time_and_run(1)
        self.assertEqual(1, self.player["mystery_lit"])
        self.post_event("shot_saucer")
        self.advance_time_and_run(4)
        self.assertEqual(1, self.player["mystery_lit"])
        self.assertEqual(0, self.player["mystery_count"])
        self.assertEqual(0, self.player["locks_made"])


class TestDevStart(EpisodeCase):
    """The dev console's Start buttons: any mode with one press, a game and a launched ball included."""

    def setUp(self):
        super().setUp()
        import sys
        sys.path.insert(0, self.machine.machine_path)
        from pincore.devtools import DevStart
        DevStart(self.machine, "dev_start")

    def test_with_nobody_playing_it_starts_a_game_launches_and_starts_the_mode(self):
        self.assertIsNone(self.machine.game)
        self.post_event_with_params("dev_start", mode="rivals")
        self.advance_time_and_run(20)
        self.assertIsNotNone(self.machine.game)
        self.assertEqual("SPACELY VS COGSWELL", self.player["episode_title"])
        self.assertEqual(3, self.machine.game.balls_in_play)

    def test_in_a_game_it_swaps_to_the_mode_and_the_video_mode_starts_too(self):
        self.begin(1)
        self.post_event_with_params("dev_start", mode="concert")
        self.advance_time_and_run(2)
        self.assertEqual("THE BIG CONCERT", self.player["episode_title"])
        for event in ("play_music_video_shoot", "play_video_shoot_move_1", "play_video_shoot_crash_1", "play_video_win_1"):
            self.mock_event(event)
        self.post_event_with_params("dev_start", mode="video:shoot")
        self.advance_time_and_run(1)
        self.assertEqual(1, self.player["video_on"])
        self.assertEqual("TARGET PRACTICE", self.player["video_name"])
        self.tap("s_flipper_left", 0.1)                    # each video mode has its own music and effects
        self.post_event("video_crash")
        self.post_event_with_params("video_done", success=1)   # and one it has none of its own for: the plain one
        self.advance_time_and_run(0.5)
        for event in ("play_music_video_shoot", "play_video_shoot_move_1", "play_video_shoot_crash_1", "play_video_win_1"):
            self.assertEventCalled(event)

    def test_a_mystery_award_can_be_given_by_its_place_in_the_list(self):
        self.begin(1)
        awards = self.machine.modes["base"].mystery.awards
        which = next(n for n, a in enumerate(awards) if a["kind"] == "double")
        self.post_event_with_params("dev_start", mode="mystery:%d" % which)
        self.advance_time_and_run(1)
        self.assertEqual("DOUBLE EVERYTHING", self.player["mystery_last"].split("|")[0])
        self.advance_time_and_run(4)
        self.assertEqual(2, self.player["score_x"])
