"""Find short spoken lines in the transcripts that are probably a given character's.

    python tools/media/find_lines.py <game> [--per 8] [--write]

The transcripts say what was said, not who said it. machines/<game>/voices.yaml
gives each voice the tell-tale words that mark a line as theirs (how they speak
or who they speak to), and this lists the matching lines that are short, clear
and from the series named there. It is a guess by wording, to be checked by ear.

With --write it adds the picks to machines/<game>/sounds.yaml under `voice:`,
named <voice>_<n>, so tools/media/sounds.py cuts them.
"""
import argparse
import csv
import pathlib
import re

from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[2]
PAD = (0.15, 0.40)          # seconds kept before and after a line: the transcript's times clip word ends
# Every voice but one marked `sour: true` is heard on good news (a stage made, a jackpot), so a line that
# complains, worries, refuses or asks a question is left out of it.
SOUR = re.compile(r"\?|\b(no|not|never|nobody|nothing|don't|doesn't|didn't|can't|won't|isn't|ain't|aren't|wasn't|shouldn't|couldn't|"
                  r"wouldn't|late|mistaken|lost|lose|help|sorry|afraid|trouble|terrible|awful|wrong|worry|worried|stop|quit|"
                  r"fired|hurt|sick|broke|broken|weight|disappear|uh-oh|ruh-roh|whoa|kidding|only|pest|swallowed|told you|hasn't|haven't|grouch|"
                  r"disgusting|r?ugly|please|called up|kind of|envy|guess|still|anything|inspection|finished|got to go|to your room|hide|warmer|happened|wake up|"
                  r"thought you|again|has her back|needs|while|ignorant|look out|hurry)\b|\.\.\.$|,$", re.I)
SURE = -0.55                # how confident the transcriber was (0 is certain); below this a line is left out


def candidates(rows, spec):
    want = re.compile(spec["match"], re.I)
    skip = re.compile(spec["skip"], re.I) if spec.get("skip") else None
    shortest, longest = spec.get("seconds", [0.6, 3.2])
    seen, out = set(), []
    for row in rows:
        text = row["text"].strip()
        length = float(row["end"]) - float(row["start"])
        if not (shortest <= length <= longest) or float(row["sure"] or -9) < SURE:
            continue
        if spec.get("videos") and not re.search(spec["videos"], row["video"]):
            continue
        if not want.search(text) or (skip and skip.search(text)):
            continue
        if not spec.get("sour") and SOUR.search(text):
            continue
        key = re.sub(r"\W+", " ", text.lower()).strip()
        if key in seen or len(text.split()) > spec.get("words", 9):
            continue
        seen.add(key)
        out.append((row["video"], float(row["start"]), float(row["end"]), text))
    return out


def spread(found, count):
    """`count` of them, taken evenly through the list so they come from different episodes."""
    if len(found) <= count:
        return found
    step = len(found) / float(count)
    return [found[int(n * step)] for n in range(count)]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("game")
    parser.add_argument("--per", type=int, default=8)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    folder = ROOT / "machines" / args.game
    voices = YAML(typ="safe").load((folder / "voices.yaml").read_text())
    rows = list(csv.DictReader(open(ROOT / "media" / "transcripts" / "lines.csv", encoding="utf-8")))
    picked = {}
    for voice, spec in voices.items():
        found = candidates(rows, spec)
        take = spread(found, spec.get("count", args.per))
        print("%-10s %4d found, %d taken" % (voice, len(found), len(take)))
        for n, (video, start, end, text) in enumerate(take, 1):
            part = re.search(r"(S\d\dE\d\d|Movie\.1990|WWE|Flintstones)", video)
            picked["%s_%d" % (voice, n)] = (part.group(1) if part else video, round(start - PAD[0], 2), round(end + PAD[1], 2), text)
    if args.write:
        path = folder / "sounds.yaml"
        text = path.read_text()
        marker = "  # --- found by tools/media/find_lines.py: do not edit below, re-run it ---\n"
        head = text.split(marker)[0].rstrip("\n") + "\n"
        lines = [marker]
        for name, (part, start, end, words) in picked.items():
            lines.append("  %-22s {show: [%s, %s, %s]}\n" % (name + ":", part, start, end))
        # the found lines belong under `voice:`, which must be the last section of the file
        if not head.rstrip().splitlines()[-1].startswith(" ") and "voice:" not in head.rstrip().splitlines()[-1]:
            raise SystemExit("sounds.yaml: move `voice:` to the end of the file so found lines can follow it")
        path.write_text(head + "".join(lines))
        print("wrote %d lines to %s" % (len(picked), path))


if __name__ == "__main__":
    main()
