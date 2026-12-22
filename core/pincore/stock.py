"""The machine's original game, run from its maker's own program on this machine's boards.

A game that was converted from another maker's board can still play what it shipped with: the
original game program runs unchanged in an emulator of that board (core/pinheck_emu, Spooky's
pinHeck), and this stands between the two. A switch MPF hears is closed on the emulated board; a coil
or lamp the program drives there is driven here through MPF. So the wiring, the boards and the
keyboard on a desk PC are the same ones the new game uses.

    machines/<game>/stock.yaml     which of our parts stands where on the old board
    media/stock/<card>             the maker's update file (not in this repo)
    <machine>/data/stock/          the update unpacked, and the old board's memory
    <machine>/data/boot_game       'stock' when the original game was the one played last
    <machine>/data/boot_next       'stock', 'new' or 'boot' (the question again): what was asked for just
                                   now (tools/run.py takes it)

Switched on, the machine asks which game to play before it starts either (pincore/boot.py): the
flippers choose, Start plays, and left alone it starts the one played last.

tools/run.py starts MPF with config/stock.yaml (tools/stock.py writes it: the same switches, coils
and lights, and none of the new game's rules) and the small display in core/stockview. The emulator
runs in a process of its own (pincore/stock_host.py), which also sends that display its picture and
sound; this talks to it over a pipe.

Coils. The program switches a pin on and off, and the emulator runs in bursts, so a pin's times are
read in the emulated board's own milliseconds, not ours:

    a coil named under hold     on when its pin rises, off when it falls
    a coil named under pwm,     held at the share of the time its pin is on
    or a shaker (shakers:)
    any other                   pulsed for as long as the pin was on. The first few times that is
                                known only when the pin falls; after that the usual length is
                                fired the moment the pin rises
    one of those left on        held (a post, a diverter) until its pin falls

If the emulator stops, every coil is switched off.
"""
import collections
import configparser
import json
import multiprocessing
import os
import statistics
from pathlib import Path

from mpf.core.custom_code import CustomCode
from mpf.core.rgb_color import RGBColor

LONG_MS = 60                # a pulse coil still on after this is being held
MOST_MS = 200               # the longest single pulse sent
KNOWN = 3                   # pulses seen before a coil's usual length is trusted
PWM_GAP_MS = 40             # a pwm coil with no pulse for this long is off
LEAVE_MS = 3000
WARN_MS = 1000              # of LEAVE_MS, before the display says what holding on will do
TICK = 0.001                # how often the pipe from the emulator is read, in seconds
DESIGN = (1920, 1080)


def boot_file(machine_path):
    return Path(machine_path) / "data" / "boot_game"


def next_file(machine_path):
    return Path(machine_path) / "data" / "boot_next"


