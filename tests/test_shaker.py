"""The shaker motor rumbles on a new stage and on a win, and the operator can turn it off."""
from unittest.mock import MagicMock

from test_space_car import SpaceCarCase


class TestShaker(SpaceCarCase):

    def watch(self):
        coil = self.machine.coils["c_shaker"]
        coil.enable, coil.disable = MagicMock(), MagicMock()
        return coil

    def test_a_new_stage_shakes_briefly_then_stops(self):
        self.ball_in_play()
        coil = self.watch()
        for target in ("s_target_g1", "s_target_e1", "s_target_o", "s_target_r", "s_target_g2", "s_target_e2"):
            self.tap(target, 0.2)
        self.scoop()                                        # the episode starts: stage 1, and time passes
        self.assertEqual(2, coil.enable.call_count)         # once for spelling GEORGE, once for the stage
        self.assertEqual(2, coil.disable.call_count)        # and it did not stay on

    def test_a_shake_event_runs_it_for_the_seconds_given(self):
        self.episode()
        self.advance_time_and_run(2)
        coil = self.watch()
        self.post_event_with_params("shake", seconds=2)
        self.advance_time_and_run(1)
        self.assertEqual((1, 0), (coil.enable.call_count, coil.disable.call_count))
        self.advance_time_and_run(1.5)
        self.assertEqual(1, coil.disable.call_count)

    def test_the_operator_setting_turns_it_off(self):
        self.ball_in_play()
        coil = self.watch()
        self.machine.settings.set_setting_value("shaker", 0)
        from pincore.shaker import shake        # the game's own copy: importable once the machine is up
        shake(self.machine, 1)
        self.advance_time_and_run(2)
        self.assertEqual(0, coil.enable.call_count)