"""Write a game's open-items page for the site.

    python tools/items.py <game>          machines/<game>/open_items.yaml -> docs/open/<game>_open_items.html

The list is what David and Ben still have to buy, check or decide. Edit the yaml, run this, push.
"""
import html
import pathlib
import sys

from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATE = {"open": "Open", "waiting": "In progress", "done": "Done"}

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>The %(game)s: open items</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root { --night:#0d1a45; --panel:#13235c; --line:#2a3f86; --cream:#fff7d6; --soft:#b9c6e8; --orange:#ff9433; --teal:#2fb7ac; --aqua:#73e6eb; --gold:#ffdb4d; --green:#7bd96a; color-scheme:dark; }
* { box-sizing:border-box; }
body { background:var(--night); color:var(--cream); font:17px/1.5 "Segoe UI", system-ui, sans-serif; margin:0; padding:28px 20px 60px; }
main { max-width:1040px; margin:auto; }
h1 { color:var(--orange); font-size:40px; line-height:1.1; margin:0 0 6px; text-wrap:balance; }
h2 { color:var(--aqua); margin:40px 0 12px; border-bottom:2px solid var(--teal); padding-bottom:4px; }
a { color:var(--aqua); }
.sub { color:var(--soft); margin-bottom:8px; max-width:70ch; }
.tally { display:flex; flex-wrap:wrap; gap:10px; margin:18px 0 6px; }
.tally span { background:var(--panel); border:1px solid var(--line); border-radius:18px; padding:5px 14px; font-variant-numeric:tabular-nums; }
.items { display:grid; gap:12px; }
.item { background:var(--panel); border-radius:10px; padding:14px 18px; border-left:6px solid var(--orange); }
.item.waiting { border-left-color:var(--gold); } .item.done { border-left-color:var(--green); opacity:.72; }
.item h3 { margin:0 0 4px; font-size:19px; color:var(--cream); text-wrap:balance; }
.item p { margin:4px 0; max-width:72ch; } .item .why { color:var(--soft); }
.item b { color:var(--gold); font-weight:600; }
.tags { display:flex; gap:8px; margin-bottom:6px; font-size:13px; text-transform:uppercase; letter-spacing:.06em; }
.tags span { border-radius:12px; padding:2px 10px; background:#0a1436; border:1px solid var(--line); }
.tags .who { color:var(--night); background:var(--teal); border-color:var(--teal); font-weight:700; }
.tags .state.open { color:var(--orange); } .tags .state.waiting { color:var(--gold); } .tags .state.done { color:var(--green); }
footer { margin-top:44px; color:var(--soft); font-size:15px; }
@media print { body { background:#fff; color:#000; } .item { background:#fff; border:1px solid #999; } .item .why, .sub { color:#333; } }
</style></head><body><main>
<h1>The %(game)s: open items</h1>
<div class="sub">What is still to buy, check or decide before the machine runs. Ben: tell David what you find and he updates this list. Last updated %(updated)s.</div>
<div class="sub"><a href="../index.html">Home</a> &middot; <a href="../wiring/%(slug)s_wiring.html">Wiring plan</a> &middot; <a href="../rules/%(slug)s_rules.html">Rules chart</a></div>
<div class="tally">%(tally)s</div>
%(groups)s
<footer>Written by tools/items.py from machines/%(slug)s/open_items.yaml.</footer>
</main></body></html>
"""


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    game = argv[0]
    data = YAML(typ="safe").load((ROOT / "machines" / game / "open_items.yaml").read_text(encoding="utf-8"))
    esc = html.escape
    count, groups = {}, []
    for group in data["groups"]:
        cards = []
        for item in sorted(group["items"], key=lambda i: list(STATE).index(i["state"])):
            count[(item["who"], item["state"])] = count.get((item["who"], item["state"]), 0) + 1
            lines = ['<p class="why">%s</p>' % esc(item["why"])]
            if item.get("answer"):
                lines.append("<p><b>Found:</b> %s</p>" % esc(item["answer"]))
            elif item.get("next"):
                lines.append("<p><b>Next:</b> %s</p>" % esc(item["next"]))
            cards.append('<div class="item %s"><div class="tags"><span class="who">%s</span><span class="state %s">%s</span></div>'
                         "<h3>%s</h3>%s</div>" % (item["state"], esc(item["who"]), item["state"], STATE[item["state"]],
                                                  esc(item["what"]), "".join(lines)))
        groups.append('<h2>%s</h2>\n<div class="items">%s</div>' % (esc(group["title"]), "\n".join(cards)))
    people = sorted({who for who, _ in count})
    tally = "".join("<span>%s: %d open%s</span>" % (
        esc(who), count.get((who, "open"), 0),
        ", %d in progress" % count[(who, "waiting")] if count.get((who, "waiting")) else "") for who in people)
    done = sum(n for (_, state), n in count.items() if state == "done")
    tally += "<span>%d done</span>" % done
    out = ROOT / "docs" / "open" / ("%s_open_items.html" % game)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE % dict(game=game.title(), slug=game, updated=data["updated"], tally=tally, groups="\n".join(groups)),
                   encoding="utf-8", newline="\n")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
