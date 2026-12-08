"""Turn every video's speech into text with times, so lines can be found by words.

    .venv-media\\Scripts\\python tools\\media\\transcribe.py <video folder> [--out media/transcripts] [--only S01E05]

The video folder is only read. For each video one JSON is written under the
out folder (same sub-folders): every spoken line with its start and end in
seconds and the time of each word. A video that already has its JSON is
skipped, so a stopped run carries on where it left off. At the end, and
with --index alone, all lines go into one lines.csv for searching.

How a line is made good:
  1. the whole sound is heard once (large-v3, speech found by a voice detector);
  2. a line the model wrote badly (run together with no punctuation, or
     stretched over music) is heard again on its own, a few ways, and the
     best hearing kept;
  3. a line still run together is cut where the speaker paused;
  4. every line's start and end come from its first and last word.

Needs the media environment (requirements-media.txt) and an NVIDIA card.
"""
import argparse
import csv
import json
import os
import site
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
VIDEO = {".mp4", ".mkv", ".avi", ".m4v", ".mov"}
RATE = 16000
PAUSE = 0.3          # seconds of silence between words that ends a line
#: (seconds of sound added each side, temperature) for hearing a weak line again
RETRIES = ((0.5, 0.0), (2.0, 0.0), (1.0, 0.4))


def _nvidia_dlls():
    """ctranslate2 loads cuBLAS and cuDNN by name; on Windows pip puts them here."""
    if os.name != "nt":
        return
    for base in site.getsitepackages():
        for folder in Path(base, "nvidia").glob("*/bin"):
            os.add_dll_directory(str(folder))
            os.environ["PATH"] = str(folder) + os.pathsep + os.environ["PATH"]


def audio_of(video):
    """The video's sound as 16 kHz mono floats, decoded by ffmpeg (which only reads)."""
    import numpy
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", str(video), "-vn", "-ac", "1",
         "-ar", "16000", "-f", "f32le", "-"],
        stdout=subprocess.PIPE, check=True).stdout
    return numpy.frombuffer(raw, numpy.float32)


def _line(words, sure, how=None):
    line = {"start": words[0][0], "end": words[-1][1],
            "text": " ".join(w[2] for w in words).replace(" -", "-"),
            "sure": sure, "words": words}
    if how:
        line["how"] = how
    return line


def _lines(segments, shift=0.0, how=None):
    lines = []
    for seg in segments:
        words = [[round(w.start + shift, 2), round(w.end + shift, 2), w.word.strip(),
                  round(w.probability, 2)] for w in (seg.words or [])]
        if words:
            # "sure": the model's own confidence in this stretch (0 certain, below -1 a guess)
            lines.append(_line(words, round(seg.avg_logprob, 2), how))
    return lines


def weak(line):
    """A line the model wrote badly."""
    words, text = line["words"], line["text"]
    long = line["end"] - line["start"]
    if long > 12:
        return True                     # stretched over music, or many lines in one
    stops = sum(text.count(c) for c in ".?!")
    if len(words) >= 12 and stops * 20 < len(words):
        return True                     # run together: under one full stop in 20 words
    if len(words) >= 8 and not any(c in text for c in ".?!,"):
        return True
    return line["sure"] < -1.0


def _weak_words(lines):
    return sum(len(x["words"]) for x in lines if weak(x))


def hear_again(model, audio, begin, end):
    """The best of a few hearings of one stretch on its own; None if none came out."""
    best = None
    for pad, heat in RETRIES:
        start = max(0.0, begin - pad)
        segments, _ = model.transcribe(
            audio[int(start * RATE):int((end + pad) * RATE)], language="en", beam_size=10,
            temperature=heat, word_timestamps=True, vad_filter=False,
            condition_on_previous_text=False)
        got = [x for x in _lines(segments, start, "again")
               if x["end"] > begin - 0.2 and x["start"] < end + 0.2]
        if got and (best is None or _weak_words(got) < _weak_words(best)):
            best = got
        if best and not _weak_words(best):
            break
    return best