def last(machine_path):
    """The game played last: 'stock', or '' for the new one."""
    try:
        return boot_file(machine_path).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def choose(machine_path, game, now=True):
    """Remember `game` ('stock', or '' for the new one) as the one played last. `now`: it is not the
    one running, so whatever started this one (tools/run.py) is asked to start it once this closes."""
    path = boot_file(machine_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(game, encoding="utf-8")
    if now:
        next_file(machine_path).write_text(game or "new", encoding="utf-8")


def settings(machine_path):
    """stock.yaml as a dict, or None for a game with no original to run."""
    path = Path(machine_path) / "stock.yaml"
    if not path.is_file():
        return None
    from ruamel.yaml import YAML
    return YAML(typ="safe").load(path.read_text(encoding="utf-8"))


def card(machine_path, config=None):
    """The maker's update file, or None when it is not on this PC."""
    config = config or settings(machine_path)
    if not config:
        return None
    named = os.environ.get("PINBALL_STOCK_CARD")
    places = [Path(named)] if named else []
    places.append(Path(machine_path).resolve().parent.parent / "media" / "stock" / config["card"])
    places.append(Path(machine_path) / "data" / "stock" / config["card"])
    return next((p for p in places if p.is_file()), None)


def fetch(machine_path, progress=None):
    """Download the maker's update file to where card() looks. (worked, what to tell the operator).

    stock.yaml names the address, the size and the SHA-256 of the one version that has been run here;
    anything else is thrown away. `progress(share done, 0 to 1)` is called as it goes.
    """
    import hashlib
    import urllib.request
    config = settings(machine_path) or {}
    if not config.get("from"):
        return False, "THIS GAME HAS NO PLACE TO DOWNLOAD IT FROM."
    dest = Path(machine_path).resolve().parent.parent / "media" / "stock" / config["card"]
    part = dest.with_name(dest.name + ".part")
    size, digest, done = int(config.get("size") or 0), hashlib.sha256(), 0
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(config["from"], headers={"User-Agent": "pinball-game"})
        with urllib.request.urlopen(request, timeout=30) as response, open(part, "wb") as out:
            while True:
                block = response.read(1 << 20)
                if not block:
                    break
                out.write(block)
                digest.update(block)
                done += len(block)
                if progress and size:
                    progress(min(1.0, done / size))
        if "sha256" in config and digest.hexdigest() != str(config["sha256"]).lower():
            part.unlink()
            return False, "THE FILE THERE IS NOT THE VERSION THIS GAME KNOWS. NOTHING WAS KEPT."
        os.replace(part, dest)
    except (OSError, ValueError) as e:
        try:
            part.unlink()
        except OSError:
            pass
        return False, "THE DOWNLOAD DID NOT FINISH. CHECK THE INTERNET CONNECTION AND TRY AGAIN. (%s)" % type(e).__name__.upper()
    return True, "IT IS ON THIS PC NOW. CHOOSE THE ORIGINAL GAME AGAIN TO START IT."


def places(spec):
    """'c12', '!m3' or a list of them -> [(kind, number, other way round)]."""
    out = []
    for one in spec if isinstance(spec, list) else [spec]:
        one = str(one)
        flip = one.startswith("!")
        one = one.lstrip("!")
        out.append((one[0], int(one[1:]), flip))
    return out


def picture(machine):
    """Where the cabinet's cut-out is on the monitor: display.cfg, or the Screen size setting."""
    fit = machine.variables.get_machine_var("screen_fit")
    try:
        x, y, w, h = (int(v) for v in str(fit).split(","))
    except ValueError:
        cfg = configparser.ConfigParser()
        cfg.read(Path(machine.machine_path) / "display.cfg", encoding="utf-8")
        x = cfg.getint("visible", "x", fallback=0)
        y = cfg.getint("visible", "y", fallback=60)
        w = cfg.getint("visible", "width", fallback=DESIGN[0])
        h = w // 2
    return {"x": x, "y": y, "w": w, "h": h}


def level(machine):
    """The master volume, 0 to 1."""
    value = machine.variables.get_machine_var("master_volume")
    return float(value) if isinstance(value, (int, float)) else 1.0


def keys(machine_path):
    """The desk PC's keys, as the new game's display has them (gmc.cfg): {key: (switch, a ball lands there)}."""
    cfg = configparser.ConfigParser(comment_prefixes=(";",), interpolation=None)
    cfg.read(Path(machine_path) / "gmc.cfg", encoding="utf-8")
    found = {}
    for key, value in (cfg.items("keyboard") if cfg.has_section("keyboard") else ()):
        try:
            what = json.loads(value)
        except ValueError:
            continue
        if what and what[0] == "switch":
            found[key.upper()] = (what[1], len(what) > 2 and what[2] == "active")
    return found


def ask_again(machine_path):
    """Have whatever started this game (tools/run.py) ask which game to play, once this one closes."""
    path = next_file(machine_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("boot", encoding="utf-8")


class ShakerDriver:
    """A shaker on its own board (MPF's `shakers:`), driven as Coil drives a coil's driver."""
    LONGEST_S = 10              # the board wants a length: this, and it is stopped when the pin stops

    def __init__(self, shaker):
        self.shaker = shaker

    def enable(self, pulse_ms=1, hold_power=1.0):
        self.shaker.pulse(self.LONGEST_S, hold_power)

    def pulse(self, pulse_ms=100):
        self.shaker.pulse(pulse_ms / 1000, 1.0)

    def disable(self):
        self.shaker.stop()


class Coil:
    """One coil's pin, followed in the emulated board's milliseconds."""

    def __init__(self, driver, kind):
        self.driver = driver
        self.kind = kind                # 'hold', 'pwm' or 'pulse'
        self.since = None               # when the pin rose
        self.lengths = collections.deque(maxlen=5)
        self.fired = False              # pulsed at the rise, from its usual length
        self.held = False
        self.last_rise = None
        self.power = 0.0

    def usual(self):
        return int(statistics.median(self.lengths)) if len(self.lengths) >= KNOWN else None

    def rise(self, now):
        if self.kind == "hold":
            self._hold()
        elif self.kind == "pwm":
            if self.last_rise is not None and self.lengths and now > self.last_rise:
                power = max(0.05, min(1.0, self.lengths[-1] / (now - self.last_rise)))
                if not self.held or abs(power - self.power) > 0.1:
                    self.power = power
                    self._hold(power)
            self.last_rise = now
        else:
            usual = self.usual()
            self.fired = usual is not None
            if usual:
                self.driver.pulse(pulse_ms=usual)
        self.since = now

    def fall(self, now):
        if self.since is None:
            return
        length = max(1, now - self.since)
        self.since = None
        if self.kind == "pwm":
            self.lengths.append(length)
        elif self.held:
            self.off()
        elif self.kind == "pulse":
            if not self.fired:
                self.driver.pulse(pulse_ms=min(length, MOST_MS))
            if length < LONG_MS:
                self.lengths.append(length)

    def tick(self, now):
        if self.kind == "pwm":
            if self.held and self.last_rise is not None and now - self.last_rise > PWM_GAP_MS:
                self.off()
                self.last_rise = None
        elif self.kind == "pulse" and self.since is not None and not self.held and now - self.since > LONG_MS:
            self._hold()

    def _hold(self, power=1.0):
        self.held = True
        self.driver.enable(pulse_ms=1, hold_power=power)

    def off(self):
        if self.held:
            self.held = False
            self.driver.disable()


class Stock(CustomCode):
    def on_load(self):
        self.host = self.conn = None
        self.dead = False
        self.now = 0                                # the emulated board's clock, in ms
        self.config = settings(self.machine.machine_path) or {}
        self.virtual = self.machine.options.get("force_platform") in ("virtual", "smart_virtual")
        self.coils = {}                             # coil number -> Coil
        self.lamps = {}                             # lamp number -> [light, last level]
        self.strings = {}                           # lighting string number -> [light, last level]
        self.start_lamp = None                      # [light, last level]
        self.rgb = {}                               # cabinet colour light number -> [light, last colour]
        self.sticky = {}                            # coil number -> switches a kick lets go (desk PC only)
        self.owned = set()                          # our switches the emulator's stand-in balls answer for
        self.places = {}                            # (kind, number) on the old board -> one of those switches
        self.stood = {}                             # each of those switches: closed, as the stand-in balls have it
        self.keys = keys(self.machine.machine_path)
        self.machine.events.add_handler("init_done", self._start)
        self.machine.events.add_handler("shutdown", self._stop)

    # ---- starting and stopping ---------------------------------------------------------------
    def _start(self, **kwargs):
        path = card(self.machine.machine_path, self.config)
        if not path:
            self.warning_log("The original game's file (%s) is not on this PC: back to the new game.",
                             self.config.get("card"))
            return self.leave(to_new=True)
        from pinheck_emu.games import PINS
        from pincore import stock_host
        pins = collections.defaultdict(list)
        for name, number in self.config.get("coils", {}).items():
            kind = "hold" if name in self.config.get("hold", ()) else \
                "pwm" if name in self.config.get("pwm", ()) else "pulse"
            self.coils[number] = Coil(self.machine.coils[name], kind)
            port, bit = PINS[number]
            pins[port].append((1 << bit, number))
        for name, number in self.config.get("shakers", {}).items():
            self.coils[number] = Coil(ShakerDriver(self.machine.shakers[name]), "pwm")
            port, bit = PINS[number]
            pins[port].append((1 << bit, number))
        for switch, coil in self.config.get("kicks", {}).items():
            self.sticky.setdefault(self.config["coils"][coil], []).append(switch)
        for name, number in self.config.get("lights", {}).items():
            self.lamps[number] = [self.machine.lights[name], -1.0]
        for name, number in self.config.get("strings", {}).items():
            self.strings[number] = [self.machine.lights[name], -1.0]
        if self.config.get("start_lamp"):
            self.start_lamp = [self.machine.lights[self.config["start_lamp"]], -1.0]
        for name, number in self.config.get("rgb", {}).items():
            self.rgb[number] = [self.machine.lights[name], None]
        for name in self.config.get("lit", ()):     # lights the old board has no say over: on throughout
            self.machine.lights[name].color(RGBColor("white"), key="stock")
        cabinet = sorted({number for spec in self.config.get("switches", {}).values()
                          for kind, number, _ in places(spec) if kind == "c"})
        data = Path(self.machine.machine_path) / "data" / "stock"
        self.conn = self._launch(str(path), str(data), self.virtual, dict(pins), cabinet, picture(self.machine), self._level(),
                                 int(os.environ.get("PINBALL_STOCK_PORT", stock_host.PORT)))
        self.machine.events.add_handler("machine_var_master_volume", self._volume)
        if self.config.get("leave"):
            self.machine.switch_controller.add_switch_handler(self.config["leave"], self.leave, state=1, ms=LEAVE_MS)
            self.machine.switch_controller.add_switch_handler(self.config["leave"], self._warn, state=1, ms=WARN_MS)
            self.machine.switch_controller.add_switch_handler(self.config["leave"], self._calm, state=0)
        buttons = self.config.get("choose", {})
        self.both = [name for name in (buttons.get("left"), buttons.get("right")) if name]
        for name in self.both:                      # both flippers held, with every ball home: the same
            self.machine.switch_controller.add_switch_handler(name, self._both, state=1, ms=LEAVE_MS)
            self.machine.switch_controller.add_switch_handler(name, self._both_warn, state=1, ms=WARN_MS)
            self.machine.switch_controller.add_switch_handler(name, self._calm, state=0)
        self.machine.clock.schedule_interval(self._tick, TICK)

    def _launch(self, *args):
        """Start the emulator's process; the pipe to it."""
        from pincore import stock_host
        spawn = multiprocessing.get_context("spawn")
        ours, theirs = spawn.Pipe()
        self.host = spawn.Process(target=stock_host.host, name="stock-host", daemon=True, args=(theirs,) + args)
        self.host.start()
        theirs.close()
        return ours

    def _ready(self, title, theirs):
        """The emulator is up: tell it every switch as it stands, and every change from now on."""
        theirs = {tuple(one) for one in theirs}
        for name, spec in self.config.get("switches", {}).items():
            switch = self.machine.switches[name]
            where = places(spec)
            if any((kind, number) in theirs for kind, number, _ in where):
                self.owned.add(name)
                for kind, number, _ in where:
                    self.places[(kind, number)] = name
                for state in (1, 0):                # closed or opened by hand (the dev console, a key): see _by_hand
                    self.machine.switch_controller.add_switch_handler_obj(
                        switch, self._by_hand, state=state, callback_kwargs={"name": name, "closed": bool(state)})
                continue
            for kind, number, flip in where:
                key = number if kind == "m" else "c%d" % number
                for state in (1, 0):
                    self.machine.switch_controller.add_switch_handler_obj(
                        switch, self._switch, state=state, callback_kwargs={"key": key, "closed": bool(state) != flip})
                self._switch(key, bool(switch.state) != flip)
        self.info_log("The original game is running (%s).", title)

    def _switch(self, key, closed):
        self._tell(("sw", key, closed))

    def _stand(self):
        """A desk PC: our trough and shooter-lane switches are set as the stand-in balls stand, so
        whatever watches MPF's switches (the dev console's playfield) sees where the balls are."""
        for name, closed in self.stood.items():
            if bool(self.machine.switches[name].state) != closed:
                self.machine.switch_controller.process_switch(name, 1 if closed else 0, logical=True)

    def _by_hand(self, name, closed):
        """One of those switches changed, and not to where the stand-in balls have it: someone set it.
        Closing a trough switch drains the ball in play. Either way the switches go back to the truth."""
        if name not in self.stood or self.stood[name] == closed:
            return
        if closed:
            self._tell(("drain",))
        self.machine.delay.reset(name="pincore_stock_stand", ms=1500, callback=self._stand)

    def _tell(self, message):
        if self.conn and not self.dead:
            try:
                self.conn.send(message)
            except (OSError, ValueError):
                self._died("the emulator went away")

    def _stop(self, **kwargs):
        self._tell(("stop",))
        self.dead = True
        self._all_off()
        if self.host:
            self.host.join(5)                       # it writes the old board's memory on its way out

    def _all_off(self):
        for coil in self.coils.values():
            coil.since = None
            coil.off()

    def _died(self, why):
        """No emulator, no game: everything off, and MPF closes so whatever started it starts it again."""
        if self.dead:
            return
        self.dead = True
        self._all_off()
        self.error_log("The original game stopped: %s", why)
        self.machine.stop("the original game stopped")

    def _held(self, ms):
        """Have both flippers been held that long, between games? On the boards that is every ball
        home; on a desk PC, where no switch says so, the flippers never leave."""
        switches = self.machine.switches

        def active(name, ms=None):
            return self.machine.switch_controller.is_active(switches[name], ms=ms)
        home = self.config.get("home", ())
        if self.virtual or not home or len(self.both) < 2:
            return False
        return all(active(name, ms=ms) for name in self.both) and all(active(name) for name in home)

    def _both(self, **kwargs):
        if self._held(LEAVE_MS - 200):
            self.leave()

    def _both_warn(self, **kwargs):
        if self._held(WARN_MS - 200):
            self._warn()

    def _warn(self, **kwargs):
        """Held for a second: the display says what holding on does, and counts down to it."""
        self.warned = True
        self._tell(("hold", LEAVE_MS - WARN_MS))

    def _calm(self, **kwargs):
        if getattr(self, "warned", False):
            self.warned = False
            self._tell(("hold", 0))

    def leave(self, to_new=False, **kwargs):
        """Out of the original game: tools/run.py asks which game to play once this one has closed
        (`to_new`: or starts the new one, when this one cannot run)."""
        if to_new:
            choose(self.machine.machine_path, "")
        else:
            ask_again(self.machine.machine_path)
        self._all_off()
        self.machine.stop("the new game was asked for")

    # ---- every millisecond --------------------------------------------------------------------
    def _tick(self):
        if self.dead:
            return
        try:
            while self.conn.poll():
                self._heard(self.conn.recv())
        except (EOFError, OSError):
            return self._died("the emulator went away")
        for coil in self.coils.values():
            coil.tick(self.now)

    def _heard(self, message):
        what = message[0]
        if what == "edges":
            for now, number, on in message[1]:
                coil = self.coils[number]
                if on:
                    coil.rise(now)
                    for name in self.sticky.get(number, ()):
                        if self.virtual and self.machine.switches[name].state:
                            self.machine.switch_controller.process_switch(name, 0, logical=True)
                else:
                    coil.fall(now)
            self.now = message[2]
        elif what == "lamps":
            for number, entry in self.lamps.items():
                self._light(entry, message[1][number])
        elif what == "others":
            more = message[1]
            for number, entry in self.strings.items():
                self._light(entry, more["strings"][number])
            if self.start_lamp:
                self._light(self.start_lamp, more["start"])
            for number, entry in self.rgb.items():
                if number < len(more["rgb"]) and more["rgb"][number] != entry[1]:
                    entry[1] = more["rgb"][number]
                    entry[0].color(RGBColor(tuple(entry[1])), key="stock")
        elif what == "balls":
            for kind, number, closed in message[1]:
                name = self.places.get((kind, number))
                if name:
                    self.stood[name] = bool(closed)
            self._stand()
        elif what == "key":
            self._key(message[1], message[2])
        elif what == "ready":
            self._ready(message[1], message[2])
        elif what == "leave":
            self.leave()
        elif what == "gone":
            if self.virtual:                        # a desk PC: closing the window ends the game
                self.machine.stop("the display was closed")
        elif what == "error":
            self._died(message[1])
        elif what == "speed":                       # under 1 the PC cannot keep up, and the game runs slow
            (self.warning_log if message[1] < 0.95 else self.info_log)(
                "The original game is running at %d%% of its real speed.", round(message[1] * 100))

    @staticmethod
    def _light(entry, level):
        """One white light at the share of the time the old board has it on."""
        if abs(level - entry[1]) > 0.03:
            entry[1] = level
            value = int(255 * max(0.0, min(1.0, level)))
            entry[0].color(RGBColor((value, value, value)), key="stock")

    def _level(self):
        return level(self.machine)

    def _volume(self, **kwargs):
        self._tell(("volume", self._level()))

    def _key(self, key, down):
        """A key on a desk PC: the switch it stands for, as the new game's display would send it."""
        if not self.virtual or key not in self.keys:
            return
        name, lands = self.keys[key]
        if name in self.owned:                      # a trough or shooter-lane key: a ball drains
            if down:
                self._tell(("drain",))
            return
        if name not in self.config.get("switches", {}):
            return
        process = self.machine.switch_controller.process_switch
        if not lands:
            process(name, 1 if down else 0, logical=True)
        elif down:                                  # a ball lands there: it stays until its coil kicks it out
            process(name, 1, logical=True)
            if not any(name in names for names in self.sticky.values()):
                self.machine.delay.add(ms=150, callback=lambda: process(name, 0, logical=True))
