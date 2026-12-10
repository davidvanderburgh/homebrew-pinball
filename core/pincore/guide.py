"""Between games: what the attract screens say about the game, and music that is not always on.

    listen(picker)      called once by the game's base mode

THE GUIDE. The machine value `pincore_guide` (JSON) says what the game's own settings say, so the attract
slides never drift from the rules:
    episodes     [[WHO, [TITLE, TITLE]], ...]
    wizards      [[TITLE, HOW IT STARTS], ...]
    worth        [[WHAT, WHAT IT GIVES], ...]     the multiplier targets, the supers, the double rip

ATTRACT MUSIC. The operator setting `attract_music`: 0 off, 1 now and then (default), 2 always.
Now and then is PLAY seconds of music as attract begins and again every REST seconds. This posts
attract_music_on and attract_music_off; the game's attract config turns those into its music starting and stopping.
"""
import json

PLAY, REST = 45, 300


def _wizard_how(picker, wizard):
    locks, after = wizard.get("locks"), wizard.get("after")
    if locks:
        return "%d LOCKS AT THE %s, THEN THE %s" % (int(locks.get("need", 3)), locks["shot"].upper(), locks["start"].upper())
    if isinstance(after, (list, tuple)):
        how = "PLAY BOTH ABOVE" if len(after) == 2 else "PLAY " + " AND ".join(picker._title(mode) for mode in after)
    elif after == "all":
        how = "WIN EVERY EPISODE"
    else:
        how = "LIGHT %d CHARACTERS" % after
    return how + (", THEN THE %s" % wizard["start"].upper() if wizard.get("start") else "")


def _publish(picker):
    settings = picker.settings
    worth = []
    multi = settings.get("multiplier")
    if multi:
        step, count = int(multi.get("step", 10)), len(multi.get("events", []))
        worth.append(["EACH GEORGE TARGET", "THE EPISODE PAYS +%.1fX, UP TO %.1fX" % (step / 100.0, 1 + step * count / 100.0)])
    supers = settings.get("supers") or {}
    for entry in supers.get("list", []):
        worth.append(["%d %s" % (entry["need"], entry.get("things", entry["name"])),
                      "%s: %dX FOR %d SECONDS" % (entry["name"], supers.get("times", 10), supers.get("seconds", 30))])
    for entry in supers.get("together", []):
        worth.append(["BOTH SPINNERS AT ONCE", "%s: %dX A TURN" % (entry["name"], entry.get("times", 3))])
    guide = {"episodes": [[entry["who"].upper(), [picker._title(mode) for mode in entry["modes"]]] for entry in picker.episodes],
             "wizards": [[picker._title(w["mode"]), _wizard_how(picker, w)] for w in picker.wizards],
             "worth": worth}
    picker.machine.variables.set_machine_var("pincore_guide", json.dumps(guide))


def listen(picker):
    machine = picker.machine
    if getattr(machine, "_pincore_guide_listening", False):
        return
    machine._pincore_guide_listening = True
    machine.events.add_handler("reset_complete", lambda **kwargs: _publish(picker))

    def choice():
        try:
            return int(machine.settings.get_setting_value("attract_music"))
        except Exception:               # noqa: a game without the setting has its music always
            return 2

    def on(**kwargs):
        machine.events.post("attract_music_on")
        if choice() == 1:
            machine.delay.reset(name="pincore_attract_music", ms=PLAY * 1000, callback=off)

    def off(**kwargs):
        machine.events.post("attract_music_off")
        machine.delay.reset(name="pincore_attract_music", ms=REST * 1000, callback=on)

    def started(**kwargs):
        machine.delay.remove("pincore_attract_music")
        if choice() != 0:
            on()

    def stopped(**kwargs):
        machine.delay.remove("pincore_attract_music")
        machine.events.post("attract_music_off")          # a game or the service menu: its music does not carry on

    machine.events.add_handler("mode_attract_started", started)
    machine.events.add_handler("mode_attract_stopped", stopped)