def repair(model, audio, lines):
    """Hear each run of weak lines again on its own."""
    out, n, fixed = [], 0, 0
    while n < len(lines):
        if not weak(lines[n]):
            out.append(lines[n])
            n += 1
            continue
        last = n
        while last + 1 < len(lines) and weak(lines[last + 1]):
            last += 1
        old = lines[n:last + 1]
        again = hear_again(model, audio, old[0]["start"], old[-1]["end"])
        if again and _weak_words(again) < _weak_words(old):
            out += again
            fixed += len(old)
        else:
            out += old
        n = last + 1
    return out, fixed


def cut_at_pauses(lines):
    """A line still run together becomes one line per breath."""
    out = []
    for line in lines:
        if not weak(line):
            out.append(line)
            continue
        part = [line["words"][0]]
        for word in line["words"][1:]:
            if word[0] - part[-1][1] >= PAUSE or word[1] - part[0][0] > 12:
                out.append(_line(part, line["sure"], "cut"))
                part = []
            part.append(word)
        out.append(_line(part, line["sure"], "cut"))
    return out


def tidy(lines):
    """In time order, without a line said twice where two hearings overlapped."""
    out = []
    for line in sorted(lines, key=lambda x: (x["start"], x["end"])):
        if out and line["start"] < out[-1]["end"] - 0.2:
            a, b = out[-1]["text"].lower(), line["text"].lower()
            if b in a:
                continue
            if a in b:
                out[-1] = line
                continue
        out.append(line)
    return out


def transcribe(model, video):
    audio = audio_of(video)
    segments, _ = model.transcribe(
        audio, language="en", beam_size=5, word_timestamps=True,
        vad_filter=True, vad_parameters={"min_silence_duration_ms": 400},
        condition_on_previous_text=False)
    first = _lines(segments)
    lines, fixed = repair(model, audio, first)
    lines = tidy(cut_at_pauses(lines))
    return {"file": video.name, "seconds": round(len(audio) / RATE, 1),
            "weak_at_first": sum(weak(x) for x in first), "heard_again": fixed,
            "weak": sum(weak(x) for x in lines), "lines": lines}


def write_index(out):
    rows = 0
    with open(out / "lines.csv", "w", newline="", encoding="utf-8") as handle:
        sheet = csv.writer(handle)
        sheet.writerow(["video", "start", "end", "sure", "how", "text"])
        for path in sorted(out.rglob("*.json")):
            video = str(path.relative_to(out).with_suffix("")).replace("\\", "/")
            for line in json.loads(path.read_text(encoding="utf-8"))["lines"]:
                sheet.writerow([video, line["start"], line["end"], line["sure"],
                                line.get("how", ""), line["text"]])
                rows += 1
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("source", nargs="?")
    parser.add_argument("--out", default=str(ROOT / "media" / "transcripts"))
    parser.add_argument("--only", help="only videos whose name has this text")
    parser.add_argument("--model", default="large-v3")
    parser.add_argument("--index", action="store_true", help="only rebuild lines.csv")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if not args.index:
        if not args.source:
            parser.error("give the video folder")
        source = Path(args.source)
        videos = sorted(p for p in source.rglob("*") if p.suffix.lower() in VIDEO
                        and (not args.only or args.only.lower() in p.name.lower()))
        todo = [v for v in videos
                if not (out / v.relative_to(source)).with_suffix(".json").is_file()]
        print("%d videos, %d to do" % (len(videos), len(todo)), flush=True)
        if todo:
            _nvidia_dlls()
            from faster_whisper import WhisperModel
            model = WhisperModel(args.model, device="cuda", compute_type="float16")
        for n, video in enumerate(todo, 1):
            began = time.time()
            dest = (out / video.relative_to(source)).with_suffix(".json")
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                result = transcribe(model, video)
            except Exception as exc:          # one bad file must not end a long run
                print("%d/%d FAILED %s: %s" % (n, len(todo), video.name, exc), flush=True)
                continue
            part = dest.with_suffix(".part")
            part.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
            part.replace(dest)
            print("%d/%d %s: %d lines (%d weak at first, %d heard again, %d still weak), "
                  "%.0f min of video in %.0f s"
                  % (n, len(todo), video.name, len(result["lines"]), result["weak_at_first"],
                     result["heard_again"], result["weak"], result["seconds"] / 60,
                     time.time() - began), flush=True)
    print("lines.csv: %d lines" % write_index(out), flush=True)


if __name__ == "__main__":
    sys.exit(main())
