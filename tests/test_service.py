"""The service menu: the buttons inside the coin door reach settings, audits, tests, the network and the PC."""
import json
import os
from unittest.mock import MagicMock, patch

from test_jetsons_boot import JetsonsCase


def core():
    """The game's own copy of the core code: importable once the machine is up."""
    from pincore import service, system
    return service, system


class ServiceCase(JetsonsCase):

    def setUp(self):
        os.environ["PINBALL_FAKE_SYSTEM"] = "1"
        self.addCleanup(os.environ.pop, "PINBALL_FAKE_SYSTEM", None)
        super().setUp()
        self.home()

    @property
    def menu(self):
        return next(code for code in self.machine.custom_code if isinstance(code, core()[0].Service))

    @property
    def said(self):
        text = self.machine.variables.get_machine_var("pincore_service")
        return json.loads(text) if text else None

    def press(self, switch, times=1):
        for _ in range(times):
            self.hit_and_release_switch(switch)
            self.advance_time_and_run(0.1)

    def green(self, times=1):
        self.press("s_service_green", times)

    def red(self, times=1):
        self.press("s_service_red", times)

    def right(self, times=1):
        self.press("s_flipper_right", times)

    def left(self, times=1):
        self.press("s_flipper_left", times)

    def go(self, row):
        """Open the menu and choose the row of its first screen with this label."""
        self.green()
        labels = [r[0] for r in self.said["rows"]]
        self.right(labels.index(row))
        self.green()


class TestOpeningAndLeaving(ServiceCase):

    def test_nothing_is_shown_until_a_button_asks(self):
        self.assertIsNone(self.said)
        self.assertModeRunning("attract")

    def test_the_open_door_says_which_button_opens_the_menu(self):
        self.hit_switch_and_run("s_door_open", 1)
        self.assertEqual("door", self.said["kind"])
        self.assertModeRunning("attract")
        self.release_switch_and_run("s_door_open", 1)
        self.assertIsNone(self.said)

    def test_green_opens_the_menu_and_stops_attract(self):
        self.mock_event("pincore_service_on")
        self.green()
        self.assertEqual("SERVICE MENU", self.said["title"])
        self.assertEqual(0, self.said["at"])
        self.assertModeNotRunning("attract")
        self.assertEventCalled("pincore_service_on")

    def test_red_on_the_first_screen_leaves_and_attract_returns(self):
        self.green()
        self.red()
        self.advance_time_and_run(5)
        self.assertIsNone(self.said)
        self.assertModeRunning("attract")

    def test_a_game_starts_after_the_menu_is_left(self):
        self.green()
        self.red()
        self.advance_time_and_run(5)
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(5)
        self.assertModeRunning("game")

    def test_a_game_starts_after_the_menu_ended_one(self):
        self.start()
        self.green()
        self.red()
        self.advance_time_and_run(5)
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(5)
        self.assertModeRunning("game")

    def test_a_game_starts_after_the_menu_ended_one_with_a_ball_in_play(self):
        self.start()
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.green()
        self.red()
        self.advance_time_and_run(5)
        self.hit_and_release_switch("s_start")
        self.advance_time_and_run(5)
        self.assertModeRunning("game")

    def test_opening_it_ends_a_game_in_progress(self):
        self.start()
        self.assertModeRunning("game")
        self.green()
        self.assertModeNotRunning("game")
        self.assertEqual("SERVICE MENU", self.said["title"])

    def test_the_flippers_move_and_wrap(self):
        self.green()
        self.right(2)
        self.assertEqual(2, self.said["at"])
        self.left(3)
        self.assertEqual(len(self.said["rows"]) - 1, self.said["at"])

    def test_a_held_flipper_repeats(self):
        self.green()
        self.hit_switch_and_run("s_flipper_right", 0.65)      # one move, then a repeat every 90 ms after 420
        self.release_switch_and_run("s_flipper_right", 0.1)
        self.assertIn(self.said["at"], (3, 4, 5))

    def test_start_does_not_start_a_game_from_the_menu(self):
        self.green()
        self.right(6)                                   # LEAVE THE MENU is last; stay off it
        self.left(3)
        self.press("s_start")
        self.assertIsNone(self.machine.game)


