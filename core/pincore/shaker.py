"""The shaker motor: a rumble for a moment worth feeling.

A game has its shaker under `shakers:` when it is on a shaker controller board (its
`default_power` is how hard it shakes), or gives a shaker on a coil driver the tag `shaker` (and
`allow_enable`, with a hold power). Anything may then call

    shake(machine, 0.6)

or post the event `shake` with `seconds`, and the motor runs that long. A
longer shake asked for while one is running wins; a shorter one is ignored.
The operator setting "Shaker motor" turns it off. With no shaker coil, or the
setting off, nothing happens.
"""

_DELAY = "pincore_shaker"
LONGEST = 3.0            # seconds: no single call may run the motor longer


def enabled(machine):
    try:
        return int(machine.settings.get_setting_value("shaker")) != 0
    except Exception:    # no such setting in this machine: the shaker is not turned off
        return True


def _boards(machine):
    """The shakers on a shaker controller board."""
    return list(getattr(machine, "shakers", {}).values())


def shake(machine, seconds=0.4):
    """Run the shaker for `seconds`."""
    coils, boards = machine.coils.items_tagged("shaker"), _boards(machine)
    if not (coils or boards) or not enabled(machine):
        return
    seconds = max(0.05, min(float(seconds), LONGEST))
    until = machine.clock.get_time() + seconds
    if getattr(machine, "_pincore_shake_until", 0) >= until:
        return
    machine._pincore_shake_until = until
    for coil in coils:
        coil.enable()
    for shaker in boards:
        shaker.pulse(seconds)
    machine.events.post("shaker_on", seconds=seconds)
    machine.delay.reset(name=_DELAY, ms=int(seconds * 1000), callback=_stop, machine=machine)


def _stop(machine):
    machine._pincore_shake_until = 0
    for coil in machine.coils.items_tagged("shaker"):
        coil.disable()
    for shaker in _boards(machine):
        shaker.stop()


def listen(machine):
    """Have the event `shake` (with `seconds`) run the shaker. Called once by a game's first mode."""
    if getattr(machine, "_pincore_shake_listening", False):
        return
    machine._pincore_shake_listening = True
    machine.events.add_handler("shake", lambda seconds=0.4, **kwargs: shake(machine, seconds))
    machine.events.add_handler("ball_ending", lambda **kwargs: _stop(machine))
