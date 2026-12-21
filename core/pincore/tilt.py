"""Tilt: what the player hears and sees. MPF's own tilt mode does the counting and ends the ball.

    listen(machine)     called once by a game's base mode

A warning: the sound group `warn`, and every lamp drops low for a moment, the general lighting too, so the
whole machine flinches. A tilt: the sound group `tilt`, and the lamps go out until the ball is over.
Player values, for the display: MPF keeps tilt_warnings; `tilted` is 1 from the tilt until that ball is over
(the last ball has no next one, and what follows it, a record's initials, must not sit under TILT).
"""
from pincore.voice import fx

KEY = "pincore_tilt"
DUCK = 1400            # ms the lamps stay low after a warning
TAGS = ("insert", "gi", "flasher", "cabinet")


def _lamps(machine):
    seen = {}
    for tag in TAGS:
        for lamp in machine.lights.items_tagged(tag):
            seen[lamp.name] = lamp
    return list(seen.values())


def _dark(machine, level):
    for lamp in _lamps(machine):
        lamp.color(level if "gi" in lamp.tags else "000000", key=KEY, priority=30000)


def _light(machine, **kwargs):
    for lamp in _lamps(machine):
        lamp.remove_from_stack_by_key(KEY)


def listen(machine):
    if getattr(machine, "_pincore_tilt_listening", False):
        return
    machine._pincore_tilt_listening = True
    state = {"tilted": False}

    def warning(**kwargs):
        if state["tilted"]:
            return
        fx(machine, "warn")
        _dark(machine, "2a2118")                         # the general lighting drops to a glimmer, the inserts go out
        machine.delay.reset(name="pincore_tilt_duck", ms=DUCK, callback=lambda: None if state["tilted"] else _light(machine))

    def tilt(**kwargs):
        state["tilted"] = True
        fx(machine, "tilt")
        _dark(machine, "000000")
        if machine.game and machine.game.player:
            machine.game.player["tilted"] = 1

    def clear(**kwargs):
        state["tilted"] = False
        _light(machine)
        if machine.game and machine.game.player:
            machine.game.player["tilted"] = 0

    def ball_started(**kwargs):
        clear()

    machine.events.add_handler("tilt_warning", warning)
    machine.events.add_handler("tilt", tilt)
    machine.events.add_handler("tilt_clear", clear)
    machine.events.add_handler("game_ended", clear)
    machine.events.add_handler("service_mode_entered", clear)       # the service menu ends a game without game_ended
    machine.events.add_handler("ball_started", ball_started)
