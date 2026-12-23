"""The machine's original game: its maker's own program in an emulator, on this machine's boards (pincore/stock.py).

These tests stand in for the emulator: none of them needs the maker's game file.
"""
import importlib.util
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

from mpf.tests.MpfMachineTestCase import MpfMachineTestCase
from ruamel.yaml import YAML

from test_service import ServiceCase

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import stock as stock_tool          # noqa: E402  tools/stock.py
from assemble import assemble       # noqa: E402


def logic():
    """core/pincore/stock.py by itself, for the parts that need no machine."""
    spec = importlib.util.spec_from_file_location("stock_logic", ROOT / "core" / "pincore" / "stock.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load(path):
    return YAML(typ="safe").load(Path(path).read_text(encoding="utf-8"))


class TestTheMap:
    """machines/jetsons/stock.yaml against the game's own parts."""

    def setup_method(self):
        self.map = load(ROOT / "machines" / "jetsons" / "stock.yaml")
        self.devices = load(ROOT / "machines" / "jetsons" / "config" / "devices.yaml")

    def test_every_part_it_names_is_a_part_of_the_game(self):
        for part in ("switches", "coils", "lights", "shakers"):
            assert not set(self.map[part]) - set(self.devices[part]), part
        for name in self.map["hold"] + self.map.get("pwm", []):
            assert name in self.map["coils"]
        named = list(self.map["strings"]) + list(self.map["rgb"]) + [self.map["start_lamp"]]
        assert not set(named) - set(self.devices["lights"])
        assert all(0 <= n < 16 for n in self.map["strings"].values())
        assert len(set(named) | set(self.map["lights"])) == len(named) + len(self.map["lights"])
        for switch, coil in self.map["kicks"].items():
            assert switch in self.map["switches"] and coil in self.map["coils"]
        assert self.map["leave"] in self.map["switches"]

    def test_the_download_is_pinned_to_one_version(self):
        assert self.map["from"].startswith("https://")
        assert isinstance(self.map["sha256"], str) and len(self.map["sha256"]) == 64 and self.map["size"] > 0

    def test_no_two_parts_stand_in_the_same_place(self):
        where = [place[:2] for spec in self.map["switches"].values() for place in logic().places(spec)]
        assert len(where) == len(set(where))
        for part, most in (("coils", 24), ("lights", 64)):
            numbers = list(self.map[part].values()) + (list(self.map["shakers"].values()) if part == "coils" else [])
            assert len(numbers) == len(set(numbers)) and all(0 <= n < most for n in numbers), part

    def test_a_place_is_read_with_its_kind_number_and_direction(self):
        places = logic().places
        assert places("c12") == [("c", 12, False)]
        assert places("!c1") == [("c", 1, True)]
        assert places(["c14", "m8"]) == [("c", 14, False), ("m", 8, False)]


class TestItsConfig:
    """What tools/stock.py hands MPF: the parts and the boards, and nothing that acts by itself."""

    def setup_method(self):
        self.config = stock_tool.config("jetsons")

    def test_it_has_the_parts_and_the_boards(self):
        assert self.config["hardware"]["platform"] == "fast"
        assert self.config["switches"]["s_start"]["number"] == "cab-0"
        assert self.config["coils"]["c_plunger"]["number"] == "pf1-5"

    def test_nothing_in_mpf_answers_a_switch(self):
        for part in ("switches", "coils"):
            assert not [name for name, entry in self.config[part].items() if "tags" in entry], part
        for section in ("flippers", "autofire_coils", "modes", "config"):
            assert section not in self.config
        assert self.config["custom_code"] == ["pincore.stock.Stock"]

    def test_the_original_program_may_hold_any_coil(self):
        assert all(entry["allow_enable"] for entry in self.config["coils"].values())

    def test_it_stays_off_the_new_games_port(self):
        assert self.config["bcp"]["servers"]["url_style"]["port"] not in (5050, 5051, 5052)


class TestACoil:
    """One coil's pin, followed in the emulated board's milliseconds."""

    def coil(self, kind):
        return logic().Coil(MagicMock(), kind)

    def test_a_pulse_is_sent_when_the_pin_falls_until_its_length_is_known(self):
        coil = self.coil("pulse")
        coil.rise(1000)
        coil.driver.pulse.assert_not_called()
        coil.fall(1010)
        coil.driver.pulse.assert_called_once_with(pulse_ms=10)

    def test_a_known_length_is_fired_the_moment_the_pin_rises(self):
        coil = self.coil("pulse")
        for start in (1000, 2000, 3000):
            coil.rise(start)
            coil.fall(start + 10)
        coil.driver.pulse.reset_mock()
        coil.rise(4000)
        coil.driver.pulse.assert_called_once_with(pulse_ms=10)
        coil.fall(4010)
        assert coil.driver.pulse.call_count == 1          # not fired twice

    def test_a_pulse_coil_left_on_is_held_until_its_pin_falls(self):
        coil = self.coil("pulse")
        coil.rise(1000)
        coil.tick(1030)
        coil.driver.enable.assert_not_called()
        coil.tick(1100)
        coil.driver.enable.assert_called_once()
        coil.fall(4000)
        coil.driver.disable.assert_called_once()
        coil.driver.pulse.assert_not_called()

    def test_a_hold_coil_is_on_from_the_rise_to_the_fall(self):
        coil = self.coil("hold")
        coil.rise(1000)
        coil.driver.enable.assert_called_once_with(pulse_ms=1, hold_power=1.0)
        coil.fall(3000)
        coil.driver.disable.assert_called_once()

    def test_a_pwm_coil_is_held_at_the_share_of_time_its_pin_is_on(self):
        coil = self.coil("pwm")
        for start in range(1000, 1080, 8):          # 1 ms on in every 8
            coil.rise(start)
            coil.fall(start + 1)
        coil.driver.enable.assert_called_once_with(pulse_ms=1, hold_power=0.125)
        coil.tick(1100)
        coil.driver.disable.assert_not_called()
        coil.tick(1200)                             # no pulse for a while: off
        coil.driver.disable.assert_called_once()

    def test_off_switches_a_held_coil_off_once(self):
        coil = self.coil("hold")
        coil.rise(1000)
        coil.off()
        coil.off()
        coil.driver.disable.assert_called_once()


class TestTheDownload:
    """The maker's file, fetched to where the game looks for it, and kept only if it is the known version."""

    def machine(self, tmp_path, sha=None):
        import hashlib
        source = tmp_path / "at-the-maker.zip"
        source.write_bytes(b"the maker's game " * 5000)
        path = tmp_path / "build" / "game"
        path.mkdir(parents=True)
        (path / "stock.yaml").write_text(
            "card: Game_Code.zip\nfrom: %s\nsize: %d\nsha256: '%s'\n" % (
                source.as_uri(), source.stat().st_size, sha or hashlib.sha256(source.read_bytes()).hexdigest()))
        return path, tmp_path / "media" / "stock" / "Game_Code.zip"

    def test_the_file_lands_where_the_game_looks(self, tmp_path):
        stock = logic()
        path, dest = self.machine(tmp_path)
        shares = []
        worked, said = stock.fetch(path, shares.append)
        assert worked and "ON THIS PC NOW" in said
        assert stock.card(path) == dest and shares[-1] == 1.0

    def test_another_version_is_not_kept(self, tmp_path):
        stock = logic()
        path, dest = self.machine(tmp_path, sha="0" * 64)
        worked, said = stock.fetch(path)
        assert not worked and "NOT THE VERSION" in said
        assert not list(dest.parent.iterdir())

    def test_a_download_that_stops_leaves_nothing(self, tmp_path):
        stock = logic()
        path, dest = self.machine(tmp_path)
        (tmp_path / "at-the-maker.zip").unlink()
        worked, said = stock.fetch(path)
        assert not worked and "DID NOT FINISH" in said
        assert stock.card(path) is None


class Pipe:
    """Stands in for the pipe to the emulator's process."""

    def __init__(self):
        self.heard, self.said = [], []

    def poll(self):
        return bool(self.heard)

    def recv(self):
        return self.heard.pop(0)

    def send(self, message):
        self.said.append(message)


class TestTheBridge(MpfMachineTestCase):
    """MPF under the original game's config, with the emulator stood in for."""

    @staticmethod
    def _load_mc_players(cls):
        """MPF's own test base loads the old Kivy display's players here; we have none."""

    def get_machine_path(self):
        out = assemble("jetsons", ROOT / "build" / "test-jetsons")
        stock_tool.write("jetsons", out)
        return str(out)

    def get_config_file(self):
        return "stock.yaml"

    def get_platform(self):
        return "virtual"

    def setUp(self):
        self.pipe = Pipe()
        self.launched = []
        from mpf.core import custom_code                # noqa: F401  (MPF is importable; pincore is not yet)
        sys.path.insert(0, self.get_machine_path())
        self.addCleanup(sys.path.remove, self.get_machine_path())
        from pincore import stock
        self.stock = stock
        card = Path(self.get_machine_path()) / "data" / "stock" / "card-for-tests.zip"
        card.parent.mkdir(parents=True, exist_ok=True)
        card.write_bytes(b"")

        def launch(code, *args):
            self.launched.append(args)
            return self.pipe
        for patcher in (patch.object(stock, "card", lambda *a, **k: card), patch.object(stock.Stock, "_launch", launch),
                        patch.object(stock, "TICK", 0.01)):
            patcher.start()
            self.addCleanup(patcher.stop)
        super().setUp()
        self.pipe.heard.append(("ready", "Jetsons", [["m", 34], ["m", 35], ["m", 32], ["c", 10]]))
        self.advance_time_and_run(0.1)

    def test_the_emulator_is_told_where_everything_is(self):
        _card, _data, virtual, pins, cabinet, picture, volume, port = self.launched[0]
        self.assertTrue(virtual)
        self.assertEqual(16, sum(len(v) for v in pins.values()))        # every coil's pin is watched
        self.assertIn(12, cabinet)                                      # Start
        self.assertEqual({"x": 36, "y": 78, "w": 1848, "h": 924}, picture)
        self.assertTrue(0.0 <= volume <= 1.0)

    def test_no_game_of_mpfs_own_starts(self):
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(1)
        self.assertIsNone(self.machine.game)

    def test_a_switch_is_closed_on_the_old_board(self):
        self.pipe.said.clear()
        self.hit_switch_and_run("s_start", 0.1)
        self.assertIn(("sw", "c12", True), self.pipe.said)
        self.release_switch_and_run("s_start", 0.1)
        self.assertIn(("sw", "c12", False), self.pipe.said)
        self.hit_switch_and_run("s_pop_left", 0.1)
        self.assertIn(("sw", 20, True), self.pipe.said)

    def test_the_door_switch_is_the_other_way_round(self):
        self.assertIn(("sw", "c1", True), self.pipe.said)               # door shut: closed on the old board
        self.hit_switch_and_run("s_door_open", 0.1)
        self.assertIn(("sw", "c1", False), self.pipe.said)

    def balls(self, trough_1, trough_2, trough_3, lane):
        self.pipe.heard.append(("balls", [("c", 10, trough_1), ("m", 34, trough_2), ("m", 35, trough_3), ("m", 32, lane)]))
        self.advance_time_and_run(0.1)

    def test_our_switches_show_where_the_stand_in_balls_are(self):
        self.balls(True, True, True, False)
        self.assertSwitchState("s_trough_3", 1)
        self.assertSwitchState("s_shooter_lane", 0)
        self.balls(True, True, False, True)             # one loaded into the shooter lane
        self.assertSwitchState("s_trough_3", 0)
        self.assertSwitchState("s_shooter_lane", 1)
        self.assertNotIn(("drain",), self.pipe.said)    # the emulator's own moves are not drains

    def test_a_trough_switch_closed_by_hand_drains_the_ball_and_is_put_right(self):
        self.balls(True, True, False, False)            # one ball in play
        self.pipe.said.clear()
        self.hit_switch_and_run("s_trough_3", 0.1)      # the dev console's Drain
        self.assertIn(("drain",), self.pipe.said)
        self.advance_time_and_run(2)
        self.assertSwitchState("s_trough_3", 0)         # until the emulator says the ball is home
        self.balls(True, True, True, False)
        self.assertSwitchState("s_trough_3", 1)

    def test_the_stand_in_balls_keep_their_own_switches(self):
        self.pipe.said.clear()
        self.hit_switch_and_run("s_trough_2", 0.1)
        self.assertEqual([], [m for m in self.pipe.said if m[0] == "sw"])

    def test_a_coil_the_program_fires_is_fired_here(self):
        coil = self.machine.coils["c_pop_left"]
        coil.pulse = MagicMock()
        self.pipe.heard.append(("edges", [(5000, 18, True), (5010, 18, False)], 5010))
        self.advance_time_and_run(0.1)
        coil.pulse.assert_called_once_with(pulse_ms=10)

    def test_the_shaker_runs_at_the_share_of_the_time_its_pin_is_on(self):
        shaker = self.machine.shakers["shaker"]
        shaker.pulse, shaker.stop = MagicMock(), MagicMock()
        edges = []
        for start in range(5000, 5080, 8):                              # 1 ms on in every 8
            edges += [(start, 1, True), (start + 1, 1, False)]
        self.pipe.heard.append(("edges", edges, 5080))
        self.advance_time_and_run(0.1)
        self.assertAlmostEqual(0.125, shaker.pulse.call_args[0][1], places=2)
        shaker.stop.assert_not_called()
        self.pipe.heard.append(("edges", [], 5200))                     # the pin has stopped
        self.advance_time_and_run(0.1)
        shaker.stop.assert_called_once()

    def test_a_lamp_the_program_lights_is_lit_here(self):
        levels = [0.0] * 64
        levels[16] = 1.0                                                # George
        self.pipe.heard.append(("lamps", levels))
        self.advance_time_and_run(0.1)
        self.assertEqual([255, 255, 255], list(self.machine.lights["l_george"].get_color()))
        self.assertEqual([0, 0, 0], list(self.machine.lights["l_jane"].get_color()))

    def test_the_lighting_the_start_lamp_and_the_cabinet_follow_the_program(self):
        strings = [0.0] * 16
        strings[10] = 1.0                                               # left general lighting
        strings[8] = 0.5                                                # ramp flasher, half the time
        self.pipe.heard.append(("others", {"strings": strings, "start": 1.0, "rgb": [[255, 0, 0], [0, 0, 255]]}))
        self.advance_time_and_run(0.1)
        colour = lambda name: list(self.machine.lights[name].get_color())   # noqa: E731
        self.assertEqual([255, 255, 255], colour("l_gi_left"))
        self.assertEqual([0, 0, 0], colour("l_gi_right"))
        self.assertEqual([127, 127, 127], colour("l_flasher_ramp"))
        self.assertEqual([255, 255, 255], colour("l_start_button"))
        self.assertEqual([255, 0, 0], colour("l_cabinet_left"))
        self.assertEqual([0, 0, 255], colour("l_cabinet_right"))

    def test_a_cabinet_light_the_program_has_not_set_is_left_alone(self):
        self.pipe.heard.append(("others", {"strings": [0.0] * 16, "start": 0.0, "rgb": []}))
        self.advance_time_and_run(0.1)
        self.assertEqual([0, 0, 0], list(self.machine.lights["l_cabinet_left"].get_color()))

    def test_a_key_on_a_desk_pc_is_its_switch(self):
        self.pipe.said.clear()
        self.pipe.heard.append(("key", "1", True))
        self.advance_time_and_run(0.1)
        self.assertIn(("sw", "c12", True), self.pipe.said)
        self.pipe.heard.append(("key", "F1", True))                     # a trough key: a ball drains
        self.advance_time_and_run(0.1)
        self.assertIn(("drain",), self.pipe.said)

    def test_a_ball_in_the_scoop_stays_until_the_program_kicks_it_out(self):
        self.pipe.heard.append(("key", "D", True))
        self.pipe.heard.append(("key", "D", False))
        self.advance_time_and_run(1)
        self.assertSwitchState("s_scoop", 1)
        self.pipe.heard.append(("edges", [(9000, 8, True), (9013, 8, False)], 9013))
        self.advance_time_and_run(0.1)
        self.assertSwitchState("s_scoop", 0)

    def test_the_red_button_held_asks_which_game_again(self):
        self.stock.choose(self.get_machine_path(), "stock")
        self.machine.stop = MagicMock()
        self.hit_switch_and_run("s_service_red", 1)
        self.machine.stop.assert_not_called()
        self.advance_time_and_run(2.5)
        self.machine.stop.assert_called_once()
        self.assertEqual("stock", self.stock.last(self.get_machine_path()))         # still the one played last
        self.assertEqual("boot", self.stock.next_file(self.get_machine_path()).read_text())
        self.stock.choose(self.get_machine_path(), "", now=False)
        self.stock.next_file(self.get_machine_path()).unlink()

    def test_the_display_is_told_while_the_red_button_is_held(self):
        self.machine.stop = MagicMock()
        self.pipe.said.clear()
        self.hit_switch_and_run("s_service_red", 0.5)
        self.assertNotIn(("hold", 2000), self.pipe.said)
        self.advance_time_and_run(1)
        self.assertIn(("hold", 2000), self.pipe.said)
        self.release_switch_and_run("s_service_red", 0.1)
        self.assertIn(("hold", 0), self.pipe.said)
        self.advance_time_and_run(4)
        self.machine.stop.assert_not_called()

    def both_flippers(self, virtual, home):
        code = next(c for c in self.machine.custom_code if isinstance(c, self.stock.Stock))
        code.virtual = virtual
        self.machine.stop = MagicMock()
        self.stock.next_file(self.get_machine_path()).unlink(missing_ok=True)
        for name in ("s_trough_1", "s_trough_2", "s_trough_3"):
            (self.hit_switch_and_run if home else self.release_switch_and_run)(name, 0.01)
        self.pipe.said.clear()
        self.hit_switch_and_run("s_flipper_left", 0.2)
        self.hit_switch_and_run("s_flipper_right", 3.5)
        self.warned = ("hold", 2000) in self.pipe.said
        return self.machine.stop.called

    def test_both_flippers_held_between_games_ask_too(self):
        self.assertTrue(self.both_flippers(virtual=False, home=True))
        self.assertTrue(self.warned)
        self.assertEqual("boot", self.stock.next_file(self.get_machine_path()).read_text())
        self.stock.next_file(self.get_machine_path()).unlink()

    def test_both_flippers_held_during_a_game_do_nothing(self):
        self.assertFalse(self.both_flippers(virtual=False, home=False))
        self.assertFalse(self.warned)

    def test_one_flipper_held_does_nothing(self):
        self.machine.stop = MagicMock()
        next(c for c in self.machine.custom_code if isinstance(c, self.stock.Stock)).virtual = False
        self.hit_switch_and_run("s_flipper_left", 4)
        self.machine.stop.assert_not_called()

    def test_everything_goes_off_when_the_emulator_stops(self):
        hold = self.machine.coils["c_flipper_left_hold"]
        hold.disable = MagicMock()
        self.machine.stop = MagicMock()
        self.pipe.heard.append(("edges", [(5000, 7, True)], 5000))
        self.advance_time_and_run(0.1)
        self.pipe.heard.append(("error", "UcError: it fell over"))
        self.advance_time_and_run(0.1)
        hold.disable.assert_called_once()
        self.machine.stop.assert_called_once()


class TestTheMenuRow(ServiceCase):
    """The new game's service menu is where the original game is started from."""

    def row(self):
        self.green()
        return next(r for r in self.said["rows"] if r[0] == "THE ORIGINAL GAME")

    def test_it_says_so_when_the_makers_file_is_not_here(self):
        from pincore import stock
        with patch.object(stock, "card", lambda *a, **k: None):
            self.assertEqual("NOT ON THIS PC", self.row()[1])

    def test_green_there_offers_the_download_and_says_how_it_went(self):
        from pincore import stock

        def fetch(path, progress=None):
            progress(0.5)
            return True, "IT IS ON THIS PC NOW. CHOOSE THE ORIGINAL GAME AGAIN TO START IT."
        with patch.object(stock, "card", lambda *a, **k: None), patch.object(stock, "fetch", fetch):
            self.go("THE ORIGINAL GAME")
            self.assertIn("DOWNLOAD IT FROM SPOOKY PINBALL NOW? IT IS 335 MB", self.said["text"])
            self.green()
            self.advance_time_and_run(1)
            self.assertIn("ON THIS PC NOW", self.said["text"])

    def test_red_at_the_download_question_downloads_nothing(self):
        from pincore import stock
        fetch = MagicMock()
        with patch.object(stock, "card", lambda *a, **k: None), patch.object(stock, "fetch", fetch):
            self.go("THE ORIGINAL GAME")
            self.red()
            self.advance_time_and_run(1)
        fetch.assert_not_called()

    def test_it_asks_then_closes_this_game_for_the_original(self):
        from pincore import stock
        self.machine.stop = MagicMock()
        stock.choose(self.machine.machine_path, "")
        with patch.object(stock, "card", lambda *a, **k: Path(__file__)):
            self.go("THE ORIGINAL GAME")
            self.assertIn("HOLD THE RED BUTTON", self.said["text"])
            self.machine.stop.assert_not_called()
            self.green()
            self.advance_time_and_run(2)
        self.machine.stop.assert_called_once()
        self.assertEqual("stock", stock.boot_file(self.machine.machine_path).read_text())
        self.assertEqual("stock", stock.next_file(self.machine.machine_path).read_text())
        stock.choose(self.machine.machine_path, "")

    def held(self, *switches):
        from pincore import stock
        self.machine.stop = MagicMock()
        stock.next_file(self.machine.machine_path).unlink(missing_ok=True)
        with patch.object(stock, "card", lambda *a, **k: Path(__file__)):
            for name in switches:
                self.hit_switch_and_run(name, 0.1)
            self.advance_time_and_run(4)
        path = stock.next_file(self.machine.machine_path)
        asked = path.read_text() if path.exists() else None
        path.unlink(missing_ok=True)
        return asked

    def test_both_flippers_held_in_attract_ask_nothing(self):
        self.assertIsNone(self.held("s_flipper_left", "s_flipper_right"))       # they open the game menu
        self.machine.stop.assert_not_called()
        self.assertNotEqual("hold", (self.said or {}).get("kind"))

    def test_the_red_button_held_asks_too(self):
        self.assertEqual("boot", self.held("s_service_red"))

    def test_the_display_counts_down_while_they_are_held(self):
        from pincore import stock
        self.machine.stop = MagicMock()
        with patch.object(stock, "card", lambda *a, **k: Path(__file__)):
            self.hit_switch_and_run("s_service_red", 0.5)
            self.assertIsNone(self.said)                    # a tap says nothing
            self.advance_time_and_run(1)
            self.assertEqual("hold", self.said["kind"])
            self.assertEqual(2000, self.said["ms"])
            self.release_switch_and_run("s_service_red", 0.1)
            self.assertIsNone(self.said)                    # let go: it is gone, and nothing happens
            self.advance_time_and_run(4)
        self.machine.stop.assert_not_called()

    def test_nothing_counts_down_during_a_game(self):
        from pincore import stock
        self.start()
        with patch.object(stock, "card", lambda *a, **k: Path(__file__)):
            self.hit_switch_and_run("s_service_red", 2)
        self.assertNotEqual("hold", (self.said or {}).get("kind"))

    def test_one_flipper_held_asks_nothing(self):
        self.assertIsNone(self.held("s_flipper_left"))
        self.machine.stop.assert_not_called()

    def test_flippers_held_during_a_game_ask_nothing(self):
        self.start()
        self.assertIsNotNone(self.machine.game)
        self.assertIsNone(self.held("s_flipper_left", "s_flipper_right"))

    def test_held_with_no_original_on_the_pc_asks_nothing(self):
        from pincore import stock
        self.machine.stop = MagicMock()
        with patch.object(stock, "card", lambda *a, **k: None):
            self.hit_switch_and_run("s_service_red", 4)
        self.machine.stop.assert_not_called()

    def test_red_at_the_question_changes_nothing(self):
        from pincore import stock
        self.machine.stop = MagicMock()
        stock.choose(self.machine.machine_path, "")
        with patch.object(stock, "card", lambda *a, **k: Path(__file__)):
            self.go("THE ORIGINAL GAME")
            self.red()
            self.advance_time_and_run(2)
        self.machine.stop.assert_not_called()
        self.assertEqual("", stock.boot_file(self.machine.machine_path).read_text())


class TestWhatStartsWhat:
    """tools/run.py: the question first, then whichever game the one that closed asked for."""

    def run(self, tmp_path, argv, asks, card=True):
        import run
        plays = []

        def play(game, out, rest, extra, which):
            plays.append(which)
            if asks:
                (out / "data").mkdir(exist_ok=True)
                (out / "data" / "boot_next").write_text(asks.pop(0))
            return 0
        with patch.object(run, "assemble", lambda game: tmp_path), patch.object(run, "play", play), \
                patch.object(stock_tool, "card", lambda game, out: Path(__file__) if card else None):
            run.main(["jetsons"] + argv)
        return plays

    def test_the_question_comes_first_then_the_game_it_was_answered_with(self, tmp_path):
        assert self.run(tmp_path, [], ["stock"]) == ["boot", "stock"]
        assert self.run(tmp_path, [], ["new"]) == ["boot", ""]

    def test_held_buttons_in_a_game_bring_the_question_back(self, tmp_path):
        assert self.run(tmp_path, [], ["stock", "boot", "new", "boot", "stock"]) == ["boot", "stock", "boot", "", "boot", "stock"]

    def test_a_game_that_cannot_run_goes_to_the_new_one_without_the_question(self, tmp_path):
        assert self.run(tmp_path, ["--stock"], ["new"]) == ["stock", ""]

    def test_no_question_while_the_makers_file_is_not_on_the_pc(self, tmp_path):
        assert self.run(tmp_path, [], [], card=False) == [""]

    def test_straight_into_one_asks_nothing(self, tmp_path):
        assert self.run(tmp_path, ["--stock"], []) == ["stock"]
        assert self.run(tmp_path, ["--new"], []) == [""]

    def test_a_request_left_over_from_last_time_is_forgotten(self, tmp_path):
        (tmp_path / "data").mkdir()
        (tmp_path / "data" / "boot_next").write_text("stock")
        assert self.run(tmp_path, [], [], card=False) == [""]


class TestTheQuestionAtPowerOn(MpfMachineTestCase):
    """MPF under config/boot.yaml: no game, only the question and the buttons that answer it."""

    last = ""

    @staticmethod
    def _load_mc_players(cls):
        """MPF's own test base loads the old Kivy display's players here; we have none."""

    def get_machine_path(self):
        out = assemble("jetsons", ROOT / "build" / "test-jetsons")
        stock_tool.write("jetsons", out)
        return str(out)

    def get_config_file(self):
        return "boot.yaml"

    def get_platform(self):
        return "virtual"

    def setUp(self):
        from mpf.core import custom_code                # noqa: F401
        sys.path.insert(0, self.get_machine_path())
        self.addCleanup(sys.path.remove, self.get_machine_path())
        from pincore import boot, stock, stock_host
        self.stock, self.path = stock, self.get_machine_path()
        self.tidy()
        self.addCleanup(self.tidy)
        stock.boot_file(self.path).write_text(self.last)
        display = MagicMock()
        for patcher in (patch.object(stock_host, "Display", display),):
            patcher.start()
            self.addCleanup(patcher.stop)
        super().setUp()
        self.boot = next(code for code in self.machine.custom_code if isinstance(code, boot.Boot))
        self.told = display.call_args[0][2]             # what the display would call with a key
        self.machine.stop = MagicMock()

    def tidy(self):
        self.stock.choose(self.path, "", now=False)
        self.stock.next_file(self.path).unlink(missing_ok=True)

    def asked(self):
        path = self.stock.next_file(self.path)
        return path.read_text() if path.exists() else None

    def test_no_game_of_mpfs_own_starts(self):
        self.assertIsNone(self.machine.game)
        self.assertEqual((1848, 924), self.boot.frame().size)

    def test_start_plays_the_new_game_once_it_has_been_said_aloud(self):
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(1)
        self.assertEqual("new", self.asked())
        self.machine.stop.assert_not_called()           # the callout is still playing
        self.advance_time_and_run(2)
        self.machine.stop.assert_called_once()

    def played(self):
        return [Path(call[0][0]).name for call in self.boot.display.play.call_args_list]

    def test_each_move_and_each_choice_is_heard(self):
        sounds = Path(self.path) / "sounds"
        for name in ("effects/menu_move_1.ogg", "voice/george_1.ogg"):
            (sounds / name).parent.mkdir(parents=True, exist_ok=True)
            if not (sounds / name).exists():
                (sounds / name).write_bytes(b"")
        self.hit_and_release_switch("s_flipper_right")
        self.hit_and_release_switch("s_flipper_right")
        self.advance_time_and_run(0.1)
        self.assertTrue(all(name.startswith("menu_move_") for name in self.played()) and len(self.played()) == 2)
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(0.1)
        self.assertTrue(self.played()[-1].startswith("george_"))

    def test_left_alone_nothing_is_said(self):
        self.advance_time_and_run(11)
        self.assertEqual([], self.played())

    def test_both_tiles_are_drawn_before_a_button_is_pressed(self):
        self.assertTrue({(0, 10, False), (1, 10, False)} <= set(self.boot.pngs))
        self.assertEqual(b"\x89PNG", self.boot.packed()[:4])

    def test_a_flipper_then_start_plays_the_original(self):
        before = self.boot.frame().tobytes()
        self.hit_and_release_switch("s_flipper_right")
        self.advance_time_and_run(0.1)
        self.assertNotEqual(before, self.boot.frame().tobytes())
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(1)
        self.assertEqual("stock", self.asked())
        self.assertEqual("stock", self.stock.last(self.path))
        if self.boot.display.play.called:               # its callout comes out of the maker's own file
            self.assertTrue(self.played()[-1].startswith("sound_"))

    def test_left_alone_it_starts_the_game_played_last(self):
        self.advance_time_and_run(8)
        self.assertIsNone(self.asked())
        self.advance_time_and_run(3)
        self.assertEqual("new", self.asked())

    def test_a_flipper_starts_the_wait_again(self):
        self.advance_time_and_run(8)
        self.hit_and_release_switch("s_flipper_left")
        self.hit_and_release_switch("s_flipper_left")
        self.advance_time_and_run(8)
        self.assertIsNone(self.asked())

    def test_a_key_on_a_desk_pc_is_its_button(self):
        self.told(("key", "1", True))                   # Start, in gmc.cfg
        self.advance_time_and_run(1)
        self.assertEqual("new", self.asked())


    def test_each_tile_says_who_made_its_game_and_the_new_one_has_its_picture(self):
        (name, by, picture), (theirs, their_by, _) = self.boot.tiles
        self.assertEqual(("", "by BaD Pinball"), (name, by))
        self.assertEqual(("", "by Spooky"), (theirs, their_by))
        self.assertEqual((1024, 512), picture.size)


class TestTheOriginalsPicture:
    """It is read out of the maker's own file on the PC, once, and never comes from this repo."""

    def test_one_frame_of_the_video_named_is_kept(self, tmp_path):
        import zipfile
        sys.path.insert(0, str(ROOT / "core"))
        try:
            from pincore import boot
        finally:
            sys.path.remove(str(ROOT / "core"))
        head = bytearray(512)
        with patch("pinheck_emu.av.p3_video.parse_vid_header",
                   lambda *a: dict(width=128, height=32, bpp=8, subframes=2, max_brightness=15)):
            card = tmp_path / "card.zip"
            with zipfile.ZipFile(card, "w") as z:
                z.writestr("Game/DMD/_DA/ATK.VID", bytes(head) + bytes([3]) * (128 * 64) + bytes([224]) * (128 * 64))
            keep = tmp_path / "kept" / "tile.png"
            picture = boot.from_card(card, "DMD/_DA/ATK.VID", 1, keep)
            assert picture.size == (128, 64) and picture.getpixel((5, 5))[0] > 200 and keep.is_file()
            card.unlink()
            assert boot.from_card(card, "DMD/_DA/ATK.VID", 1, keep).size == (128, 64)      # from the kept one
            dots = boot.dotted(picture, 717, 358)           # 5 pixels a dot, on black
            assert dots.size == (717, 358) and dots.getpixel((0, 0)) == (0, 0, 0)
            left, top = (717 - 640) // 2, (358 - 320) // 2
            assert dots.getpixel((left + 2, top + 2))[0] > 200 and dots.getpixel((left, top))[0] < 80

    def test_no_file_no_picture_and_the_question_is_still_drawn(self, tmp_path):
        sys.path.insert(0, str(ROOT / "core"))
        try:
            from pincore import boot
        finally:
            sys.path.remove(str(ROOT / "core"))
        assert boot.from_card(tmp_path / "none.zip", "DMD/X.VID", 0, tmp_path / "tile.png") is None
        tiles = [("", "by BaD Pinball", None), ("", "by Spooky", None)]
        assert boot.draw((924, 462), tiles, 1, ["A", "B"]).size == (924, 462)


class TestTheQuestionRemembers(TestTheQuestionAtPowerOn):
    last = "stock"

    def test_left_alone_it_starts_the_game_played_last(self):
        self.advance_time_and_run(11)
        self.assertEqual("stock", self.asked())

    test_start_plays_the_new_game_once_it_has_been_said_aloud = test_a_flipper_then_start_plays_the_original = None
    test_each_move_and_each_choice_is_heard = test_left_alone_nothing_is_said = test_both_tiles_are_drawn_before_a_button_is_pressed = None
    test_a_key_on_a_desk_pc_is_its_button = test_a_flipper_starts_the_wait_again = test_no_game_of_mpfs_own_starts = None
    test_each_tile_says_who_made_its_game_and_the_new_one_has_its_picture = None


class TestTheDevSession:
    """tools/dev.py changes games as the machine does: it starts whichever one the last asked for."""

    def run(self, tmp_path, asks, card=True):
        import dev
        (tmp_path / "config").mkdir()
        started = []

        class Proc:
            def __init__(self, cmd, **kwargs):
                self.cmd, self.code = [str(c) for c in cmd], None
                self.game = "mpf" in self.cmd
                if self.game:
                    started.append(self.cmd[self.cmd.index("-c") + 1])

            def poll(self):
                if self.game and self.code is None:             # the game closes at once, asking for the next
                    if asks:
                        (tmp_path / "data").mkdir(exist_ok=True)
                        (tmp_path / "data" / "boot_next").write_text(asks.pop(0))
                    self.code = 0
                return self.code

            def terminate(self):
                self.code = 1

            def wait(self, timeout=None):
                return self.code

        with patch.object(dev.subprocess, "Popen", Proc), patch.object(dev, "assemble", lambda *a: tmp_path), \
                patch.object(dev, "bring_in", lambda p: None), patch.object(dev, "godot", lambda: "godot"), \
                patch.object(dev, "free", lambda port: True), patch.object(dev, "app_window", lambda url: True), \
                patch.object(dev.time, "sleep", lambda s: None), patch.object(stock_tool, "write", lambda *a: None), \
                patch.object(stock_tool, "card", lambda game, out: Path(__file__) if card else None), \
                patch.object(Path, "is_dir", lambda self: True), \
                patch.object(dev, "open", lambda *a, **k: None, create=True):     # no log of a real session is touched
            dev.main(["jetsons", "--no-display"])
        return started

    def test_the_original_asked_for_from_the_menu_starts(self, tmp_path):
        assert self.run(tmp_path, ["stock"]) == ["config,playfield_view", "stock,stock_view"]
        assert "port: 5052" in (tmp_path / "config" / "stock_view.yaml").read_text()

    def test_the_question_and_back_to_the_new_game(self, tmp_path):
        assert self.run(tmp_path, ["stock", "boot", "new"]) == ["config,playfield_view", "stock,stock_view", "boot,stock_view", "config,playfield_view"]

    def test_no_question_without_the_makers_file(self, tmp_path):
        assert self.run(tmp_path, ["boot"], card=False) == ["config,playfield_view", "config,playfield_view"]

    def test_a_game_that_just_closes_ends_the_session(self, tmp_path):
        assert self.run(tmp_path, []) == ["config,playfield_view"]


def test_every_coil_the_original_holds_may_be_held_on_the_boards():
    held = load(ROOT / "machines" / "jetsons" / "stock.yaml")["hold"]
    coils = load(ROOT / "machines" / "jetsons" / "config" / "wiring_fast.yaml")["coils"]
    assert [name for name in held if not coils[name].get("allow_enable")] == []
