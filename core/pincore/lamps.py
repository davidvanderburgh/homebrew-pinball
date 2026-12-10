"""Light effects made in code, so their colour can be an episode's own.

    flash(machine, "insert", "ff6b5a", times=3)     every lamp tagged insert, three times
    flash(machine, ["l_ramp_arrow"], "white")       named lamps

A flash sits on top of whatever the lamps were showing and comes off again.
"""
KEY = "pincore_flash"


def shade(color, level, toward="000000"):
    """A hex colour moved toward another: shade("ff6b5a", 0.12) is that red at 12%, on black."""
    a, b = (tuple(int(c[n:n + 2], 16) for n in (0, 2, 4)) for c in (color, toward))
    return "%02x%02x%02x" % tuple(round(b[n] + (a[n] - b[n]) * level) for n in range(3))


def _lamps(machine, which):
    if isinstance(which, str):
        return list(machine.lights.items_tagged(which))
    return [machine.lights[name] for name in which if name in machine.lights]


def flash(machine, which, color="white", times=2, ms=110):
    """Flash lamps `times` times in `color`, `ms` on and `ms` off."""
    lamps = _lamps(machine, which)
    if not lamps:
        return
    serial = getattr(machine, "_pincore_flash_serial", 0) + 1
    machine._pincore_flash_serial = serial

    def step(left, on):
        if machine._pincore_flash_serial != serial:        # a newer flash took over
            return
        for lamp in lamps:
            if on:
                lamp.color(color, key=KEY, priority=10000)
            else:
                lamp.remove_from_stack_by_key(KEY)
        if on:
            machine.delay.add(ms=ms, callback=step, left=left, on=False)
        elif left > 1:
            machine.delay.add(ms=ms, callback=step, left=left - 1, on=True)

    for lamp in _lamps(machine, "insert"):                 # clear any flash still up
        lamp.remove_from_stack_by_key(KEY)
    step(times, True)
