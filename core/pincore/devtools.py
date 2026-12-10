"""Hooks for the dev console, loaded only while it runs.

machines/<game>/config/playfield_view.yaml lists DevCoils under custom_code, and that config is given to MPF
only by tools/dev.py. A machine's own config never loads this, so nothing outside the console can fire a coil.

    dev_coil_pulse  coil=<name>     pulse that coil once, as a click on its square in the console asks
"""
from mpf.core.custom_code import CustomCode


class DevCoils(CustomCode):

    def on_load(self):
        self.machine.events.add_handler("dev_coil_pulse", self._pulse)

    def _pulse(self, coil="", **kwargs):
        if coil in self.machine.coils:
            self.machine.coils[coil].pulse()
