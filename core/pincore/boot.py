"""The question asked when the machine is switched on: which game to play.

A machine that can also play the game it shipped with (pincore/stock.py) starts neither game at
first. tools/run.py starts this instead: MPF with config/boot.yaml (tools/stock.py writes it: the
switches on the same board pins, no rules, no modes) so the cabinet's buttons can be read, and the
small display in core/stockview, which is sent the picture drawn here.

    the flippers    choose          Start    plays the one chosen
    left alone      after WAIT_S seconds, the game played last starts

The answer goes in data/boot_game and data/boot_next (stock.choose), MPF closes, and tools/run.py
starts that game. machines/<game>/stock.yaml names the buttons under `choose:`, and what each game's
tile shows and who it says made it: the new game on the left, the original on the right.
"""
import glob
import io
import os
import random
from pathlib import Path

from mpf.core.custom_code import CustomCode

from pincore import stock

WAIT_S = 10
NAVY, PANEL, LINE = (10, 20, 56), (18, 36, 92), (41, 64, 135)
CREAM, YELLOW, AQUA, TEAL, DIM = (255, 247, 214), (255, 219, 77), (115, 230, 235), (46, 184, 171), (128, 158, 204)
ROWS = ("THE NEW GAME", "THE ORIGINAL GAME")
DOTS = 256                      # a picture no wider than this is a dot display's, one pixel a dot
FULL = (1024, 512)              # the new game's, smooth


class Silence:
    """The display asks for sound as it does of the original game: there is none here."""

    @staticmethod
    def mix(frames):
        import numpy
        return numpy.zeros((frames, 2), numpy.int16)


