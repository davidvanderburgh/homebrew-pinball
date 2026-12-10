"""Sounds made from scratch, for the ones no recording gives.

sounds.yaml asks for one with `made: [kind, step, steps]`, and tools/media/sounds.py levels it like any other.

    spin    one turn of a spinner: a hard little click, a bright bell-metal ring and a soft thump under it.
            `step` of `steps` sets the pitch, up a pentatonic scale over two octaves, so a long rip climbs
            (core/pincore/voice.py climb plays them in order); the last few steps gain a shimmer on top.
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


MADE = {"spin": spin}


def make(spec, path):
    """Write the sound `spec` ([kind, step, steps]) asks for to `path`, a WAV. Returns its length in seconds."""
    kind, step, steps = spec
    return MADE[kind](int(step), int(steps), path)