class TestVolumeAndSettings(ServiceCase):

    def test_the_flippers_set_the_volume_and_it_is_kept(self):
        self.go("VOLUME")
        self.assertEqual("level", self.said["kind"])
        before = self.said["level"]
        self.right(2)
        self.assertEqual(before + 10, self.said["level"])
        self.assertAlmostEqual((before + 10) / 100.0, self.machine.variables.get_machine_var("master_volume"))
        self.left(40)
        self.assertEqual(0, self.said["level"])

    def test_a_setting_changes_only_when_green_keeps_it(self):
        self.go("GAME SETTINGS")
        self.assertIn(["SHAKER MOTOR", "ON"], self.said["rows"])
        at = self.said["rows"].index(["SHAKER MOTOR", "ON"])
        self.right(at)
        self.green()
        self.assertEqual(1, self.said["edit"])
        self.right()
        self.assertEqual("OFF", self.said["rows"][at][1])
        self.red()                                      # leaves it as it was
        self.assertEqual(1, self.machine.settings.get_setting_value("shaker"))
        self.green()
        self.right()
        self.green()                                    # keeps it
        self.assertEqual(0, self.machine.settings.get_setting_value("shaker"))
        self.assertEqual(0, self.said["edit"])


class TestScreenSize(ServiceCase):

    def fit(self):
        return self.machine.variables.get_machine_var("screen_fit")

    def test_it_starts_at_the_size_the_game_came_with(self):
        self.go("SCREEN SIZE")
        self.assertEqual([["WIDTH", "1848"], ["HEIGHT", "924"], ["LEFT AND RIGHT", "36"], ["UP AND DOWN", "78"]], self.said["rows"][:4])
        self.assertEqual(1, self.said["frame"])

    def test_the_width_changes_about_the_middle_and_is_kept(self):
        self.go("SCREEN SIZE")
        self.green()
        self.left(2)
        self.green()
        self.assertEqual("40,78,1840,924", self.fit())
        self.assertEqual(0, self.said["edit"])

    def test_red_leaves_it_as_it_was(self):
        self.go("SCREEN SIZE")
        self.right()
        self.green()
        self.right(3)
        self.assertEqual("36,72,1848,936", self.fit())
        self.red()
        self.assertEqual("36,78,1848,924", self.fit())
        self.assertEqual("SCREEN SIZE", self.said["title"])

    def test_the_picture_stays_on_the_monitor(self):
        self.go("SCREEN SIZE")
        self.right(2)
        self.green()
        self.left(30)
        self.assertEqual("0,78,1848,924", self.fit())

    def test_the_last_row_puts_it_back(self):
        self.go("SCREEN SIZE")
        self.green()
        self.left()
        self.green()
        self.right(4)
        self.green()
        self.assertEqual("", self.fit())
        self.assertEqual(["WIDTH", "1848"], self.said["rows"][0])


class TestTests(ServiceCase):

    def open_test(self, row):
        self.go("TESTS")
        self.right([r[0] for r in self.said["rows"]].index(row))
        self.green()

    def test_the_switch_test_shows_what_is_pressed(self):
        self.open_test("SWITCHES")
        self.assertIn("TROUGH 2", self.said["active"])
        self.hit_switch_and_run("s_ramp", 0.1)
        self.assertEqual(["RAMP MADE", 1], self.said["recent"][0])
        self.assertIn("RAMP MADE", self.said["active"])
        self.release_switch_and_run("s_ramp", 0.1)
        self.assertEqual(["RAMP MADE", 0], self.said["recent"][0])
        self.green()                                    # only red leaves this screen
        self.assertEqual("SWITCH TEST", self.said["title"])
        self.red()
        self.assertEqual("TESTS", self.said["title"])

    def test_the_coil_test_fires_the_chosen_coil_once_a_press(self):
        self.open_test("COILS")
        labels = [r[0] for r in self.said["rows"]]
        knocker = self.machine.coils["c_knocker"]
        knocker.pulse = MagicMock()
        self.right(labels.index("KNOCKER"))
        self.assertEqual(0, knocker.pulse.call_count)   # moving to it fires nothing
        self.green()
        self.assertEqual(1, knocker.pulse.call_count)
        self.assertEqual("FIRED: KNOCKER", self.said["note"])

    def test_the_light_test_lights_one_or_all_and_puts_them_back(self):
        self.open_test("LIGHTS")
        george = self.machine.lights["l_george"]
        self.advance_time_and_run(0.1)
        self.assertLightColor("l_george", "ffffff")     # ALL LIGHTS first
        self.green()
        self.advance_time_and_run(0.1)
        self.assertEqual("RED", self.said["note"])
        self.assertLightColor("l_george", "ff0000")
        labels = [r[0] for r in self.said["rows"]]
        self.right(labels.index("JANE"))
        self.advance_time_and_run(0.1)
        self.assertLightColor("l_jane", "ff0000")
        self.assertLightColor("l_george", "000000")
        self.red()
        self.advance_time_and_run(0.1)
        self.assertFalse(any(entry.key == "pincore_service" for entry in george.stack))


