"""Varied sounds: ask for a group and get a different one of it each time.

A game's sounds.yaml names its sounds; names ending _1, _2 ... are a group
("hit_1" ... "hit_8" are the group "hit"). Posting play_<name> plays a sound
(tools/media/sounds.py writes the config for that), and here

    say(machine, "george")      a callout: one of the group, never the one just played;
                                a passing remark waits for quiet, one that must be heard
                                queues behind whatever is playing, and none is cut off
    fx(machine, "hit")          an effect: one of the group, straight away
    climb(machine, "spin")      the group in order, one step up each time and staying on the top one,
                                starting again at the bottom after a second's rest: a spinner rip.
                                With two spinners feeding it at once it adds a second group on top

go through each group like a shuffled deck, so nothing repeats until all of it
has played. From config, post the events `say`, `fx` or `climb` with `group`.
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
    """An effect from `group`, now. While a player's alt_fx is 1 (a mystery award), from `group`_alt if the game has one."""
    player = machine.game.player if machine.game else None
    if player and player["alt_fx"] == 1 and (group + "_alt") in _groups(machine):
        group += "_alt"
    return _draw(machine, group)


TOGETHER = 0.35      # seconds: two parts of a climb count as going at once if each sounded this recently


def _ladder(machine, group):
    names = _groups(machine).get(group) or []
    return sorted(names, key=lambda name: int(name.rsplit("_", 1)[-1]) if name.rsplit("_", 1)[-1].isdigit() else 0)


def climb(machine, group, rest=1.0, part="", both="", joined=""):
    """The next step up of `group` (its sounds in number order), or the first again after `rest` seconds of quiet.

    Several things can feed one climb, each naming its `part` (two spinners: left and right). While more
    than one part is going at once, each step also plays the same step of the group `both`, and the
    group `joined` plays once at the moment the second part comes in.
    """
    player = machine.game.player if machine.game else None
    if player and player["alt_fx"] == 1 and (group + "_alt") in _groups(machine):       # the swapped-in effects do not climb
        return _draw(machine, group + "_alt")
    ladder = _ladder(machine, group)
    if not ladder:
        return None
    state = machine.__dict__.setdefault("_pincore_sound_climbs", {}).setdefault(group, {"at": -1, "last": -99.0, "parts": {}, "joined": -99.0})
    now = machine.clock.get_time()
    state["at"] = 0 if now - state["last"] > rest else min(state["at"] + 1, len(ladder) - 1)
    state["last"] = now
    machine.events.post("play_" + ladder[state["at"]])
    if part:
        state["parts"][part] = now
        going = sum(1 for at in state["parts"].values() if now - at <= TOGETHER)
        if going > 1:
            if joined and now - state["joined"] > rest:           # the second one has just come in
                fx(machine, joined)
            state["joined"] = now
            harmony = _ladder(machine, both)
            if harmony:
                machine.events.post("play_" + harmony[min(state["at"], len(harmony) - 1)])
    return ladder[state["at"]]


def listen(machine):
    """Have the events `say` and `fx` (with `group`) do the same. Called once by a game's first mode."""
    if getattr(machine, "_pincore_voice_listening", False):
        return
    machine._pincore_voice_listening = True
    machine.events.add_handler("say", lambda group="", gap=GAP, must=False, **kwargs: say(machine, group, float(gap), bool(must)))
    machine.events.add_handler("fx", lambda group="", **kwargs: fx(machine, group))
    machine.events.add_handler("climb", lambda group="", rest=1.0, part="", both="", joined="", **kwargs:
                               climb(machine, group, float(rest), part, both, joined))
