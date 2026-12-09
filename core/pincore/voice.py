"""Varied sounds: ask for a group and get a different one of it each time.

A game's sounds.yaml names its sounds; names ending _1, _2 ... are a group
("hit_1" ... "hit_8" are the group "hit"). Posting play_<name> plays a sound
(tools/media/sounds.py writes the config for that), and here

    say(machine, "george")      a callout: one of the group, never the one just played;
                                a passing remark waits for quiet, one that must be heard
                                queues behind whatever is playing, and none is cut off
    fx(machine, "hit")          an effect: one of the group, straight away

go through each group like a shuffled deck, so nothing repeats until all of it
has played. From config, post the events `say` or `fx` with `group`.
With no such group, nothing happens.
"""
import os
import re

from pincore.dice import dice

GAP = 2.5            # seconds a callout is left alone before another may start


def _groups(machine):
    found = getattr(machine, "_pincore_sound_groups", None)
    if found is None:
        found = {}
        path = os.path.join(machine.machine_path, "sounds.yaml")
        if os.path.exists(path):
            from ruamel.yaml import YAML
            for entries in (YAML(typ="safe").load(open(path, encoding="utf-8").read()) or {}).values():
                for name in entries or {}:
                    match = re.match(r"(.+)_\d+$", name)
                    found.setdefault(match.group(1) if match else name, []).append(name)
        machine._pincore_sound_groups = found
        machine._pincore_sound_decks = {}
        machine._pincore_sound_last = {}
        machine._pincore_said_at = -99.0
        machine._pincore_sound_lengths = {}
        index = os.path.join(machine.machine_path, "sounds_index.yaml")
        if os.path.exists(index):
            from ruamel.yaml import YAML
            machine._pincore_sound_lengths = YAML(typ="safe").load(open(index, encoding="utf-8").read()) or {}
    return found


def _draw(machine, group):
    names = _groups(machine).get(group)
    if not names:
        return None
    deck = machine._pincore_sound_decks.setdefault(group, [])
    if not deck:
        deck.extend(names)
        dice(machine).shuffle(deck)
        if len(deck) > 1 and deck[-1] == machine._pincore_sound_last.get(group):
            deck[0], deck[-1] = deck[-1], deck[0]           # never the same one twice running
    name = deck.pop()
    machine._pincore_sound_last[group] = name
    machine.events.post("play_" + name)
    return name


def say(machine, group, gap=GAP, must=False):
    """A callout from `group`.

    Callouts play one after another, each in full. A passing remark (the default) is skipped if one is
    still playing or ended less than `gap` seconds ago; one that `must` be heard waits its turn instead.
    """
    _groups(machine)
    now = machine.clock.get_time()
    free_at = machine._pincore_said_at            # when the last callout asked for will have finished
    if not must and now < free_at + gap:
        return None
    name = _draw(machine, group)
    if name:
        machine._pincore_said_at = max(now, free_at) + machine._pincore_sound_lengths.get(name, 2.0)
    return name

def fx(machine, group):
    """An effect from `group`, now."""
    return _draw(machine, group)


def listen(machine):
    """Have the events `say` and `fx` (with `group`) do the same. Called once by a game's first mode."""
    if getattr(machine, "_pincore_voice_listening", False):
        return
    machine._pincore_voice_listening = True
    machine.events.add_handler("say", lambda group="", gap=GAP, must=False, **kwargs: say(machine, group, float(gap), bool(must)))
    machine.events.add_handler("fx", lambda group="", **kwargs: fx(machine, group))