class TestAudits(ServiceCase):

    def test_a_played_game_is_counted(self):
        self.start()
        self.hit_and_release_switch("s_launch")
        self.advance_time_and_run(5)
        self.hit_and_release_switch("s_ramp")
        self.advance_time_and_run(1)
        self.go("AUDITS")
        self.assertEqual("AUDITS", self.said["title"])
        self.right([r[0] for r in self.said["rows"]].index("SWITCHES"))
        self.green()
        counts = dict(self.said["rows"])
        self.assertEqual("1", counts["RAMP MADE"])


class TestNetworkAndSystem(ServiceCase):

    def wifi(self):
        self.go("NETWORK")
        self.assertIn(["ADDRESS", "192.168.1.62"], self.said["rows"])
        self.right(2)
        self.green()
        self.assertEqual("JOIN A WI-FI NETWORK", self.said["title"])

    def type(self, word):
        CHARS = core()[0].CHARS
        at = 0
        for char in word:
            want = CHARS.index(char)
            step = (want - at) % len(CHARS)
            if step <= len(CHARS) // 2:
                self.right(step)
            else:
                self.left(len(CHARS) - step)
            at = want
            self.green()

    def test_an_open_network_is_joined_at_once(self):
        self.wifi()
        self.right()
        self.assertEqual("Spacely Sprockets Guest", self.said["rows"][self.said["at"]][0])
        with patch.object(core()[1], "wifi_join", wraps=core()[1].wifi_join) as join:
            self.green()
        join.assert_called_once_with("Spacely Sprockets Guest", "")
        self.assertEqual("JOINED SPACELY SPROCKETS GUEST", self.said["text"])
        self.green()
        self.assertEqual("NETWORK", self.said["title"])

    def test_a_password_is_typed_with_the_flippers(self):
        self.wifi()
        self.green()
        self.assertEqual("entry", self.said["kind"])
        self.type("Rosie7!")
        self.assertEqual("Rosie7!", self.said["text"])
        self.red()
        self.assertEqual("Rosie7", self.said["text"])
        with patch.object(core()[1], "wifi_join", wraps=core()[1].wifi_join) as join:
            self.press("s_start")
        join.assert_called_once_with("Orbit City", "Rosie7")
        self.assertEqual("JOINED ORBIT CITY", self.said["text"])

    def test_a_wrong_password_says_so_and_stays_on_the_list(self):
        self.wifi()
        self.green()
        self.type("wrong")
        self.press("s_start")
        self.assertEqual("THE PASSWORD WAS NOT ACCEPTED", self.said["text"])
        self.green()
        self.assertEqual("JOIN A WI-FI NETWORK", self.said["title"])

    def test_shutting_down_asks_first(self):
        self.go("SYSTEM")
        self.right([r[0] for r in self.said["rows"]].index("SHUT DOWN THE PC"))
        with patch.object(core()[1], "power") as power:
            self.green()
            self.assertEqual("GREEN: YES  -  RED: NO", self.said["help"])
            self.red()
            self.advance_time_and_run(3)
            power.assert_not_called()
            self.green()
            self.green()
            self.advance_time_and_run(3)
            power.assert_called_once_with("off")


class TestInstallFromAStick(ServiceCase):

    def test_the_row_is_not_there_on_a_pc_started_from_its_own_drive(self):
        self.go("SYSTEM")
        self.assertNotIn("INSTALL ON THIS PC'S OWN DRIVE", [r[0] for r in self.said["rows"]])

    def test_started_from_a_stick_it_asks_then_copies(self):
        os.environ["PINBALL_FAKE_STICK"] = "1"
        self.addCleanup(os.environ.pop, "PINBALL_FAKE_STICK", None)
        self.go("SYSTEM")
        self.assertEqual("INSTALL ON THIS PC'S OWN DRIVE", self.said["rows"][0][0])
        with patch.object(core()[1], "install", wraps=core()[1].install) as install:
            self.green()
            self.assertIn("THIS ERASES /dev/nvme0n1 476.9G", self.said["text"])
            self.red()
            install.assert_not_called()
            self.green()
            self.green()
            install.assert_called_once()
        self.assertIn("PULL THE USB STICK OUT", self.said["text"])


