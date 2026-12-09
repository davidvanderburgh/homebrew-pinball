"""Draw a game's wiring plan: which wire goes on which pin of which board.

    python tools/wiring.py <game>

Reads machines/<game>/harness.yaml and writes docs/wiring/<game>_wiring.html: one page to read or
print at the machine. It also checks the plan against machines/<game>/config/wiring_fast.yaml, the
file the game reads, and stops if a device is on a different pin in the two.
"""
import html
import pathlib
import re
import sys

from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[1]

COLOURS = {"orange": "#f08a24", "green": "#2e9e4f", "violet": "#8a4fc7", "purple": "#8a4fc7", "black": "#1b1b1b",
           "gray": "#9aa0a6", "grey": "#9aa0a6", "white": "#f4f4f4", "blue": "#2f6fd6", "red": "#d63a2f",
           "yellow": "#f2cf1d", "brown": "#8a5a2b", "pink": "#f29ac0"}
KINDS = {"loop": ("#2f6fd6", "I/O loop (Cat5)"), "exp": ("#d63a2f", "Expansion bus (Cat5)"), "usb": ("#555", "USB"),
         "video": ("#555", "HDMI"), "audio": ("#2e9e4f", "Audio"), "servo": ("#8a4fc7", "Servo lead"),
         "p48": ("#2f6fd6", "48 V"), "p12": ("#d9a800", "12 V"), "gnd": ("#1b1b1b", "Coil ground")}
HAVE = {"bundle": "In the starter bundle", "buy": "To buy", "check": "Check", "have": "Bought", "reuse": "Already in the machine"}

esc = html.escape


def wire(svg, x1, x2, y, name):
    """One wire, in its colours: the first is the body, the second a stripe."""
    words = [w for w in re.split(r"[-/ ]", name) if w in COLOURS]
    if not words:
        return
    svg.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#555" stroke-width="9" stroke-linecap="round"/>' % (x1, y, x2, y))
    svg.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="7" stroke-linecap="round"/>' % (x1, y, x2, y, COLOURS[words[0]]))
    if len(words) > 1:
        svg.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="3" stroke-dasharray="9 9"/>'
                   % (x1 + 4, y, x2 - 4, y, COLOURS[words[1]]))


def connector(c, boards):
    """A connector drawn pin 1 at the top, each pin with its wire and what it is."""
    row, top = 30, 14
    high = top + row * len(c["pins"]) + 12
    svg = ['<svg viewBox="0 0 900 %d" width="900" role="img" aria-label="%s">' % (high, esc("%s %s" % (c["ref"], c["label"]))),
           '<rect x="46" y="%d" width="74" height="%d" rx="8" fill="#22303c"/>' % (top - 6, row * len(c["pins"]) + 12)]
    for n, pin in enumerate(c["pins"]):
        y = top + row * n + row // 2
        svg.append('<text x="34" y="%d" class="n" text-anchor="end">%d</text>' % (y + 5, n + 1))
        if pin == "K":
            svg.append('<rect x="54" y="%d" width="58" height="20" rx="4" fill="#3b4b59"/>' % (y - 10))
            svg.append('<text x="83" y="%d" class="k" text-anchor="middle">KEY</text>' % (y + 4))
            continue
        label, colour, what, device = pin
        used = bool(colour)
        svg.append('<rect x="54" y="%d" width="58" height="20" rx="4" fill="%s"/>' % (y - 10, "#f2cf1d" if used else "#55636f"))
        svg.append('<text x="83" y="%d" class="p" text-anchor="middle">%s</text>' % (y + 5, esc(str(label))))
        if used:
            wire(svg, 124, 250, y, colour)
            svg.append('<text x="262" y="%d" class="c">%s</text>' % (y + 5, esc(colour)))
        svg.append('<text x="392" y="%d" class="%s">%s</text>' % (y + 5, "w" if used else "w off", esc(what)))
        if device:
            svg.append('<text x="890" y="%d" class="d" text-anchor="end">%s</text>' % (y + 5, esc(device)))
    svg.append("</svg>")
    board = boards[c["board"]]
    return ('<div class="conn"><h3>%s %s <span>%s, %s</span></h3><p class="from">%s</p>%s</div>'
            % (esc(board["model"]), esc(c["ref"]), esc(c["label"]), esc(c["size"]), esc(c["from"]), "".join(svg)))


