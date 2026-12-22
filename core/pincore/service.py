"""The service menu: what the operator reaches from the buttons inside the coin door.

    custom_code:
      - pincore.service.Service        in core.yaml: it is there from power-on, in every game

A game tags its switches and the menu knows them only by those tags:
    service_enter       the green button: opens the menu, selects
    service_esc         the red button: goes back, and out of the menu from its first screen
    service_door_open   the coin door's switch (active = open)
    left_flipper, right_flipper     move through a list or change a value; held, they repeat
    start               selects too, and finishes a typed word

Opening the menu ends a game in progress and stops every mode (MPF's service controller does that);
leaving it resets the machine, which starts attract again. With the door open and no game on, the
display says which button opens the menu.

What is on the screen is the machine value `pincore_service`, JSON, '' when nothing is:
    kind    list | level | switches | entry | message | door
    title, path (where this screen is in the menu), help (what the buttons do now)
    rows    [[label, value], ...] and `at`, the row the operator is on
    edit    1 while a row's value is being changed          (list)
    level   0-100                                           (level)
    active  [label, ...] and recent [[label, 1 or 0], ...]  (switches)
    text, chars (the characters around the chosen one), pick (its place in chars)   (entry)
    text, busy                                              (message)
    text, ms (how long until what is held for happens)      (hold: drawn over the game, not in its place)
The events pincore_service_on and pincore_service_off say when that value starts and stops being
shown; core.yaml puts the slide `service` up between them. The menu itself is drawn by
core/addons/pincore/service_menu.gd.

THE SCREENS
    Volume          the master volume, kept over a restart
    Game settings   every entry under `settings:` in the configs
    Screen size     how wide and tall the picture is on the monitor and where it sits, kept over a restart
    Audits          MPF's auditor: games and balls, switches, shots, scores
    Tests           switches (live), coils (one pulse at a time), lights (one or all, four colours)
    Network         this PC's address, and joining a Wi-Fi network (pincore.system)
    The original game   on a converted machine: closes this game and starts the one it shipped with

On such a machine, with no game on and the menu shut, holding both flippers or the red button for
three seconds closes this game for the question asked at power on: which game to play (pincore/boot.py).
After the first second the display says so, with a bar that fills until it happens: let go and nothing does.
    System          the version, update and restart, restart or shut down the PC; started from a USB
                    stick, also copying the game onto the PC's own drive
"""
import json

from mpf.core.custom_code import CustomCode
from mpf.core.utility_functions import Util

from pincore import stock, system