class TestNmcli(ServiceCase):

    def test_a_colon_inside_a_network_name_is_kept(self):
        self.assertEqual(["My:Net", "70", "WPA2"], core()[1]._fields("My\\:Net:70:WPA2"))

    def test_the_scan_keeps_the_strongest_of_a_repeated_name(self):
        out = "Home:40:WPA2\nHome:75:WPA2\n:30:\nCafe:55:\n"
        os.environ.pop("PINBALL_FAKE_SYSTEM")
        with patch.object(core()[1], "_run", return_value=(0, out)):
            self.assertEqual([("Home", 75, True), ("Cafe", 55, False)], core()[1].wifi_scan())


def card(now, *profiles, routes=()):
    return {"id": 40, "info": {"props": {"media.class": "Audio/Device"}, "params": {
        "Profile": [{"name": now}], "Route": list(routes),
        "EnumProfile": [{"index": i, "name": name, "available": ready, "priority": priority}
                        for i, (name, ready, priority) in enumerate(profiles)]}}}


def sink(number, name, device):
    return {"id": number, "info": {"props": {"media.class": "Audio/Sink", "node.name": name, "device.id": 40,
                                             "card.profile.device": device}}}


ANALOG = ("output:analog-stereo+input:analog-stereo", "unknown", 6565)
HDMI = ("output:hdmi-stereo", "yes", 5900)
HDMI_2 = ("output:hdmi-stereo-extra1", "no", 5700)


class TestSoundOut(ServiceCase):

    def test_automatic_moves_to_hdmi_when_the_screen_takes_sound(self):
        system = core()[1]
        dump = [card(ANALOG[0], ("off", "yes", 0), ANALOG, HDMI, HDMI_2)]
        self.assertEqual([(40, 2, "output:hdmi-stereo")], system.sound_profiles(dump, "auto"))

    def test_automatic_leaves_the_jack_when_no_screen_takes_sound(self):
        system = core()[1]
        dump = [card(ANALOG[0], ANALOG, ("output:hdmi-stereo", "no", 5900))]
        self.assertEqual([], system.sound_profiles(dump, "auto"))
        self.assertEqual([(40, 1, "output:hdmi-stereo")], system.sound_profiles(dump, "hdmi"))

    def test_the_jack_can_be_chosen_back(self):
        system = core()[1]
        dump = [card(HDMI[0], ANALOG, HDMI)]
        self.assertEqual([], system.sound_profiles(dump, "auto"))
        self.assertEqual([(40, 0, ANALOG[0])], system.sound_profiles(dump, "jack"))

    def test_a_card_with_every_output_at_once_keeps_its_profile_and_gets_the_hdmi_output(self):
        system = core()[1]
        routes = [{"device": 3, "direction": "Output", "available": "yes"}, {"device": 1, "direction": "Output", "available": "unknown"}]
        dump = [card("HiFi", ("HiFi", "yes", 8000), routes=routes),
                sink(51, "alsa_output.pci.HiFi__Speaker__sink", 1), sink(52, "alsa_output.pci.HiFi__HDMI1__sink", 3)]
        self.assertEqual([], system.sound_profiles(dump, "hdmi"))
        self.assertEqual(52, system.sound_sink(dump, "auto")[0])
        self.assertEqual(51, system.sound_sink(dump, "jack")[0])

    def test_the_pc_keeps_its_own_choice_with_no_hdmi_output(self):
        system = core()[1]
        self.assertIsNone(system.sound_sink([card(ANALOG[0], ANALOG), sink(51, "alsa_output.pci.analog-stereo", 1)], "auto"))

    def test_the_menu_row_steps_through_the_choices_and_keeps_one(self):
        self.go("SYSTEM")
        row = [r[0] for r in self.said["rows"]].index("SOUND OUT")
        self.right(row)
        self.assertEqual("AUTOMATIC", self.said["rows"][row][1])
        self.green()
        self.assertEqual("HDMI", self.said["rows"][row][1])
        self.assertEqual("hdmi", self.machine.variables.get_machine_var("sound_out"))
        self.green(2)
        self.assertEqual("AUTOMATIC", self.said["rows"][row][1])
