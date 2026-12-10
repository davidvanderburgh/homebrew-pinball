"""Sounds made from scratch, for the ones no recording gives.

sounds.yaml asks for one with `made: [kind, step, steps]`, and tools/media/sounds.py levels it like any other.

    spin    one turn of a spinner: a hard little click, a bright bell-metal ring and a soft thump under it.
            `step` of `steps` sets the pitch, up a pentatonic scale over two octaves, so a long rip climbs
            (core/pincore/voice.py climb plays them in order); the last few steps gain a shimmer on top.
    pop     a pop bumper: a deep thump that drops, a hard knock on top, and a short round note that sets the
            pitch. Ten rising steps for a ball that keeps bouncing between them.
    warn    a tilt warning: two blunt low buzzes, close together. Not musical on purpose.
    tilt    the tilt itself: everything winds down, a harsh tone falling from 420 Hz to nothing over a second
            and a half, shuddering as it goes.
    menu    the service menu, soft and round so an hour in it does not grate: 1 a step along a list (one short
            wooden note), 2 chosen (two notes going up), 3 back (two going down).
    duo     what joins each turn while two spinners are going at once: the same step a fifth higher, two
            voices a hair apart so it beats and glitters, and longer. With the spin under it, it is a chord.
    stack   the moment the second spinner joins: six quick bells running up the scale over a rising rush of air.
"""
import math
import random
import struct
import wave

RATE = 44100
SCALE = (0, 2, 4, 7, 9)             # a major pentatonic: any run of it sounds like it is going somewhere


def spin(step, steps, path):
    rng = random.Random(step)                               # the same file every time it is made
    semis = SCALE[(step - 1) % 5] + 12 * ((step - 1) // 5)
    f0 = 740.0 * 2 ** (semis / 12.0)
    high = (step - 1) / max(1, steps - 1)                   # 0 at the bottom of the climb, 1 at the top
    count = int(RATE * 0.17)
    out, last, phase = [], 0.0, [0.0, 0.0, 0.0, 0.0, 0.0]
    for n in range(count):
        t = n / RATE
        bend = 1.0 + 0.05 * math.exp(-t * 70)               # it lands a touch sharp and settles: a "tink"
        parts = ((f0 * bend, 1.00, 26), (f0 * 2.76, 0.42, 44), (f0 * 5.40, 0.20, 75),
                 (f0 * 8.93, 0.16 * high, 60), (170.0, 0.50, 55))        # three bell partials, the shimmer, the thump
        value = 0.0
        for k, (freq, amp, decay) in enumerate(parts):
            phase[k] += 2 * math.pi * freq / RATE
            value += amp * math.exp(-t * decay) * math.sin(phase[k])
        noise = rng.uniform(-1, 1)
        value += 0.7 * math.exp(-t * 900) * (noise - last)  # the click: four thousandths of a second of hiss
        last = noise
        value *= min(1.0, n / 40.0) * min(1.0, (count - n) / 400.0)      # no step at either end
        out.append(value)
    peak = max(abs(v) for v in out) or 1.0
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(v / peak * 30000)) for v in out))
    return count / RATE


def _write(out, path):
    peak = max(abs(v) for v in out) or 1.0
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(v / peak * 30000)) for v in out))
    return len(out) / RATE


