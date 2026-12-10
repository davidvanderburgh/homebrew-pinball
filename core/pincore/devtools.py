"""Hooks for the dev console, loaded only while it runs.

machines/<game>/config/playfield_view.yaml lists DevCoils under custom_code, and that config is given to MPF
only by tools/dev.py. A machine's own config never loads this, so nothing outside the console can fire a coil.

    dev_coil_pulse  coil=<name>     pulse that coil once, as a click on its square in the console asks
    dev_start       mode=<name>     start that episode or multiball now, `video` for the video mode, or
                                    `mystery:<n>` for the mystery's nth award. With no game on, a game is
                                    started and its ball launched first.
"""
from mpf.core.custom_code import CustomCode


class DevCoils(CustomCode):

    def on_load(self):
        self.machine.events.add_handler("dev_coil_pulse", self._pulse)

    def _pulse(self, coil="", **kwargs):
        if coil in self.machine.coils:
            self.machine.coils[coil].pulse()


class DevStart(CustomCode):
    """Start any mode from the dev console, for trying it out."""

    def on_load(self):
        self.machine.events.add_handler("dev_start", self._start)

    def _press(self, tag):
        """Press and let go of the first switch with this tag, as a finger would."""
        for switch in self.machine.switches.items_tagged(tag):
            self.machine.switch_controller.process_switch_obj(switch, 1, True)
            self.machine.delay.add(ms=150, callback=lambda: self.machine.switch_controller.process_switch_obj(switch, 0, True))
            return True
        return False

    def _start(self, mode="", **kwargs):
        if self.machine.game is None:                       # nobody is playing: start a game, launch the ball, then go
            self._press("start")
            self.machine.delay.add(ms=4500, callback=self._launch, mode=mode)
        elif self.machine.game.balls_in_play == 0:
            self._launch(mode)
        else:
            self._go(mode)

    def _launch(self, mode):
        launch = next((s for s in self.machine.switches.values() if "launch" in s.name), None)
        if launch:
            self.machine.switch_controller.process_switch_obj(launch, 1, True)
            self.machine.delay.add(ms=150, callback=lambda: self.machine.switch_controller.process_switch_obj(launch, 0, True))
        self.machine.delay.add(ms=4000, callback=self._go, mode=mode)

    def _go(self, mode):
        base = self.machine.modes["base"] if "base" in self.machine.modes else None
        if not base or not base.active or not self.machine.game:
            return
        if mode.startswith("mystery:"):                     # one of the mystery's awards, by its place in the list
            if hasattr(base, "mystery"):
                base.mystery.give(int(mode.split(":")[1]))
        elif mode == "video" or mode.startswith("video:"):   # a video mode: any, or the one named
            if hasattr(base, "mystery") and base.player["video_on"] != 1:
                base.mystery._video_start(mode.split(":")[1] if ":" in mode else None)
        elif mode in self.machine.modes and base._running() != mode:
            base.player["%s_state" % mode] = ""             # as if it had never been played
            base._interrupt({"mode": mode})
