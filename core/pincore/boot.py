"""The question asked when the machine is switched on: which game to play.

A machine that can also play the game it shipped with (pincore/stock.py) starts neither game at
first. tools/run.py starts this instead: MPF with config/boot.yaml (tools/stock.py writes it: the
switches on the same board pins, no rules, no modes) so the cabinet's buttons can be read, and the
small display in core/stockview, which is sent the picture drawn here.

    the flippers    choose          Start    plays the one chosen
    left alone      after WAIT_S seconds, the game played last starts

The answer goes in data/boot_game and data/boot_next (stock.choose), MPF closes, and tools/run.py
starts that game. machines/<game>/stock.yaml names the buttons under `choose:`.
"""
import os
from pathlib import Path

from mpf.core.custom_code import CustomCode

from pincore import stock

WAIT_S = 10
NAVY, PANEL, LINE = (10, 20, 56), (18, 36, 92), (41, 64, 135)
CREAM, YELLOW, AQUA, TEAL, DIM = (255, 247, 214), (255, 219, 77), (115, 230, 235), (46, 184, 171), (128, 158, 204)
ROWS = ("THE NEW GAME", "THE ORIGINAL GAME")


class Silence:
    """The display asks for sound as it does of the original game: there is none here."""

    @staticmethod
    def mix(frames):
        import numpy
        return numpy.zeros((frames, 2), numpy.int16)


def draw(size, rows, at, foot, font_file=None):
    """The question as a picture `size` wide and high."""
    from PIL import Image, ImageDraw, ImageFont
    wide, high = size
    image = Image.new("RGB", size, NAVY)
    pen = ImageDraw.Draw(image)

    def font(share):
        points = max(10, int(high * share))
        try:
            return ImageFont.truetype(str(font_file), points)
        except (OSError, TypeError):
            return ImageFont.load_default(points)

    def middle(text, y, share, colour):
        pen.text((wide / 2, y), text, font=font(share), fill=colour, anchor="mm")
    middle("CHOOSE A GAME", high * 0.14, 0.095, YELLOW)
    box_high, gap, top = high * 0.2, high * 0.05, high * 0.27
    for n, label in enumerate(rows):
        y = top + n * (box_high + gap)
        chosen = n == at
        pen.rounded_rectangle((wide * 0.14, y, wide * 0.86, y + box_high), radius=int(box_high * 0.2),
                              fill=TEAL if chosen else PANEL, outline=CREAM if chosen else LINE, width=max(2, int(high * 0.006)))
        middle(label, y + box_high / 2, 0.085, CREAM if chosen else DIM)
    for line, text in enumerate(foot):
        middle(text, high * (0.83 + 0.08 * line), 0.045, AQUA)
    return image


class Boot(CustomCode):
    def on_load(self):
        path = self.machine.machine_path
        self.config = stock.settings(path) or {}
        self.virtual = self.machine.options.get("force_platform") in ("virtual", "smart_virtual")
        self.keys = stock.keys(path)
        self.at = 1 if stock.last(path) == "stock" else 0
        self.left = WAIT_S
        self.done = False
        self.display = None
        self.sound = Silence()
        self.place = stock.picture(self.machine)
        fonts = sorted((Path(path) / "fonts").glob(self.config.get("font", "*.ttf")))
        self.font = fonts[-1] if fonts else None
        self.image = None
        self._draw()
        self.machine.events.add_handler("init_done", self._start)
        self.machine.events.add_handler("shutdown", self._stop)

    # ---- what the display asks for (it is the one the original game uses: stock_host.Display) ----
    def frame(self):
        return self.image

    def _draw(self):
        if self.done:
            foot = ["STARTING %s..." % ROWS[self.at]]
        else:
            foot = ["FLIPPERS CHOOSE  -  START PLAYS", "STARTS BY ITSELF IN %d" % self.left]
        self.image = draw((self.place["w"], self.place["h"]), ROWS, self.at, foot, self.font)

    # ---- starting and stopping ----------------------------------------------------------------
    def _start(self, **kwargs):
        from pincore import stock_host
        buttons = self.config.get("choose", {})
        handle = self.machine.switch_controller.add_switch_handler
        for name in (buttons.get("left"), buttons.get("right")):
            if name:
                handle(name, self._move, state=1)
        if buttons.get("start"):
            handle(buttons["start"], self.pick, state=1)
        loop = self.machine.clock.loop
        self.display = stock_host.Display(self, self.place, lambda message: loop.call_soon_threadsafe(self._heard, message),
                                          int(os.environ.get("PINBALL_STOCK_PORT", stock_host.PORT)))
        self.machine.clock.schedule_interval(self._second, 1)

    def _stop(self, **kwargs):
        if self.display:
            self.display.closed = True
            self.display.server.close()

    # ---- the buttons --------------------------------------------------------------------------
    def _move(self, **kwargs):
        if not self.done:
            self.at = 1 - self.at
            self.left = WAIT_S
            self._draw()

    def _second(self):
        if self.done:
            return
        self.left -= 1
        if self.left <= 0:
            return self.pick()
        self._draw()

    def pick(self, **kwargs):
        """Start the game chosen: tools/run.py does, once this has closed."""
        if self.done:
            return
        self.done = True
        stock.choose(self.machine.machine_path, "stock" if self.at else "")
        self._draw()
        self.machine.delay.add(ms=400, callback=self.machine.stop, name="pincore_boot_leave")

    def _heard(self, message):
        """From the display: a key on a desk PC, or its window closed."""
        what = message[0]
        if what == "key" and self.virtual and message[1] in self.keys:
            name = self.keys[message[1]][0]
            if name in self.machine.switches:
                self.machine.switch_controller.process_switch(name, 1 if message[2] else 0, logical=True)
        elif what == "gone" and self.virtual and not self.done:
            self.machine.stop("the display was closed")