def diagram(d, boards):
    """Boards as boxes on a grid, cables as lines between them."""
    cw, ch, bw, bh = 192, 124, 172, 58
    cols = max(at[0] for at in d["boxes"].values()) + 1
    rows = max(at[1] for at in d["boxes"].values()) + 1
    wide, high = cols * cw + 10, rows * ch
    mid = {k: (at[0] * cw + cw / 2 + 5, at[1] * ch + ch / 2) for k, at in d["boxes"].items()}
    svg = ['<svg viewBox="0 0 %d %d" width="%d" role="img" aria-label="%s">' % (wide, high, wide, esc(d["title"]))]
    labels = []
    for a, b, kind, text in d["links"]:
        (x1, y1), (x2, y2) = mid[a], mid[b]
        svg.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="4"/>' % (x1, y1, x2, y2, KINDS[kind][0]))
        labels.append('<text x="%d" y="%d" class="l" text-anchor="middle">%s</text>' % (x1 + (x2 - x1) * 0.6, y1 + (y2 - y1) * 0.6 - 5, esc(text)))
    for key, (x, y) in mid.items():
        b = boards[key]
        svg.append('<rect x="%d" y="%d" width="%d" height="%d" rx="9" class="box %s"/>' % (x - bw / 2, y - bh / 2, bw, bh, b["have"]))
        svg.append('<text x="%d" y="%d" class="bn" text-anchor="middle">%s</text>' % (x, y - 6, esc(b["name"])))
        svg.append('<text x="%d" y="%d" class="bw" text-anchor="middle">%s</text>' % (x, y + 12, esc(b["where"])))
    svg += labels + ["</svg>"]
    used = []
    for link in d["links"]:
        if link[2] not in used:
            used.append(link[2])
    key = "".join('<span><i style="background:%s"></i>%s</span>' % KINDS[k] for k in used)
    return '<h2>%s</h2><p>%s</p><div class="dia">%s</div><p class="key">%s</p>' % (esc(d["title"]), esc(d["text"]), "".join(svg), key)


def check(plan, game):
    """Every device named on a pin must be on that pin in the game's own wiring file."""
    wired = YAML(typ="safe").load((ROOT / "machines" / game / "config" / "wiring_fast.yaml").read_text(encoding="utf-8"))
    pins = {}
    for part in ("switches", "coils"):
        for name, conf in wired.get(part, {}).items():
            pins[name] = str(conf["number"])
    wrong = []
    for c in plan["connectors"]:
        for pin in c["pins"]:
            if pin == "K" or not pin[3]:
                continue
            want = "%s-%s" % (c["board"], re.sub(r"\D", "", str(pin[0])))
            if pins.get(pin[3]) != want:
                wrong.append("%s: the plan says %s, wiring_fast.yaml says %s" % (pin[3], want, pins.get(pin[3])))
    named = {pin[3] for c in plan["connectors"] for pin in c["pins"] if pin != "K" and pin[3]}
    wrong += ["%s is in wiring_fast.yaml but on no connector in the plan" % n for n in sorted(set(pins) - named)]
    return wrong