def layered(folder, names):
    """The new game's picture: the first file fills it, the rest sit in its middle, one over the other."""
    from PIL import Image
    picture = None
    for name in names or ():
        try:
            layer = Image.open(Path(folder) / name).convert("RGBA")
        except OSError:
            continue
        if picture is None:
            wide = min(layer.width, layer.height * 2)
            high = wide // 2
            left, top = (layer.width - wide) // 2, (layer.height - high) // 2
            picture = layer.crop((left, top, left + wide, top + high)).resize(FULL, Image.LANCZOS)
        else:
            layer.thumbnail((int(FULL[0] * 0.8), int(FULL[1] * 0.8)), Image.LANCZOS)
            picture.alpha_composite(layer, ((FULL[0] - layer.width) // 2, (FULL[1] - layer.height) // 2))
    return picture.convert("RGB") if picture else None


def card_file(card, member, keep):
    """A file out of the maker's game file, kept at `keep` on this PC. Its path, or None."""
    keep = Path(keep)
    if keep.is_file():
        return keep
    try:
        import zipfile
        with zipfile.ZipFile(card) as files:
            name = next(n for n in files.namelist() if n.upper().endswith(str(member).upper()))
            keep.parent.mkdir(parents=True, exist_ok=True)
            keep.write_bytes(files.read(name))
        return keep
    except Exception:                                   # noqa: BLE001  not there: go without
        return None


def from_card(card, video, frame, keep):
    """The original game's picture: one frame of a video in its maker's file. It is read out once and
    kept at `keep` on this PC, since the maker's file is not ours to hand out."""
    from PIL import Image
    keep = Path(keep)
    try:
        return Image.open(keep).convert("RGB")
    except OSError:
        pass
    try:
        import zipfile
        from pinheck_emu.av import Vid
        with zipfile.ZipFile(card) as files:
            member = next(n for n in files.namelist() if n.upper().endswith(str(video).upper()))
            keep.parent.mkdir(parents=True, exist_ok=True)
            raw = keep.with_suffix(".vid")
            raw.write_bytes(files.read(member))
        try:
            picture = Vid(raw).rgb(int(frame))              # one pixel a dot: draw() makes them dots
        finally:
            raw.unlink()
        picture.save(keep)
        return picture
    except Exception:                                   # noqa: BLE001  no picture is no reason not to ask
        return None


def dotted(picture, wide, high):
    """A dot display's picture as its dots: round, a whole number of pixels each, on black, in the
    middle of a `wide` by `high` space."""
    from PIL import Image, ImageDraw
    each = max(2, min(wide // picture.width, high // picture.height))
    size = (picture.width * each, picture.height * each)
    big = each * 4                                      # drawn large and shrunk, so the dots are smooth
    one = Image.new("L", (big, big), 0)
    ImageDraw.Draw(one).ellipse((big * 0.08, big * 0.08, big * 0.92, big * 0.92), fill=255)
    one = one.resize((each, each), Image.LANCZOS)
    holes = Image.new("L", size, 0)
    for x in range(0, size[0], each):
        holes.paste(one, (x, 0))
    row = holes.crop((0, 0, size[0], each))
    for y in range(each, size[1], each):
        holes.paste(row, (0, y))
    out = Image.new("RGB", (wide, high), (0, 0, 0))
    out.paste(picture.resize(size, Image.NEAREST), ((wide - size[0]) // 2, (high - size[1]) // 2), holes)
    return out


def draw(size, tiles, at, foot, font_file=None):
    """The question as a picture `size` wide and high. tiles: two of (name, who made it, picture or None),
    the first on the left."""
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

    def middle(text, x, y, share, colour):
        pen.text((x, y), text, font=font(share), fill=colour, anchor="mm")
    middle("CHOOSE A GAME", wide / 2, high * 0.085, 0.085, YELLOW)
    tile_wide, top, edge = wide * 0.41, high * 0.165, int(high * 0.022)
    shot_wide = int(tile_wide - 2 * edge)
    shot_high = shot_wide // 2
    words = high * (0.175 if any(name for name, _, _ in tiles) else 0.11)
    tile_high = shot_high + 2 * edge + words
    top += (high * 0.175 - words) / 2                   # shorter tiles sit in the middle of the same space
    for n, (name, by, picture) in enumerate(tiles):
        chosen = n == at
        x = wide * (0.06 if n == 0 else 0.53)
        pen.rounded_rectangle((x, top, x + tile_wide, top + tile_high), radius=int(high * 0.03),
                              fill=TEAL if chosen else PANEL, outline=CREAM if chosen else LINE,
                              width=max(2, int(high * (0.009 if chosen else 0.004))))
        place = (int(x + edge), int(top + edge))
        if picture is not None:
            if picture.width <= DOTS:
                shot = dotted(picture, shot_wide, shot_high)
            else:
                shot = picture.resize((shot_wide, shot_high), Image.LANCZOS)
            if not chosen:
                shot = Image.blend(shot, Image.new("RGB", shot.size, NAVY), 0.55)
            image.paste(shot, place)
        else:
            pen.rectangle((place[0], place[1], place[0] + shot_wide, place[1] + shot_high), fill=NAVY)
        centre = x + tile_wide / 2
        below = top + edge + shot_high
        if name:
            middle(name, centre, below + high * 0.07, 0.06, CREAM if chosen else DIM)
            middle(by, centre, below + high * 0.135, 0.04, NAVY if chosen else DIM)
        else:                                           # only who made it
            middle(by, centre, below + words / 2 + edge / 2, 0.058, CREAM if chosen else DIM)
    for line, text in enumerate(foot):
        middle(text, wide / 2, high * (0.865 + 0.07 * line), 0.042, AQUA)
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
        said = self.config.get("choose", {})
        new, original = said.get("new") or {}, said.get("original") or {}
        self.tiles = [
            (new.get("name", ""), new.get("by", "") or ROWS[0], layered(path, new.get("pictures"))),
            (original.get("name", ""), original.get("by", "") or ROWS[1],
             from_card(stock.card(path, self.config), original.get("video"), original.get("frame", 0),
                       Path(path) / "data" / "stock" / "tile_dots.png") if original.get("video") else None)]
        self.sounds = said.get("sounds") or {}
        self.image = None
        self.pngs = {}                              # (tile chosen, seconds left, done): the picture as a PNG
        self.png = b""
        for at in (1 - self.at, self.at):           # both tiles drawn before a button is pressed: no wait then
            self.at = at
            self._draw()
        self.machine.events.add_handler("init_done", self._start)
        self.machine.events.add_handler("shutdown", self._stop)

    # ---- what the display asks for (it is the one the original game uses: stock_host.Display) ----
    def frame(self):
        return self.image

    def packed(self):
        return self.png

    def _draw(self):
        if self.done:
            foot = ["STARTING..."]
        else:
            foot = ["FLIPPERS CHOOSE  -  START PLAYS", "STARTS BY ITSELF IN %d" % self.left]
        key = (self.at, self.left, self.done)
        if key not in self.pngs:
            image = draw((self.place["w"], self.place["h"]), self.tiles, self.at, foot, self.font)
            packed = io.BytesIO()
            image.save(packed, "PNG", compress_level=1)
            self.pngs[key] = (image, packed.getvalue())
        self.image, self.png = self.pngs[key]

    def _sound(self, name):
        """One of the files stock.yaml names for this moment, played by the display."""
        spec = self.sounds.get(name)
        if not spec or not self.display:
            return False
        path = self.machine.machine_path
        if str(spec).startswith("card:"):
            member = str(spec)[5:]
            found = card_file(stock.card(path, self.config), member, Path(path) / "data" / "stock" / ("sound_" + Path(member).name.lower()))
        else:
            found = random.choice(sorted(glob.glob(str(Path(path) / spec))) or [None])
        if not found:
            return False
        self.display.play(Path(found).resolve(), stock.level(self.machine))
        return True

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
            self._sound("move")

    def _second(self):
        if self.done:
            return
        self.left -= 1
        if self.left <= 0:
            return self.pick(pressed=False)
        self._draw()

    def pick(self, pressed=True, **kwargs):
        """Start the game chosen: tools/run.py does, once this has closed. Start pressed, it is said
        aloud first; left alone, the game just starts."""
        if self.done:
            return
        self.done = True
        stock.choose(self.machine.machine_path, "stock" if self.at else "")
        self._draw()
        heard = pressed and self._sound("original" if self.at else "new")
        wait = int(float(self.sounds.get("wait", 2.5)) * 1000) if heard else 400
        self.machine.delay.add(ms=wait, callback=self.machine.stop, name="pincore_boot_leave")

    def _heard(self, message):
        """From the display: a key on a desk PC, or its window closed."""
        what = message[0]
        if what == "key" and self.virtual and message[1] in self.keys:
            name = self.keys[message[1]][0]
            if name in self.machine.switches:
                self.machine.switch_controller.process_switch(name, 1 if message[2] else 0, logical=True)
        elif what == "gone" and self.virtual and not self.done:
            self.machine.stop("the display was closed")
