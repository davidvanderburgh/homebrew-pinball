"""When the clocks stand still: a ball waiting to be launched, or one caught in the pop bumpers.

    held(machine)       True while timers should not count down

A game says where with switch tags (config, devices):
    timer_hold      no clock runs while this switch is closed (the shooter lane)
    timer_grace     no clock runs for GRACE seconds after each hit on it (the pop bumpers)

The stage clock of an episode (pincore.staged) and the supers' clocks (pincore.supers) ask before each second.
"""
GRACE = 2.0


def held(machine):
    if not getattr(machine, "_pincore_hold_listening", False):
        machine._pincore_hold_listening = True
        machine._pincore_grace_at = -99.0

        def hit(**kwargs):
            machine._pincore_grace_at = machine.clock.get_time()
        machine.events.add_handler("sw_timer_grace", hit)
    if machine.clock.get_time() - machine._pincore_grace_at < GRACE:
        return True
    return any(machine.switch_controller.is_active(switch) for switch in machine.switches.items_tagged("timer_hold"))
