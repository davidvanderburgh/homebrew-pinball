"""The Jetsons machine boots on virtual hardware and plays a whole game."""
import sys
from pathlib import Path

from mpf.tests.MpfMachineTestCase import MpfMachineTestCase

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from assemble import assemble  # noqa: E402


TROUGH = ("s_trough_1", "s_trough_2", "s_trough_3")


class JetsonsCase(MpfMachineTestCase):

    @staticmethod
    def _load_mc_players(cls):
        """MPF's own test base loads the old Kivy display's players here; we have none."""

    def get_machine_path(self):
        return str(assemble("jetsons", ROOT / "build" / "test-jetsons"))

    def home(self):
        """Every ball in the trough."""
        for switch in TROUGH:
            self.hit_switch_and_run(switch, 1)
        self.advance_time_and_run(3)

    def drain(self):
        """The ball in play rolls into the trough's empty place."""
        empty = [s for s in TROUGH
                 if not self.machine.switch_controller.is_active(self.machine.switches[s])]
        self.hit_switch_and_run(empty[0], 1)
        self.advance_time_and_run(8)

    def start(self):
        """A game started. The choice of episode starts on a random one: the tests put it on the first."""
        self.home()
        self.machine.pincore_skill_off = not getattr(self, "skill_shots", False)     # most tests want plain first shots
        self.machine.pincore_combos_off = not getattr(self, "combos", False)         # and shots that never chain
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(5)
        player = self.machine.game.player
        player["episode_pick"], player["episode_variant"] = 0, 0
        self.machine.modes["base"]._show_pick()


class TestBoot(JetsonsCase):

    def test_attract_runs_and_the_balls_are_home(self):
        self.home()
        self.assertModeRunning("attract")
        self.assertEqual(3, self.machine.ball_controller.num_balls_known)
        self.assertEqual(3, self.machine.ball_devices["bd_trough"].balls)

    def test_start_serves_a_ball_to_the_shooter_lane(self):
        self.start()
        self.assertModeRunning("game")
        self.assertEqual(1, self.machine.game.player.ball)
        self.assertEqual(1, self.machine.ball_devices["bd_shooter_lane"].balls)
        self.assertEqual(2, self.machine.ball_devices["bd_trough"].balls)

    def test_launch_button_puts_the_ball_in_play(self):
        self.start()
        self.assertEqual(0, self.machine.playfield.balls)
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.assertEqual(0, self.machine.ball_devices["bd_shooter_lane"].balls)
        self.assertEqual(1, self.machine.playfield.balls)

    def test_three_drains_end_the_game(self):
        self.start()
        for ball in (1, 2, 3):
            self.assertEqual(ball, self.machine.game.player.ball)
            self.hit_and_release_switch("s_launch")
            self.advance_time_and_run(5)
            self.assertEqual(1, self.machine.playfield.balls)
            self.drain()
        self.assertIsNone(self.machine.game)
        self.assertModeRunning("attract")

    def test_shots_score_while_a_ball_is_in_play(self):
        self.start()
        self.assertModeRunning("base")
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.hit_and_release_switch("s_ramp")
        self.hit_and_release_switch("s_pop_left")
        self.advance_time_and_run(1)
        self.assertEqual(8500, self.machine.game.player.score)
        self.hit_switch_and_run("s_scoop", 5)            # the scoop takes the ball and kicks it out
        self.assertEqual(18500, self.machine.game.player.score)
        self.assertEqual(0, self.machine.ball_devices["bd_scoop"].balls)
        self.assertEqual(1, self.machine.playfield.balls)

    def test_flippers_work_only_in_a_game(self):
        self.home()
        self.assertFalse(self.machine.flippers["f_left"]._enabled)
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(5)
        self.assertTrue(self.machine.flippers["f_left"]._enabled)
        self.assertTrue(self.machine.flippers["f_right"]._enabled)