VAR = "pincore_service"
KEY = "pincore_service"
MOVE = "FLIPPERS MOVE  -  GREEN SELECTS  -  RED GOES BACK"
CHARS = ("abcdefghijklmnopqrstuvwxyz" "ABCDEFGHIJKLMNOPQRSTUVWXYZ" "0123456789" " !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
COLOURS = (("WHITE", "ffffff"), ("RED", "ff0000"), ("GREEN", "00ff00"), ("BLUE", "0000ff"))
FIRST, AGAIN = 420, 90          # ms a flipper is held before it repeats, and between repeats
HOLD = 3000                     # ms both flippers, or the red button, are held to be asked which game to play
WARN = 1000                     # ms of that before the display says what holding on will do
HOME = 2000                     # ms after the menu is left before, with no boards, the balls are put home
ONLY_MACHINE = "ONLY ON THE MACHINE'S OWN PC"
SOUND_NAMES = {"auto": "AUTOMATIC", "hdmi": "HDMI", "jack": "THE PC'S JACK"}


def _words(name):
    return str(name).replace("_", " ").upper()


class Screen:
    """One screen of the menu. The newest one opened gets the buttons."""

    title = ""
    kind = "list"
    help = MOVE

    def __init__(self, menu):
        self.menu, self.machine, self.at = menu, menu.machine, 0

    def rows(self):
        return []

    def opened(self):
        """Called when this screen comes to the front for the first time."""

    def closed(self):
        """Called when this screen is left for good."""

    def enter(self):
        """Green, or Start."""

    def key(self, key):
        rows = self.rows()
        if key in ("left", "right") and rows:
            self.at = (self.at + (1 if key == "right" else -1)) % len(rows)
        elif key in ("enter", "start"):
            self.enter()
        elif key == "back":
            self.menu.pop()

    def model(self):
        return {}

    def mine(self):
        """True while this screen is the one showing: late answers from the PC check it."""
        return self.menu.stack and self.menu.stack[-1] is self


class Items(Screen):
    """A list of rows, each with something to do when chosen: items() gives (label, value, action)."""

    def items(self):
        return []

    def rows(self):
        return [[label, value] for label, value, _ in self.items()]

    def enter(self):
        items = self.items()
        if items and items[self.at][2]:
            items[self.at][2]()


class Message(Screen):
    """Words on the screen. Any button leaves it, unless it is `busy` (something is still going on)."""

    kind = "message"

    def __init__(self, menu, title, text, busy=False, then=None):
        super().__init__(menu)
        self.title, self.text, self.busy, self.then = title, text, busy, then
        self.help = "" if busy else "ANY BUTTON GOES BACK"

    def key(self, key):
        if self.busy or key in ("left", "right"):
            return
        self.menu.pop()
        if self.then:
            self.then()

    def model(self):
        return {"text": self.text, "busy": 1 if self.busy else 0}


class Confirm(Screen):
    kind = "message"
    help = "GREEN: YES  -  RED: NO"

    def __init__(self, menu, title, text, action):
        super().__init__(menu)
        self.title, self.text, self.action = title, text, action

    def key(self, key):
        if key == "back":
            self.menu.pop()
        elif key == "enter":
            self.menu.pop()
            self.action()

    def model(self):
        return {"text": self.text, "busy": 0}


class Entry(Screen):
    """A word typed one character at a time: the flippers turn a ring of characters."""

    kind = "entry"
    help = "FLIPPERS CHOOSE  -  GREEN ADDS IT  -  RED DELETES  -  START WHEN DONE"
    SIDE = 7                    # characters shown each side of the chosen one

    def __init__(self, menu, title, done):
        super().__init__(menu)
        self.title, self.done, self.text = title, done, ""

    def key(self, key):
        if key in ("left", "right"):
            self.at = (self.at + (1 if key == "right" else -1)) % len(CHARS)
        elif key == "enter":
            self.text += CHARS[self.at]
        elif key == "back":
            if self.text:
                self.text = self.text[:-1]
            else:
                self.menu.pop()
        elif key == "start":
            self.menu.pop()
            self.done(self.text)

    def model(self):
        ring = [CHARS[(self.at + step) % len(CHARS)] for step in range(-self.SIDE, self.SIDE + 1)]
        return {"text": self.text, "chars": ring, "pick": self.SIDE}


class Volume(Screen):
    title = "VOLUME"
    kind = "level"
    help = "FLIPPERS TURN IT DOWN AND UP  -  RED GOES BACK"
    STEP = 5

    def level(self):
        value = self.machine.variables.get_machine_var("master_volume")
        return int(round(float(value) * 100)) if isinstance(value, (int, float)) else 100       # never set: full, as the display plays it

    def key(self, key):
        if key in ("left", "right"):
            level = max(0, min(100, self.level() + (self.STEP if key == "right" else -self.STEP)))
            self.machine.variables.configure_machine_var(name="master_volume", persist=True)
            self.machine.variables.set_machine_var("master_volume", level / 100.0)
        elif key in ("back", "enter", "start"):
            self.menu.pop()

    def model(self):
        return {"level": self.level()}


class Settings(Screen):
    title = "GAME SETTINGS"
    CHANGE = "FLIPPERS CHANGE IT  -  GREEN KEEPS IT  -  RED LEAVES IT AS IT WAS"

    def __init__(self, menu):
        super().__init__(menu)
        self.entries = sorted(self.machine.settings.get_settings(), key=lambda e: (e.sort, e.label))
        self.editing, self.was = False, None

    def rows(self):
        return [[e.label.upper(), str(self.machine.settings.get_setting_value_label(e.name)).upper()] for e in self.entries]

    def key(self, key):
        if not self.entries:
            return self.menu.pop() if key == "back" else None
        entry = self.entries[self.at]
        settings = self.machine.settings
        if not self.editing:
            if key in ("enter", "start"):
                self.editing, self.was = True, settings.get_setting_value(entry.name)
            else:
                super().key(key)
        elif key in ("left", "right"):
            values = list(entry.values)
            now = values.index(settings.get_setting_value(entry.name)) if settings.get_setting_value(entry.name) in values else 0
            settings.set_setting_value(entry.name, values[(now + (1 if key == "right" else -1)) % len(values)])
        elif key in ("enter", "start"):
            self.editing = False
        elif key == "back":
            settings.set_setting_value(entry.name, self.was)
            self.editing = False

    def model(self):
        return {"edit": 1 if self.editing else 0, "help": self.CHANGE if self.editing else MOVE}


class Fit(Screen):
    """Where the picture sits on the monitor and how big it is, so none of it hides behind the cabinet.

    Kept in the machine value `screen_fit` as "x,y,width,height" in the monitor's pixels ('' = the size
    the game came with, the game's display.cfg). The display's view.gd places the picture from it at once.
    """

    title = "SCREEN SIZE"
    MONITOR = (1920, 1080)
    SMALLEST = (1200, 600)
    STEP = 2
    NAMES = ("WIDTH", "HEIGHT", "LEFT AND RIGHT", "UP AND DOWN")
    CHANGE = "FLIPPERS CHANGE IT  -  GREEN KEEPS IT  -  RED LEAVES IT AS IT WAS"

    def __init__(self, menu):
        super().__init__(menu)
        self.editing, self.was = False, None

    def built_in(self):
        """The game's own numbers, from its display.cfg: [x, y, width, height]."""
        import configparser
        import os
        cfg = configparser.ConfigParser(inline_comment_prefixes=(";",))
        try:
            cfg.read(os.path.join(self.machine.machine_path, "display.cfg"), encoding="utf-8")
            wide = int(float(cfg.get("visible", "width", fallback="1920")))
            return [int(float(cfg.get("visible", "x", fallback="0"))), int(float(cfg.get("visible", "y", fallback="60"))), wide, wide // 2]
        except (configparser.Error, ValueError, OSError):
            return [0, 60, 1920, 960]

    def fit(self):
        try:
            fit = [int(n) for n in str(self.machine.variables.get_machine_var("screen_fit") or "").split(",")]
        except ValueError:
            fit = []
        return fit if len(fit) == 4 else self.built_in()

    def keep(self, fit):
        x, y, wide, tall = fit
        wide = max(self.SMALLEST[0], min(self.MONITOR[0], wide))
        tall = max(self.SMALLEST[1], min(self.MONITOR[1], tall))
        x, y = max(0, min(self.MONITOR[0] - wide, x)), max(0, min(self.MONITOR[1] - tall, y))
        self.machine.variables.configure_machine_var(name="screen_fit", persist=True)
        self.machine.variables.set_machine_var("screen_fit", "%d,%d,%d,%d" % (x, y, wide, tall))

    def rows(self):
        x, y, wide, tall = self.fit()
        return [["WIDTH", str(wide)], ["HEIGHT", str(tall)], ["LEFT AND RIGHT", str(x)], ["UP AND DOWN", str(y)],
                ["BACK TO THE SIZE IT CAME WITH", ""]]

    def key(self, key):
        if not self.editing:
            if key in ("enter", "start") and self.at == 4:
                self.machine.variables.configure_machine_var(name="screen_fit", persist=True)
                self.machine.variables.set_machine_var("screen_fit", "")
            elif key in ("enter", "start"):
                self.editing, self.was = True, self.fit()
            else:
                super().key(key)
        elif key in ("left", "right"):
            x, y, wide, tall = self.fit()
            step = self.STEP if key == "right" else -self.STEP
            if self.at == 0:            # the picture grows and shrinks about its middle
                wide, x = wide + 2 * step, x - step
            elif self.at == 1:
                tall, y = tall + 2 * step, y - step
            elif self.at == 2:
                x += step
            else:
                y += step
            self.keep([x, y, wide, tall])
        elif key in ("enter", "start"):
            self.editing = False
        elif key == "back":
            self.keep(self.was)
            self.editing = False

    def model(self):
        return {"edit": 1 if self.editing else 0, "frame": 1, "help": self.CHANGE if self.editing else MOVE,
                "note": "THE ORANGE LINE IS THE PICTURE'S EDGE: ALL OF IT SHOULD SHOW"}


class Table(Screen):
    """Rows to read, with nothing to choose."""

    help = "FLIPPERS MOVE  -  RED GOES BACK"

    def __init__(self, menu, title, table):
        super().__init__(menu)
        self.title, self.table = title, table or [["NOTHING COUNTED YET", ""]]

    def rows(self):
        return self.table


class Audits(Items):
    title = "AUDITS"

    def _label(self, name):
        switch = self.machine.switches.get(name) if name in self.machine.switches else None
        return (switch.config.get("label") or name).upper() if switch else _words(name)

    def _counts(self, part):
        counts = self.machine.auditor.current_audits.get(part, {}) or {}
        return [[self._label(name), str(count)] for name, count in sorted(counts.items(), key=lambda c: (-c[1], c[0]))]

    def _players(self):
        table = []
        for name, kept in (self.machine.auditor.current_audits.get("player", {}) or {}).items():
            top = kept.get("top") or []
            table.append([_words(name) + " AVERAGE", "{:,}".format(int(kept.get("average", 0)))])
            table.append([_words(name) + " BEST", "{:,}".format(int(top[0])) if top else "-"])
            table.append([_words(name) + " GAMES COUNTED", str(kept.get("total", 0))])
        return table

    def _never(self):
        return [[self._label(name), "NEVER HIT"] for name in sorted(self.machine.auditor.current_audits.get("switches", {}) or {})
                if not self.machine.auditor.current_audits["switches"][name]]

    def items(self):
        def table(title, rows):
            return lambda: self.menu.push(Table(self.menu, title, rows()))
        return [("GAMES AND BALLS", "", table("GAMES AND BALLS", lambda: self._counts("events"))),
                ("SCORES", "", table("SCORES", self._players)),
                ("SWITCHES", "", table("SWITCH HITS", lambda: self._counts("switches"))),
                ("SWITCHES NEVER HIT", "", table("SWITCHES NEVER HIT", self._never)),
                ("SHOTS", "", table("SHOTS MADE", lambda: self._counts("shots")))]


class SwitchTest(Screen):
    title = "SWITCH TEST"
    kind = "switches"
    help = "PRESS ANY SWITCH  -  RED GOES BACK"
    KEEP = 8

    def opened(self):
        self.recent = []
        self.machine.switch_controller.add_monitor(self._changed)

    def closed(self):
        self.machine.switch_controller.remove_monitor(self._changed)

    def _name(self, name):
        switch = self.machine.switches[name]
        return (switch.config.get("label") or name).upper()

    def _changed(self, change):
        if change.name not in self.machine.switches:
            return
        self.recent = ([[self._name(change.name), 1 if change.state else 0]] + self.recent)[:self.KEEP]
        self.menu.show()

    def key(self, key):
        if key == "back":
            self.menu.pop()

    def model(self):
        active = [self._name(s.name) for s in self.machine.switches.values() if self.machine.switch_controller.is_active(s)]
        return {"active": sorted(active), "recent": self.recent}


class CoilTest(Screen):
    title = "COIL TEST"
    help = "FLIPPERS CHOOSE  -  GREEN FIRES IT ONCE  -  RED GOES BACK"

    def __init__(self, menu):
        super().__init__(menu)
        self.coils = [entry.coil for entry in self.machine.service.get_coil_map()]
        self.coils += list(getattr(self.machine, "shakers", {}).values())      # a shaker on its own board is tested here too
        self.fired = ""

    def rows(self):
        return [[(coil.config.get("label") or coil.name).upper(),
                 str(coil.hw_driver.number if hasattr(coil, "hw_driver") else coil.config["number"]).upper()] for coil in self.coils]

    def enter(self):
        if self.coils:
            coil = self.coils[self.at]
            if hasattr(coil, "hw_driver"):
                coil.pulse()
            else:
                coil.pulse(0.5)                     # a shaker: half a second
            self.fired = (coil.config.get("label") or coil.name).upper()

    def model(self):
        return {"note": "FIRED: " + self.fired if self.fired else "KEEP HANDS OFF THE PLAYFIELD"}


class LightTest(Screen):
    title = "LIGHT TEST"
    help = "FLIPPERS CHOOSE  -  GREEN CHANGES THE COLOUR  -  RED GOES BACK"

    def __init__(self, menu):
        super().__init__(menu)
        self.lights = [entry.light for entry in self.machine.service.get_light_map()]
        self.colour = 0

    def rows(self):
        return [["ALL LIGHTS", str(len(self.lights))]] + [
            [(light.config.get("label") or light.name).upper(), str(light.config.get("number") or "")] for light in self.lights]

    def _apply(self):
        for index, light in enumerate(self.lights):
            lit = self.at == 0 or index == self.at - 1
            light.color(COLOURS[self.colour][1] if lit else "000000", key=KEY, priority=1000000)

    def opened(self):
        self._apply()

    def closed(self):
        for light in self.lights:
            light.remove_from_stack_by_key(KEY)

    def key(self, key):
        if key in ("enter", "start"):
            self.colour = (self.colour + 1) % len(COLOURS)
        else:
            super().key(key)
        if self.mine():
            self._apply()

    def model(self):
        return {"note": COLOURS[self.colour][0]}


class Tests(Items):
    title = "TESTS"

    def items(self):
        return [("SWITCHES", "", lambda: self.menu.push(SwitchTest(self.menu))),
                ("COILS", "", lambda: self.menu.push(CoilTest(self.menu))),
                ("LIGHTS", "", lambda: self.menu.push(LightTest(self.menu)))]


class Wifi(Items):
    title = "JOIN A WI-FI NETWORK"

    def opened(self):
        self.found = None
        self.menu.background(system.wifi_scan, self._scanned, self)

    def _scanned(self, found):
        self.found = found or []
        self.at = 0

    def items(self):
        if self.found is None:
            return [("LOOKING FOR NETWORKS...", "", None)]
        if not self.found:
            return [("NO NETWORKS FOUND", "GREEN LOOKS AGAIN", self.opened)]
        return [(name, "%d%%%s" % (strength, "  PASSWORD" if locked else ""), lambda n=name, k=locked: self._chosen(n, k))
                for name, strength, locked in self.found]

    def _chosen(self, name, locked):
        if locked:
            self.menu.push(Entry(self.menu, "PASSWORD FOR " + name.upper(), lambda word: self._join(name, word)))
        else:
            self._join(name, "")

    def _join(self, name, word):
        wait = Message(self.menu, "WI-FI", "JOINING %s..." % name.upper(), busy=True)
        self.menu.push(wait)

        def joined(answer):
            worked, said = answer or (False, "COULD NOT JOIN " + name.upper())
            self.menu.pop()
            if worked:
                self.menu.pop()             # back to the network screen, which looks up the new address
                self.menu.stack[-1].opened()
            self.menu.push(Message(self.menu, "WI-FI", said))
        self.menu.background(lambda: system.wifi_join(name, word), joined, wait)


class Network(Items):
    title = "NETWORK"

    def opened(self):
        self.state = None
        self.menu.background(system.network, self._known, self)

    def _known(self, state):
        self.state = state or {}

    def key(self, key):
        super().key(key)
        if self.mine() and key == "enter" and self.at != 2:
            self.opened()                   # green on a row that only tells: look again

    def items(self):
        state = self.state
        if state is None:
            return [("LOOKING...", "", None)]
        by = "CABLE" if state.get("cable") else ("WI-FI: " + state["wifi"] if state.get("wifi") else "-")
        return [("ADDRESS", state.get("address") or "NOT CONNECTED", None),
                ("CONNECTED BY", by, None),
                ("JOIN A WI-FI NETWORK", "" if system.managed() else ONLY_MACHINE,
                 (lambda: self.menu.push(Wifi(self.menu))) if system.managed() else None)]


class System(Items):
    title = "SYSTEM"

    def opened(self):
        self.drive = ""
        self.menu.background(system.install_target, self._found, self)

    def _found(self, drive):
        self.drive = drive or ""

    def _install(self):
        wait = Message(self.menu, "INSTALL", "COPYING THE GAME ONTO THE PC'S OWN DRIVE. THIS TAKES A FEW MINUTES...", busy=True)
        self.menu.push(wait)

        def copied(answer):
            self.menu.pop()
            self.menu.push(Message(self.menu, "INSTALL", (answer or (False, "THE COPY DID NOT FINISH."))[1]))
        self.menu.background(system.install, copied, wait)

    def _ask(self, title, text, action):
        if not (system.kiosk() or system.fake()):
            return lambda: self.menu.push(Message(self.menu, title, ONLY_MACHINE))
        return lambda: self.menu.push(Confirm(self.menu, title, text, action))

    def _leave(self, text, action):
        self.menu.push(Message(self.menu, "SYSTEM", text, busy=True))
        self.machine.delay.add(ms=1500, callback=action, name="pincore_service_leave")     # long enough to read

    def items(self):
        stick = [("INSTALL ON THIS PC'S OWN DRIVE", "",
                  lambda: self.menu.push(Confirm(self.menu, "INSTALL", "THIS ERASES %s AND COPIES THE GAME ONTO IT, "
                                                 "SO THE PC STARTS WITHOUT THE USB STICK." % self.drive, self._install)))] if self.drive else []
        return stick + [("VERSION", system.version().upper(), None),
                ("SOUND OUT", SOUND_NAMES[self.menu.sound_out()], self.menu.next_sound_out),
                ("UPDATE AND RESTART THE GAME", "",
                 self._ask("UPDATE", "THE GAME CLOSES, FETCHES THE NEWEST VERSION AND STARTS AGAIN.",
                           lambda: self._leave("CLOSING THE GAME TO UPDATE...", self.machine.stop))),
                ("RESTART THE PC", "",
                 self._ask("RESTART THE PC", "THE PC SHUTS DOWN AND STARTS AGAIN.",
                           lambda: self._leave("RESTARTING THE PC...", lambda: system.power("restart")))),
                ("SHUT DOWN THE PC", "",
                 self._ask("SHUT DOWN", "THE PC SHUTS DOWN. CUT THE POWER WHEN THE SCREEN GOES DARK.",
                           lambda: self._leave("SHUTTING DOWN...", lambda: system.power("off"))))]


def start_original(menu):
    """Close this game for the original one: whatever started this one starts it (pincore/stock.py)."""
    menu.push(Message(menu, "THE ORIGINAL GAME", "CLOSING THIS GAME TO START IT...", busy=True))
    stock.choose(menu.machine.machine_path, "stock")
    menu.machine.delay.add(ms=1500, callback=menu.machine.stop, name="pincore_service_leave")


class Main(Items):
    title = "SERVICE MENU"
    help = "FLIPPERS MOVE  -  GREEN SELECTS  -  RED LEAVES THE MENU"

    def items(self):
        menu = self.menu
        return [("VOLUME", "%d" % Volume(menu).level(), lambda: menu.push(Volume(menu))),
                ("GAME SETTINGS", "", lambda: menu.push(Settings(menu))),
                ("SCREEN SIZE", "", lambda: menu.push(Fit(menu))),
                ("AUDITS", "", lambda: menu.push(Audits(menu))),
                ("TESTS", "", lambda: menu.push(Tests(menu))),
                ("NETWORK", "", lambda: menu.push(Network(menu))),
                ("SYSTEM", "", lambda: menu.push(System(menu)))] + self.original() + [
                ("LEAVE THE MENU", "", menu.close)]

    def original(self):
        """A machine converted from another maker's board can play the game it shipped with (pincore/stock.py)."""
        menu, path = self.menu, self.machine.machine_path
        if not stock.settings(path):
            return []
        if not stock.card(path):
            return [("THE ORIGINAL GAME", "NOT ON THIS PC", self._fetch)]

        return [("THE ORIGINAL GAME", "", lambda: menu.push(Confirm(
            menu, "THE ORIGINAL GAME",
            "THIS GAME CLOSES AND THE ORIGINAL ONE STARTS. TO CHOOSE AGAIN, HOLD THE RED BUTTON FOR THREE SECONDS.", lambda: start_original(menu))))]

    def _fetch(self):
        """The maker's game file is not here: offer to download it from the maker."""
        menu, path = self.menu, self.machine.machine_path
        config = stock.settings(path) or {}
        if not config.get("from"):
            return menu.push(Message(menu, "THE ORIGINAL GAME", "ITS MAKER'S GAME FILE IS NOT ON THIS PC YET."))
        size = "%d MB" % round(int(config.get("size") or 0) / 2 ** 20)
        start = "DOWNLOADING IT FROM %s..." % config.get("maker", "ITS MAKER")

        def download():
            wait = Message(menu, "THE ORIGINAL GAME", start, busy=True)
            menu.push(wait)
            loop = self.machine.clock.loop

            def show(share):
                text = "%s %d%%" % (start, int(share * 100))
                if text != wait.text:
                    wait.text = text
                    if wait in menu.stack:
                        menu.show()

            def downloaded(answer):
                menu.pop()
                menu.push(Message(menu, "THE ORIGINAL GAME", (answer or (False, "THE DOWNLOAD DID NOT FINISH."))[1]))
            menu.background(lambda: stock.fetch(path, lambda share: loop.call_soon_threadsafe(show, share)), downloaded, wait)
        menu.push(Confirm(
            menu, "THE ORIGINAL GAME",
            "THE GAME THIS MACHINE SHIPPED WITH RUNS FROM ITS MAKER'S OWN GAME FILE, WHICH IS NOT ON THIS PC YET. "
            "DOWNLOAD IT FROM %s NOW? IT IS %s AND TAKES A FEW MINUTES." % (config.get("maker", "ITS MAKER"), size), download))


class Service(CustomCode):
    """The menu: a stack of screens, the buttons that drive it, and what the display is told."""

    def on_load(self):
        self.stack = []
        self.closing = False
        self.shown = False
        self.door = False
        self.warned = set()         # the holds (flippers, red) the display is counting down now
        events = self.machine.events
        events.add_handler("sw_service_enter_active", lambda **kwargs: self.pressed("enter"))
        events.add_handler("sw_service_esc_active", lambda **kwargs: self.pressed("back"))
        events.add_handler("sw_start_active", lambda **kwargs: self.pressed("start"))
        for side, tag in (("left", "left_flipper"), ("right", "right_flipper")):
            events.add_handler("sw_%s_active" % tag, lambda side=side, tag=tag, **kwargs: self.held(side, tag))
        events.add_handler("sw_service_door_open_active", lambda **kwargs: self._door(True))
        events.add_handler("sw_service_door_open_inactive", lambda **kwargs: self._door(False))
        for tag in ("left_flipper", "right_flipper"):
            events.add_handler("sw_%s_active" % tag, lambda **kwargs: self._hold("flippers", ("left_flipper", "right_flipper")))
            events.add_handler("sw_%s_inactive" % tag, lambda **kwargs: self._let_go("flippers"))
        events.add_handler("sw_service_esc_active", lambda **kwargs: self._hold("red", ("service_esc",)))
        events.add_handler("sw_service_esc_inactive", lambda **kwargs: self._let_go("red"))
        events.add_handler("game_started", lambda **kwargs: self.show())
        events.add_handler("reset_complete", self._reset_done)
        self.machine.variables.set_machine_var(VAR, "")
        events.add_handler("init_done", lambda **kwargs: self._send_sound(), priority=-1000)

    # ---- where the sound comes out ----------------------------------------------------------------
    def sound_out(self):
        value = self.machine.variables.get_machine_var("sound_out")
        return value if value in system.SOUND_OUT else "auto"

    def next_sound_out(self):
        """Green on the System screen's row: the next of auto, HDMI and the jack, kept over a restart."""
        choices = system.SOUND_OUT
        self.machine.variables.configure_machine_var(name="sound_out", persist=True)
        self.machine.variables.set_machine_var("sound_out", choices[(choices.index(self.sound_out()) + 1) % len(choices)])
        self._send_sound(heard=True)

    def _send_sound(self, heard=False):
        if not system.kiosk() or system.fake():
            return
        def done(future):
            if not future.cancelled() and not future.exception():
                self.machine.log.info(future.result())
                if heard:
                    self.machine.events.post("fx", group="menu_select")     # so the new output is heard at once
        self.machine.clock.loop.run_in_executor(None, system.sound_out, self.sound_out()).add_done_callback(done)

    # ---- open and closed --------------------------------------------------------------------------
    @property
    def open(self):
        return bool(self.stack)

    def start(self):
        if self.open or self.closing:
            return
        self.machine.service.start_service()        # ends a game in progress and stops every mode
        self.machine.events.post("music_stop")      # and nothing plays over the menu
        self.machine.events.post("fx", group="menu_select")
        self.push(Main(self))

    def close(self):
        while self.stack:
            self.stack.pop().closed()
        self.machine.delay.remove("pincore_service_repeat")
        self.closing = True
        self.show()
        self.machine.clock.loop.create_task(self.machine.service.stop_service())     # resets: attract starts again

    def _down(self, tag):
        return any(self.machine.switch_controller.is_active(s) for s in self.machine.switches.items_tagged(tag))

    def _hold(self, name, tags):
        if all(self._down(tag) for tag in tags):
            self.machine.delay.reset(name="pincore_hold_" + name, ms=HOLD, callback=self.ask_again)
            self.machine.delay.reset(name="pincore_warn_" + name, ms=WARN, callback=self._warn, held=name)

    def _let_go(self, name):
        self.machine.delay.remove("pincore_hold_" + name)
        self.machine.delay.remove("pincore_warn_" + name)
        if name in self.warned:
            self.warned.discard(name)
            self.show()

    def _may_ask(self):
        path = self.machine.machine_path
        return not (self.open or self.closing or self.machine.game is not None
                    or not stock.settings(path) or not stock.card(path))

    def _warn(self, held):
        """Held for a second: the display says what holding on does, and counts down to it."""
        if self._may_ask():
            self.warned.add(held)
            self.show()

    def ask_again(self):
        """Held long enough: close this game so the machine asks which game to play."""
        self.warned.clear()
        if not self._may_ask():
            return self.show()
        stock.ask_again(self.machine.machine_path)
        self.push(Message(self, "CHOOSE A GAME", "CLOSING THIS GAME...", busy=True))
        self.machine.delay.add(ms=1000, callback=self.machine.stop, name="pincore_service_leave")

    def _reset_done(self, **kwargs):
        self.closing = False
        self.door = any(self.machine.switch_controller.is_active(s) for s in self.machine.switches.items_tagged("service_door_open"))
        self.show()
        if self.machine.options.get("force_platform") in ("virtual", "smart_virtual"):
            self.machine.delay.reset(name="pincore_service_home", ms=HOME, callback=self._balls_home)

    def _balls_home(self):
        """No boards, so no playfield: a ball the menu took out of play could never roll home, and no
        game starts while one is out. Put each of them in an empty place in the trough."""
        if self.open or self.machine.game is not None:
            return
        held = sum(device.balls for device in self.machine.ball_devices.values() if not device.is_playfield())
        out = self.machine.ball_controller.num_balls_known - held
        for device in self.machine.ball_devices.items_tagged("trough"):
            for switch in Util.string_to_list(device.config["ball_switches"]):
                switch = self.machine.switches[switch] if isinstance(switch, str) else switch
                if out > 0 and not self.machine.switch_controller.is_active(switch):
                    self.machine.switch_controller.process_switch(switch.name, 1, logical=True)
                    out -= 1

    def _door(self, is_open):
        self.door = is_open
        self.show()

    # ---- the screens ------------------------------------------------------------------------------
    def push(self, screen):
        self.stack.append(screen)
        screen.opened()
        self.show()

    def pop(self):
        if self.stack:
            self.stack.pop().closed()
        if self.stack:
            self.show()
        elif not self.closing:
            self.close()

    def background(self, work, done, screen):
        """Run `work` (it may wait on the PC) off the game's loop, then `done(its answer)` if `screen` is still up."""
        def finish(answer):
            if screen in self.stack:
                done(answer)
                self.show()
        if system.fake() or getattr(self.machine, "pincore_sync", False):
            return finish(work())
        future = self.machine.clock.loop.run_in_executor(None, work)
        future.add_done_callback(lambda f: finish(None if f.cancelled() or f.exception() else f.result()))

    # ---- the buttons ------------------------------------------------------------------------------
    def pressed(self, key):
        if self.closing:
            return
        if not self.open:
            if key == "enter":
                self.start()
            return
        # a soft sound for every press, so the menu answers the hand (and a new volume is heard at once)
        self.machine.events.post("fx", group={"enter": "menu_select", "start": "menu_select", "back": "menu_back"}.get(key, "menu_move"))
        self.stack[-1].key(key)
        if self.open:
            self.show()

    def held(self, key, tag):
        if not self.open:
            return
        self.pressed(key)
        self.machine.delay.reset(name="pincore_service_repeat", ms=FIRST, callback=self._again, key=key, tag=tag)

    def _again(self, key, tag):
        down = any(self.machine.switch_controller.is_active(s) for s in self.machine.switches.items_tagged(tag))
        if not down or not self.open or isinstance(self.stack[-1], SwitchTest):
            return
        self.pressed(key)
        self.machine.delay.reset(name="pincore_service_repeat", ms=AGAIN, callback=self._again, key=key, tag=tag)

    # ---- what the display is told -----------------------------------------------------------------
    def show(self):
        if self.open:
            screen = self.stack[-1]
            said = {"kind": screen.kind, "title": screen.title, "help": screen.help, "rows": screen.rows(), "at": screen.at,
                    "path": "  >  ".join(s.title for s in self.stack[:-1])}
            said.update(screen.model())
        elif self.warned and self.machine.game is None:
            said = {"kind": "hold", "title": "SWITCH GAMES", "text": "KEEP HOLDING  -  LET GO TO STAY",
                    "ms": HOLD - WARN, "path": "", "help": "", "at": -1, "rows": []}
        elif self.door and not self.closing and self.machine.game is None:
            said = {"kind": "door", "title": "COIN DOOR OPEN", "path": "", "help": "", "at": -1,
                    "rows": [["GREEN BUTTON", "THE SERVICE MENU"], ["CLOSE THE DOOR", "BACK TO THE GAME"]]}
        else:
            said = None
        self.machine.variables.set_machine_var(VAR, json.dumps(said) if said else "")
        if bool(said) != self.shown:
            self.shown = bool(said)
            self.machine.events.post("pincore_service_on" if said else "pincore_service_off")
