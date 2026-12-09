"""The Space Car episode, and through it the staged-mode base, on virtual hardware."""
from test_jetsons_boot import JetsonsCase

GEORGE = ("s_target_g1", "s_target_e1", "s_target_o", "s_target_r", "s_target_g2", "s_target_e2")
COPS, JAM = 0, 1


class SpaceCarCase(JetsonsCase):

    def ball_in_play(self):
        self.start()
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)

    def scoop(self):
        self.hit_switch_and_run("s_scoop", 5)       # the ball lands; the game kicks it out

    def tap(self, switch, wait=1):
        self.hit_and_release_switch(switch)
        self.advance_time_and_run(wait)

    def episode(self, turn=None):
        """A ball in play and the episode started; `turn` fixes stage 2's draw."""
        self.ball_in_play()
        for target in GEORGE:
            self.tap(target, 0.2)
        self.scoop()
        if turn is not None:
            self.player["space_car_picks"] = [None, turn]

    def drive(self):
        """Stage 1 to its end, by orbits far apart: five of them."""
        while self.player["episode_stage"] == 1:
            self.advance_time_and_run(7)
            self.tap("s_orbit_left", 0.2)

    @property
    def player(self):
        return self.machine.game.player


class TestStarting(SpaceCarCase):

    def test_the_scoop_does_nothing_until_george_is_spelled(self):
        self.ball_in_play()
        self.scoop()
        self.assertModeNotRunning("space_car")
        for target in GEORGE[:5]:
            self.tap(target, 0.2)
        self.assertEqual(0, self.player["episode_ready"])
        self.tap(GEORGE[5], 0.2)
        self.assertEqual(1, self.player["episode_ready"])
        self.scoop()
        self.assertModeRunning("space_car")
        self.assertEqual(0, self.player["episode_ready"])
        self.assertEqual("THE SPACE CAR", self.player["episode_title"])
        self.assertEqual("TEST DRIVE", self.player["episode_stage_title"])
        self.assertEqual("orbit_left,orbit_right", self.player["episode_lit"])


class TestStages(SpaceCarCase):

    def test_slow_orbits_build_speed_one_at_a_time(self):
        self.episode()
        for speed in (1, 2, 3, 4):
            self.tap("s_orbit_left", 10)
            self.assertEqual("SPEED %d00 MPH" % speed, self.player["episode_stat"])
            self.assertEqual(1, self.player["episode_stage"])
        self.assertEqual(80000, self.player["episode_value"])
        self.tap("s_orbit_right", 10)
        self.assertEqual(2, self.player["episode_stage"])

    def test_quick_orbits_count_double(self):
        self.episode()
        self.tap("s_orbit_left", 1)          # 1
        self.tap("s_orbit_right", 1)         # quick: 3
        self.assertEqual("SPEED 300 MPH", self.player["episode_stat"])
        self.assertEqual(60000, self.player["episode_value"])
        self.tap("s_orbit_left", 1)          # quick: 5, the stage ends
        self.assertEqual(2, self.player["episode_stage"])

    def test_cops_wants_four_shots_never_the_same_twice(self):
        self.episode(COPS)
        self.drive()
        self.assertEqual("COPS ON YOUR TAIL", self.player["episode_stage_title"])
        value = self.player["episode_value"]
        self.tap("s_ramp")
        self.assertEqual(value + 30000, self.player["episode_value"])
        self.assertNotIn("ramp", self.player["episode_lit"].split(","))
        self.tap("s_ramp")                   # the same shot: the value is halved
        self.assertEqual((value + 30000) // 2, self.player["episode_value"])
        self.assertEqual(2, self.player["episode_stage"])
        for switch in ("s_elroy_loop", "s_ramp", "s_orbit_left"):
            self.tap(switch)
        self.assertEqual(3, self.player["episode_stage"])
        self.assertEqual("PARK IT", self.player["episode_stage_title"])

    def test_traffic_jam_opens_two_shots_and_ends_on_its_clock(self):
        self.episode(JAM)
        self.drive()
        self.assertEqual("TRAFFIC JAM", self.player["episode_stage_title"])
        self.assertEqual("ramp,loop", self.player["episode_lit"])
        self.assertEqual(20, self.player["episode_time"])
        value = self.player["episode_value"]
        self.tap("s_orbit_left")             # closed: nothing
        self.tap("s_ramp")
        self.assertEqual(value + 45000, self.player["episode_value"])
        self.assertTrue(0 < self.player["episode_time"] < 20)
        self.advance_time_and_run(20)
        self.assertEqual(3, self.player["episode_stage"])
        self.assertEqual(-1, self.player["episode_time"])

    def test_parking_pays_the_value_times_the_speed(self):
        self.episode(JAM)
        self.drive()
        for _ in range(4):
            self.tap("s_ramp")               # four made: the jam ends early
        self.assertEqual("PARK IT", self.player["episode_stage_title"])
        self.assertEqual("scoop", self.player["episode_lit"])
        value, score = self.player["episode_value"], self.player["score"]
        self.assertEqual(100000 + 4 * 45000, value)
        self.scoop()
        self.assertModeNotRunning("space_car")
        self.assertEqual("won", self.player["space_car_state"])
        self.assertEqual(1, self.player["episodes_won"])
        self.assertEqual("ff6b5a", self.player["episodes_done"])     # the episode's dot, for the score bar
        self.assertEqual(score + value * 5 + 10000, self.player["score"])     # 10,000: the scoop itself
        self.assertEqual(0, self.player["episode_on"])
        self.assertEqual("", self.player["episode_lit"])


class TestDrains(SpaceCarCase):

    def test_a_drain_restarts_the_stage_once_then_the_episode_is_lost(self):
        self.episode(COPS)
        self.drive()
        self.tap("s_ramp")
        value = self.player["episode_value"]
        self.drain()
        self.assertEqual(2, self.player.ball)
        self.assertModeRunning("space_car")
        self.assertEqual("COPS ON YOUR TAIL", self.player["episode_stage_title"])
        self.assertEqual(value, self.player["episode_value"])
        self.assertEqual("SPEED 500 MPH", self.player["space_car_memory"] and "SPEED %d00 MPH"
                         % self.player["space_car_memory"]["speed"])
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.drain()
        self.assertEqual(3, self.player.ball)
        self.assertModeNotRunning("space_car")
        self.assertEqual("lost", self.player["space_car_state"])
        self.assertEqual(0, self.player["episode_on"])