CSS = """
body { font: 15px/1.5 "Segoe UI", system-ui, sans-serif; color: #1c2430; max-width: 960px; margin: 28px auto; padding: 0 20px; }
h1 { font-size: 28px; margin: 0 0 4px; } h2 { font-size: 20px; margin: 34px 0 6px; border-bottom: 2px solid #22303c; padding-bottom: 4px; }
h3 { font-size: 16px; margin: 0; } h3 span { font-weight: 400; color: #55636f; margin-left: 8px; }
.status { color: #8a3a00; background: #fff3e0; border-left: 4px solid #f08a24; padding: 8px 12px; }
.from { margin: 2px 0 4px; color: #55636f; }
.conn { margin: 18px 0 26px; break-inside: avoid; } svg { max-width: 100%; height: auto; display: block; }
svg text { font: 13px "Segoe UI", system-ui, sans-serif; fill: #1c2430; }
svg .n { fill: #8792a0; font-size: 12px; } svg .p { font-weight: 700; font-size: 12px; fill: #1b1b1b; } svg .k { font-size: 10px; fill: #c9d3dc; }
svg .c { fill: #55636f; } svg .w.off { fill: #9aa0a6; } svg .d { font: 12px Consolas, monospace; fill: #2f6fd6; }
svg .l { font-size: 11.5px; paint-order: stroke; stroke: #fff; stroke-width: 5px; }
svg .box { fill: #eef2f6; stroke: #22303c; stroke-width: 2; } svg .box.buy { fill: #ffe3d6; stroke: #d6541f; } svg .box.check { fill: #fff6cc; stroke: #b08a00; }
svg .bn { font-weight: 700; } svg .bw { font-size: 11.5px; fill: #55636f; }
.dia { overflow-x: auto; } .key span { margin-right: 18px; white-space: nowrap; } .key i { display: inline-block; width: 22px; height: 4px; margin: 0 6px 3px 0; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 14px; } th, td { text-align: left; padding: 5px 10px; border-bottom: 1px solid #d5dbe1; vertical-align: top; }
th { background: #eef2f6; } td.q { white-space: nowrap; } .tag { font-size: 12px; padding: 1px 7px; border-radius: 9px; background: #eef2f6; white-space: nowrap; }
.tag.buy { background: #ffe3d6; } .tag.check { background: #fff6cc; } li { margin: 3px 0; }
@media print { body { margin: 0; max-width: none; } h2 { break-after: avoid; } }
"""


def main(game):
    plan = YAML(typ="safe").load((ROOT / "machines" / game / "harness.yaml").read_text(encoding="utf-8"))
    wrong = check(plan, game)
    if wrong:
        raise SystemExit("the plan and the game's wiring file disagree:\n  " + "\n  ".join(wrong))
    boards = plan["boards"]
    out = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><title>%s</title><style>%s</style></head><body>' % (esc(plan["title"]), CSS),
           "<h1>%s</h1><p class=\"status\">%s</p>" % (esc(plan["title"]), esc(plan["status"]))]

    def section(s):
        out.append("<h2>%s</h2>" % esc(s["title"]))
        if s.get("text"):
            out.append("<p>%s</p>" % esc(s["text"]))
        if s.get("items"):
            out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % i for i in s["items"]))     # items may carry <b>
        if s.get("steps"):
            out.append("<ol>%s</ol>" % "".join("<li>%s</li>" % i for i in s["steps"]))

    sections = plan["sections"]
    section(sections[0])
    section(sections[1])
    out.append("<table><tr><th>Board</th><th>Part</th><th>Where it goes</th><th></th></tr>")
    for b in boards.values():
        out.append('<tr><td>%s</td><td>%s</td><td>%s</td><td><span class="tag %s">%s</span></td></tr>'
                   % (esc(b["name"]), esc(b["model"]), esc(b["where"]), b["have"], HAVE[b["have"]]))
    out.append("</table>")
    for d in plan["diagrams"]:
        out.append(diagram(d, boards))
    out.append("<h2>Connector by connector</h2><p>Pin 1 is at the top. A yellow pin has a wire; a grey pin is empty. "
               "The colour named is the wire in the machine today; \"new\" is a wire to add. The blue name is the part's name in the game's config.</p>")
    out += [connector(c, boards) for c in plan["connectors"]]
    for s in sections[2:]:
        section(s)
    out.append("<h2>What to buy</h2>")
    for group in plan["buy"]:
        out.append("<h3>%s</h3><table><tr><th>Item</th><th>How many</th><th>For</th></tr>" % esc(group["group"]))
        out += ['<tr><td>%s</td><td class="q">%s</td><td>%s</td></tr>' % (esc(str(a)), esc(str(b)), esc(str(c))) for a, b, c in group["rows"]]
        out.append("</table>")
    out.append("</body></html>")
    target = ROOT / "docs" / "wiring" / ("%s_wiring.html" % game)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(out), encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "jetsons")
