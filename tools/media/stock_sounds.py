"""Catalogue the stock game's sounds: how long each is and what is said in it.

    python tools/media/stock_sounds.py <the stock code .zip> <out.csv>

Run with the media environment (.venv-media: faster-whisper). Nobody can tell
what SFX/_FJ/JPA.wav is from its name, so each file is measured and heard:
the CSV has file, seconds, kind (speech / music or effect) and the words.
The zip is only read.
"""
import csv
import io
import sys
import wave
import zipfile

import numpy as np

from transcribe import _nvidia_dlls


def samples(data):
    """16 kHz mono floats from a WAV's bytes, and its length in seconds."""
    w = wave.open(io.BytesIO(data))
    rate, chans, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
    raw = np.frombuffer(w.readframes(w.getnframes()), dtype={1: np.uint8, 2: np.int16, 4: np.int32}[width])
    x = raw.astype(np.float32) / float(2 ** (8 * width - 1))
    if width == 1:
        x -= 1.0
    x = x.reshape(-1, chans).mean(axis=1)
    seconds = len(x) / rate
    idx = np.arange(0, len(x), rate / 16000.0).astype(np.int64)
    return x[idx[idx < len(x)]], seconds


def main(zip_path, out):
    _nvidia_dlls()
    from faster_whisper import WhisperModel
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    z = zipfile.ZipFile(zip_path)
    rows = []
    for info in sorted(z.infolist(), key=lambda i: i.filename):
        if not info.filename.lower().endswith(".wav"):
            continue
        name = info.filename.split("/", 1)[1]
        try:
            audio, seconds = samples(z.read(info))
        except Exception as why:
            rows.append((name, "", "unreadable", str(why)))
            continue
        text = ""
        if seconds < 60:                   # the long ones are music beds
            segments, _ = model.transcribe(audio, language="en", vad_filter=True, beam_size=5)
            text = " ".join(s.text.strip() for s in segments if s.no_speech_prob < 0.6).strip()
        kind = "music" if seconds >= 60 else ("speech" if len(text.split()) >= 2 else "effect")
        rows.append((name, "%.1f" % seconds, kind, text))
        print("%-22s %6.1fs %-7s %s" % (name, seconds, kind, text[:70]), flush=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("file", "seconds", "kind", "words")] + rows)
    print("%d files -> %s" % (len(rows), out))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
