"""The shaker motor rumbles on a new stage and on a win, and the operator can turn it off."""
from unittest.mock import MagicMock

from test_space_car import SpaceCarCase


class TestShaker(SpaceCarCase):

    def watch(self):
        coil = self.machine.shakers["shaker"]           # on its own board: told how long, and to stop
        coil.enable, coil.disable = MagicMock(), MagicMock()
        coil.pulse, coil.stop = coil.enable, coil.disable
        return coil

    def test_a_new_stage_shakes_briefly_then_stops(self):
        self.start()
        coil = self.watch()
        self.hit_and_release_switch("s_launch")             # the chosen episode starts: stage 1
        self.advance_time_and_run(5)
        self.assertEqual(1, coil.enable.call_count)
        self.assertEqual(1, coil.disable.call_count)        # and it did not stay on

    def test_a_shake_event_runs_it_for_the_seconds_given(self):
        self.episode()
        self.advance_time_and_run(2)
        coil = self.watch()
        self.post_event_with_params("shake", seconds=2)
        self.advance_time_and_run(1)
        self.assertEqual((1, 0), (coil.enable.call_count, coil.disable.call_count))
        coil.pulse.assert_called_with(2.0)                  # for the seconds asked, at its own power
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