def pop(step, steps, path):
    rng = random.Random(100 + step)
    semis = SCALE[(step - 1) % 5] + 12 * ((step - 1) // 5)
    f0 = 196.0 * 2 ** (semis / 12.0)                        # two octaves under the spinner: a pop bumper has weight
    count = int(RATE * 0.20)
    out, last, thump, note = [], 0.0, 0.0, 0.0
    for n in range(count):
        t = n / RATE
        thump += 2 * math.pi * (70.0 + 150.0 * math.exp(-t * 45)) / RATE         # 220 Hz falling to 70: the solenoid's kick
        note += 2 * math.pi * f0 * (1.0 + 0.10 * math.exp(-t * 40)) / RATE        # the note, bent down into place: "bop"
        value = 0.95 * math.exp(-t * 26) * math.sin(thump)
        wave_ = math.sin(note) + 0.35 * math.sin(2 * note) + 0.18 * math.sin(3 * note)
        value += 0.75 * math.exp(-t * 20) * wave_
        noise = rng.uniform(-1, 1)
        value += 0.55 * math.exp(-t * 500) * (noise - last)                       # the knock of the ring on the cap
        last = noise
        value *= min(1.0, n / 30.0) * min(1.0, (count - n) / 600.0)
        out.append(value)
    return _write(out, path)


def warn(step, steps, path):
    count = int(RATE * 0.46)
    out = []
    for n in range(count):
        t = n / RATE
        on = t < 0.17 or 0.25 <= t < 0.44                   # buzz, gap, buzz
        edge = min(1.0, (t if t < 0.17 else t - 0.25) / 0.006, ((0.17 - t) if t < 0.17 else (0.44 - t)) / 0.012)
        square = sum(math.sin(2 * math.pi * 98.0 * k * t) / k for k in (1, 3, 5, 7, 9))      # a buzzer, not a note
        out.append(square * (0.75 + 0.25 * math.sin(2 * math.pi * 31 * t)) * max(0.0, edge) if on else 0.0)
    return _write(out, path)


def tilt(step, steps, path):
    rng = random.Random(13)
    count = int(RATE * 1.5)
    out, phase, low = [], 0.0, 0.0
    for n in range(count):
        t = n / RATE
        freq = 420.0 * math.exp(-t * 2.4) + 28.0            # falling all the way down
        phase += 2 * math.pi * freq / RATE
        saw = sum(math.sin(k * phase) / k for k in (1, 2, 3, 4, 5, 6))
        low = low * 0.96 + rng.uniform(-1, 1) * 0.04
        value = saw * (0.7 + 0.3 * math.sin(2 * math.pi * (14.0 - 7.0 * t) * t)) + 1.6 * low * math.exp(-t * 3)
        value *= min(1.0, n / 60.0) * (1.0 - t / 1.5) ** 0.6
        out.append(value)
    return _write(out, path)


def menu(step, steps, path):
    notes = {1: ((587.3, 0.0),), 2: ((587.3, 0.0), (880.0, 0.075)), 3: ((659.3, 0.0), (440.0, 0.075))}[step]
    count = int(RATE * (0.11 if step == 1 else 0.26))
    out = [0.0] * count
    for freq, start in notes:
        first = int(RATE * start)
        for n in range(first, count):
            t = (n - first) / RATE
            attack = min(1.0, t / 0.004)                    # no click: it swells in over four thousandths of a second
            body = math.sin(2 * math.pi * freq * t) + 0.22 * math.sin(2 * math.pi * freq * 2 * t) * math.exp(-t * 60)
            out[n] += attack * math.exp(-t * (38 if step == 1 else 22)) * body
    for n in range(count):
        out[n] *= min(1.0, (count - n) / 300.0)
    return _write(out, path)


def duo(step, steps, path):
    semis = SCALE[(step - 1) % 5] + 12 * ((step - 1) // 5)
    f0 = 740.0 * 2 ** ((semis + 7) / 12.0)                  # a fifth over the spin's own note
    count = int(RATE * 0.26)
    out = []
    for n in range(count):
        t = n / RATE
        value = 0.0
        for freq, amp, decay in ((f0 * 0.996, 0.6, 15), (f0 * 1.004, 0.6, 15),      # two voices a hair apart: it beats
                                 (f0 * 2.0, 0.35, 22), (f0 * 3.01, 0.18, 34)):
            value += amp * math.exp(-t * decay) * math.sin(2 * math.pi * freq * t)
        value *= min(1.0, n / 60.0) * min(1.0, (count - n) / 900.0)
        out.append(value)
    return _write(out, path)


def stack(step, steps, path):
    rng = random.Random(7)
    count = int(RATE * 0.62)
    out = [0.0] * count
    for k, semis in enumerate((0, 4, 7, 12, 16, 19)):       # up the chord, a note every 55 thousandths of a second
        start, f0 = int(RATE * 0.055 * k), 740.0 * 2 ** (semis / 12.0)
        for n in range(start, count):
            t = (n - start) / RATE
            out[n] += (0.9 * math.exp(-t * 9) * math.sin(2 * math.pi * f0 * t)
                       + 0.35 * math.exp(-t * 16) * math.sin(2 * math.pi * f0 * 2.76 * t)) * min(1.0, (n - start) / 40.0)
    last = low = 0.0
    for n in range(count):                                  # the rush: hiss that opens up and swells, then dies
        t = n / count
        noise = rng.uniform(-1, 1)
        keep = 0.985 - 0.5 * t                              # less smoothing as it goes: it brightens
        low = low * keep + noise * (1 - keep)
        out[n] += 0.9 * low * math.sin(math.pi * min(1.0, t * 1.25)) ** 2
        out[n] *= min(1.0, (count - n) / 2500.0)
    return _write(out, path)


MADE = {"spin": spin, "pop": pop, "duo": duo, "stack": stack, "warn": warn, "tilt": tilt, "menu": menu}


def make(spec, path):
    """Write the sound `spec` ([kind, step, steps]) asks for to `path`, a WAV. Returns its length in seconds."""
    kind, step, steps = spec
    return MADE[kind](int(step), int(steps), path)
