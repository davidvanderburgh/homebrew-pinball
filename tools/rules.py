"""Write a game's rules chart from its own code, so the chart cannot drift from the game.

    python tools/rules.py <game>

Reads machines/<game>/modes/base/config/base.yaml (the episodes, wizard modes,
skill shots, bonus and plain scoring) and every episode's code (its stages and
what they are worth), and writes docs/rules/<game>_rules.html: one page to
read or print.
"""
import html
import importlib.util
import pathlib
import sys

from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core"))

SHOTS = {"scoop": "scoop", "captive": "captive ball", "orbit_left": "left orbit", "ramp": "ramp",
         "loop": "Elroy loop", "saucer": "saucer", "orbit_right": "right orbit"}
SWITCHES = {"s_sling_left_active": "Slingshot", "s_pop_left_active": "Pop bumper", "s_spinner_left_active": "Spinner, each turn",
            "s_target_g1_active": "GEORGE target", "s_lane_left_active": "Top lane", "shot_orbit_left": "Orbit",
            "shot_ramp": "Ramp", "shot_loop": "Elroy loop", "shot_captive": "Captive ball", "shot_scoop": "Scoop",
            "shot_saucer": "Saucer", "george_complete": "Spelling GEORGE", "lanes_complete": "All three top lanes"}


def money(n):
    n = int(n)
    if n >= 1000000:
        return ("%.2f" % (n / 1000000.0)).rstrip("0").rstrip(".") + "M"
    return format(n, ",")


def combos(c, supers):
    """The combos section, or nothing for a game without them."""
    if not c:
        return ""
    counted = next((s for s in supers["list"] if s["id"] == c.get("super")), None)
    text = ("<div><h2>Combos</h2><p>Make the %s, then another of them within <b>%g seconds</b>: that is a combo, and it pays "
            "<b>2X</b>. Keep going and the next pays 3X, then more, up to <b>%dX</b>. While the next shot would be a combo "
            "the arrows of all of them flash and the television shows what it will pay and how long is left. What is "
            "multiplied is everything the shot scores and everything it adds to the episode's value, but not the award "
            "of an episode it happens to win.</p><p>The combo clock waits while a ball is in the shooter lane and for two "
            "seconds after each pop bumper hit. Combos rest during a multiball.</p>" % (
                shots(c["shots"]), c.get("seconds", 5), c.get("most", 5)))
    if counted:
        text += ("<p><b>%s:</b> every combo counts toward it. While it runs the arrows chase in every colour and every one of "
                 "those shots pays %dX, combo or not.</p>" % (counted["name"].title(), supers["times"]))
    return text + "</div>"


def shots(names):
    names = list(names)
    if len(names) == len(SHOTS):
        return "any shot"
    words = [SHOTS.get(n, n) for n in names]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " or " + words[-1]


def load(game, mode):
    path = ROOT / "machines" / game / "modes" / mode / "code" / (mode + ".py")
    spec = importlib.util.spec_from_file_location("rules_" + mode, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    from pincore.staged import StagedMode
    cls = next(v for v in vars(module).values()
               if isinstance(v, type) and issubclass(v, StagedMode) and v.__module__ == module.__name__)
    return module, cls


def stage(cls):
    """One stage in a sentence, from what kind it is and its numbers."""
    kind = next((b.__name__ for b in cls.__mro__ if b.__name__.startswith("_")), "")
    clock = " in %d seconds" % cls.seconds if getattr(cls, "seconds", 0) else ""
    if kind == "_Collect":
        text = "%d shots: %s%s. %s each." % (cls.need, shots(cls.shots), clock, money(cls.points))
    elif kind == "_Each":
        text = "The %s, once each%s. %s each." % (shots(cls.shots).replace(" or ", " and "), clock, money(cls.points))
    elif kind == "_Order":
        text = "In order: %s. %s, then twice that, and so on." % (
            ", ".join(SHOTS.get(s, s) for s in cls.shots), money(cls.points))
    elif kind == "_NoRepeat":
        text = "%d shots (%s), never the same one twice running or the value halves. %s each." % (
            cls.need, shots(cls.shots), money(cls.points))
    elif kind == "_Rush":
        text = "%d seconds: every shot (%s) adds %s." % (cls.seconds, shots(cls.shots), money(cls.points))
    elif kind == "_Hurry":
        text = "The %s within %d seconds: worth %s, falling to %s." % (
            SHOTS.get(cls.target, cls.target), cls.seconds, money(cls.top), money(cls.floor))
    elif kind == "_Finish":
        text = "The %s pays the episode's value %d times over and wins it." % (SHOTS.get(cls.target, cls.target), cls.times)
    else:
        text = cls.goal.capitalize() + "." + (" %d seconds." % cls.seconds if getattr(cls, "seconds", 0) else "")
    return "<b>%s</b><br>%s" % (html.escape(cls.title.title()), html.escape(text))


def stages(entry):
    if isinstance(entry, (tuple, list)):
        return "<div class=or>one of these, drawn each time</div>" + "<hr>".join(stage(c) for c in entry)
    return stage(entry)


def rows(pairs):
    return "".join("<tr><td>%s</td><td class=num>%s</td></tr>" % (html.escape(str(a)), html.escape(str(b))) for a, b in pairs)


def does(award, settings):
    """A mystery award, in a few words."""
    kind = award["kind"]
    supers = {s["id"]: s for s in settings["supers"]["list"]}
    return {
        "points": lambda: money(award["points"]),
        "nothing": lambda: "Nothing",
        "letter": lambda: "The next GEORGE letter, for +0.1X on the episode",
        "super": lambda: "%s starts now" % supers[award["id"]]["name"].title(),
        "extra": lambda: "The extra ball is lit",
        "bonus": lambda: "Bonus multiplier +%d" % award["by"],
        "clock": lambda: "+%d seconds on the running stage" % award["seconds"],
        "double": lambda: "Everything scores %dX for %d seconds" % (award["times"], award["seconds"]),
        "dark": lambda: "The general lighting goes out, and everything scores %dX for %d seconds" % (award["times"], award["seconds"]),
        "music": lambda: "Different music until the next episode changes it",
        "sounds": lambda: "Cartoon sound effects for the rest of the ball",
        "shake": lambda: "A long shake, and %s" % money(award["points"]),
        "video": lambda: "The video mode",
    }[kind]()


def main(game):
    yaml = YAML(typ="safe")
    base = yaml.load((ROOT / "machines" / game / "modes" / "base" / "config" / "base.yaml").read_text())
    settings = base["mode_settings"]

    episodes = ""
    for entry in settings["episodes"]:
        for n, mode in enumerate(entry["modes"]):
            _, cls = load(game, mode)
            cells = "".join("<td>%s</td>" % stages(s) for s in cls.stages)
            who = "<td rowspan=%d class=who style='border-left:8px solid #%s'>%s</td>" % (
                len(entry["modes"]), cls.color, entry["who"].title()) if n == 0 else ""
            episodes += "<tr>%s<td><b style='color:#%s'>%s</b><br><i>%s</i><br><span class=pay>pays %s to %s</span></td>%s</tr>" % (
                who, cls.color, html.escape(cls.title.title()), html.escape(cls.blurb), money(cls.least), money(cls.most), cells)

    wizards = ""
    for wizard in settings["wizards"]:
        module, cls = load(game, wizard["mode"])
        config = yaml.load((ROOT / "machines" / game / "modes" / wizard["mode"] / "config" / (wizard["mode"] + ".yaml")).read_text())
        ball = next(iter(config.get("multiballs", {}).values()), {})
        names_of = lambda modes: " and ".join(load(game, m)[1].title.title() for m in modes)
        locks, after_ = wizard.get("locks"), wizard.get("after")
        when = ("%d balls locked at the %s, then the %s" % (locks["need"], SHOTS.get(locks["shot"], locks["shot"]), SHOTS.get(locks["start"], locks["start"]))
                if locks else "every episode of every character won" if after_ == "all" else
                "%s played" % names_of(after_) if isinstance(after_, list) else "%d characters lit" % after_)
        if wizard.get("start"):
            when += ", then the %s" % SHOTS.get(wizard["start"], wizard["start"])
        paragraphs = [" ".join(p.split()) for p in (module.__doc__ or "").split("\n\n")]
        numbers = ", ".join("%s %s" % (name.lower().replace("_", " "), money(value)) for name, value in vars(module).items()
                            if name.isupper() and isinstance(value, int) and value >= 100000)
        wizards += ("<div class=card style='border-top:8px solid #%s'><h3>%s</h3><div class=when>%s balls &middot; starts with %s"
                    " &middot; ball save %s</div>%s<p class=pay>%s</p></div>") % (
            cls.color, html.escape(cls.title.title()), ball.get("ball_count", "?"), when, ball.get("shoot_again", ""),
            "".join("<p>%s</p>" % html.escape(p) for p in paragraphs[1:] if p), html.escape(numbers))

    plain = {}
    for event, what in base["variable_player"].items():
        if event in SWITCHES and isinstance(what, dict) and "score" in what:
            plain[SWITCHES[event]] = money(what["score"])
    skill = settings["skill"]
    bonus = settings["bonus"]
    locked = next((w for w in settings["wizards"] if w.get("locks")), None)
    names = {w["mode"]: load(game, w["mode"])[1].title.title() for w in settings["wizards"]}
    flow = ["Start", "The set tunes in: a random episode", "Flippers choose, launch starts it", "Always in an episode"]
    flow += ["%d locks at the scoop, then the saucer: %s" % (w["locks"]["need"], names[w["mode"]]) if w.get("locks") else
             "%d characters lit: %s" % (w["after"], names[w["mode"]]) if isinstance(w["after"], int) else
             "Both played: %s" % names[w["mode"]] for w in settings["wizards"] if w.get("after") != "all"]
    flow += ["The other episode of each character", "All %d won: %s" % (
        sum(len(e["modes"]) for e in settings["episodes"]), names[[w for w in settings["wizards"] if w.get("after") == "all"][0]["mode"]]),
        "Everything can be won again"]

    page = PAGE % dict(
        game=game.title(),
        flow="<span class=arrow>&rarr;</span>".join("<span class=step>%s</span>" % html.escape(s) for s in flow),
        lock=settings["choose"].get("lock_after", 30),
        x_step="a tenth" if settings["multiplier"]["step"] == 10 else "%d%%" % settings["multiplier"]["step"],
        x_most="%g" % (1 + settings["multiplier"]["step"] * len(settings["multiplier"]["events"]) / 100.0),
        skill_lane=money(skill["lane_award"]), skill_seconds=skill["seconds"],
        skill_rows=rows([("The lit top lane (the flippers move it)", "%s, +0.5M for each one made, and bonus +1X" % money(skill["lane_award"]))]
                        + [("The %s before anything else" % SHOTS.get(s, s), "%s: %s" % (v[0].title(), money(v[1])))
                           for s, v in skill["shots"].items()]),
        episodes=episodes, wizards=wizards, plain=rows(sorted(plain.items(), key=lambda p: p[0])),
        bonus=rows([(i["label"].title() + (" (whole game)" if i.get("keep") else " (this ball)"), money(i["each"]) + " each")
                    for i in bonus["items"]]),
        most_x=bonus["most_x"],
        lock_shot=SHOTS.get(locked["locks"]["shot"], locked["locks"]["shot"]), lock_need=locked["locks"]["need"],
        lock_start=SHOTS.get(locked["locks"]["start"], locked["locks"]["start"]), lock_mode=names[locked["mode"]],
        orbit=next(names[w["mode"]] for w in settings["wizards"] if isinstance(w.get("after"), int)),
        lit_mode=next(names[w["mode"]] for w in settings["wizards"] if w.get("start")),
        lit_shot=next(SHOTS.get(w["start"], w["start"]) for w in settings["wizards"] if w.get("start")),
        super_times=settings["supers"]["times"], super_seconds=settings["supers"]["seconds"],
        super_grow=("%g times" % settings["supers"]["grow"]),
        together=" ".join("<b>%s:</b> with both spinners going at once, each turn is worth %d times as much, and %d times in the super." % (
            e["name"].title(), e["times"], e["times"] * settings["supers"]["times"]) for e in settings["supers"].get("together", [])),
        super_rows=rows([("%s: %d %s" % (s["name"].title(), s["need"], s["things"].lower()),
                          "%s each, from %s" % (money(s["worth"] * settings["supers"]["times"]), money(s["worth"]))
                          if s["worth"] else "every combo shot pays %dX" % settings["supers"]["times"])
                         for s in settings["supers"]["list"]]),
        combos=combos(settings.get("combos"), settings["supers"]),
        mystery_shot=SHOTS.get(settings["mystery"]["shot"], settings["mystery"]["shot"]),
        mystery_rows=rows([(a["name"].title(), does(a, settings)) for a in settings["mystery"]["awards"]]),
        video_rows=rows([
            ("Rush Hour", "The flippers move your car up and down three lanes of fast oncoming traffic. Stars in a row "
             "are worth 2X, 3X, then 4X. The red car swerves into your lane. Touching a car ends it."),
            ("Shopping Spree", "Things with their prices go by on a belt. Each flipper throws a dollar up from its side: "
             "a dollar that meets a thing in the gold ring buys it. Buying a red BILL shuts that side for a moment. "
             "Fill the shopping list of eight to win."),
            ("Target Practice", "Left flipper shoots the left porthole, right the right. Each drone shows its value, "
             "which starts at 1,000,000 and falls fast until it is shot. Shooting a friend, or letting a drone get away, "
             "is a strike. Three strikes ends it."),
            ("Stop This Crazy Thing!", "George on the treadmill. Left flipper ducks, right flipper jumps, and again in "
             "the air for a double jump. Jump the vacuums, double-jump the crates, duck the drones, and grab the "
             "sprockets. Last thirteen seconds and his space car pulls up: then the flippers fly it up and down three "
             "lanes, with sprockets worth double. Three knocks ends it; getting home in the car is the win."),
            ("Each star or sprocket", money(settings["mystery"]["video"]["star"])),
            ("Winning one", money(settings["mystery"]["video"]["finish"]))]),
        extra_at=" and ".join(str(n) for n in settings["extra_ball"]["at"]),
        trophies=rows([(t["name"].title(), t["text"]) for t in settings.get("trophies", [])]))
    out = ROOT / "docs" / "rules" / (game + "_rules.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8", newline="\n")
    print(out)


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>The %(game)s: rules chart</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body { background:#0d1a45; color:#fff7d6; font:16px/1.45 "Segoe UI", system-ui, sans-serif; margin:0; padding:28px; }
main { max-width:1280px; margin:auto; }
h1 { color:#ff9433; font-size:40px; margin:0 0 4px; } h2 { color:#73e6eb; margin:36px 0 10px; border-bottom:2px solid #2fb7ac; padding-bottom:4px; }
h3 { margin:0 0 4px; color:#ffdb4d; } p { margin:8px 0; } i { color:#b9c6e8; }
.sub { color:#b9c6e8; margin-bottom:18px; }
.flow { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
.step { background:#2fb7ac; color:#0d1a45; font-weight:600; padding:8px 12px; border-radius:18px; border:3px solid #fff7d6; }
.arrow { color:#ff9433; font-size:24px; }
table { border-collapse:collapse; width:100%%; background:#13235c; } td, th { border:1px solid #2a3f86; padding:8px 10px; vertical-align:top; }
th { background:#2fb7ac; color:#0d1a45; text-align:left; } td.num { text-align:right; white-space:nowrap; color:#ffdb4d; }
td.who { font-size:20px; font-weight:700; width:90px; } .pay { color:#ffdb4d; } .or { color:#ff9433; font-size:13px; text-transform:uppercase; }
hr { border:0; border-top:1px dashed #2a3f86; margin:6px 0; }
.cards { display:grid; grid-template-columns:repeat(auto-fit, minmax(290px, 1fr)); gap:14px; }
.card { background:#13235c; border-radius:10px; padding:14px 16px; } .when { color:#73e6eb; font-size:14px; margin-bottom:6px; }
.two { display:grid; grid-template-columns:repeat(auto-fit, minmax(360px, 1fr)); gap:18px; }
ul { margin:6px 0; padding-left:20px; } li { margin:3px 0; }
@media print { body { background:#fff; color:#000; } table, .card { background:#fff; } td.num, .pay, h3 { color:#000; } i, .sub { color:#444; } }
</style></head><body><main>
<h1>The %(game)s</h1>
<div class=sub>Rules chart, written from the game's code by tools/rules.py. Every number here is the one the game uses.</div>

<h2>The game in one line</h2>
<div class=flow>%(flow)s</div>

<div class=two>
<div><h2>Starting a ball</h2>
<ul>
<li><b>The intro.</b> A game opens with the title, a fanfare, a rumble and a light show for three seconds. Launching skips it.</li>
<li><b>Choosing your episode.</b> Then the set tunes in: static on every card for under two seconds, landing on an episode drawn at random.</li>
<li><b>Flippers</b> step through all the episodes. <b>Launch</b> starts the one showing.</li>
<li><b>Both flippers together</b> lock the choice in without launching. Both again lets go. %(lock)s seconds untouched locks it too.</li>
<li><b>Always in an episode.</b> When one ends, the next character not yet lit starts by itself three seconds later, with one of that character's two episodes drawn at random.</li>
<li><b>The GEORGE targets multiply the episode.</b> Each of the six lit adds %(x_step)s to what the running episode pays, jackpots included: 1.1X for one, up to %(x_most)sX for all six. They go out when the episode ends.</li>
</ul></div>
<div><h2>Skill shots</h2>
<p>All on at once for %(skill_seconds)s seconds as the ball is launched. Only the first shot counts.</p>
<p>The post on the orbit is up while they are on, so the launched ball drops to the top lanes. After that it is down, and an orbit shot raises it only while an episode wants the ball fed to the top lanes or the pop bumpers.</p>
<table>%(skill_rows)s</table></div>
%(combos)s
<div><h2>Supers</h2>
<p>These run beside everything else, episodes and multiballs included. Hit enough of one kind of thing and each one is worth <b>%(super_times)s times as much for %(super_seconds)s seconds</b>. The count carries over from ball to ball, and the left panel shows it. While one runs the general lighting pulses in its colour and the display floats in that super's own light: turning arms for the spinners, opening rings for the pops, drifting ribbons for the slings, rays for combos. Two at once and their lights are added.</p>
<table>%(super_rows)s</table>
<p>%(together)s</p>
<p>The clocks of the supers and of every episode stage <b>wait while a ball is in the shooter lane, and for two seconds after each pop bumper hit</b>.</p>
<p>While a super runs, its hits do not count toward the next one. Each time one is won, the next of that kind takes %(super_grow)s as many.</p></div>
<div><h2>Mystery</h2>
<p><b>J-A-N-E</b> on the four bottom lanes lights it. The flippers move the lit letters along, left and right, so a ball can be steered to a dark lane. Collect it at the <b>%(mystery_shot)s</b>: the ball waits there while the television spins, then one of these happens.</p>
<table>%(mystery_rows)s</table></div>
<div><h2>Video modes</h2>
<p>One of the mystery awards. The ball stays in the %(mystery_shot)s while you play a game on the television for twenty-two seconds, with the <b>flippers</b>. There are four, played in turn from a shuffled playlist, so it is never the one you played last time. Each gets faster as it goes.</p>
<table>%(video_rows)s</table></div>
<div><h2>Tilt</h2>
<ul>
<li>Two warnings a ball: a buzz, the television says so, and every lamp drops low for a moment.</li>
<li>The third tilts: the flippers die, the lamps go out, and the ball earns no bonus.</li>
</ul></div>
</div>

<h2>The fourteen episodes</h2>
<p>Each has three stages. Shots build the episode's <b>value</b>; the last stage pays it. Winning lights the character's insert in the episode's colour.
A drain keeps your place once: the next ball carries on at the stage reached. A second drain loses the episode and the next character starts.</p>
<table><tr><th>Character</th><th>Episode</th><th>Stage 1</th><th>Stage 2</th><th>Stage 3</th></tr>%(episodes)s</table>

<h2>The multiballs</h2>
<p><b>Ball locks, as on the original game:</b> the %(lock_shot)s locks a ball, any time, up to %(lock_need)s. The locks are virtual, so the ball comes straight back out, and they are kept from ball to ball. With all %(lock_need)s locked, the %(lock_start)s starts %(lock_mode)s at once. An episode in progress waits and carries on from where it was when the multiball is over.</p>
<p>%(orbit)s starts by itself once all seven characters are lit, with nothing to lock. %(lit_mode)s is lit once both of those have been played, and the %(lit_shot)s starts it. Jackpots score as they are made, and a multiball ends when one ball is left.</p>
<div class=cards>%(wizards)s</div>

<div class=two>
<div><h2>End-of-ball bonus</h2>
<table>%(bonus)s</table>
<p>The total is multiplied by the <b>bonus multiplier</b>: +1 each time all three top lanes are made (J-E-T on the back panel lights a letter for each lane, the flippers move the lit letters along, and all three go out when the set is made) and +1 for a lane skill shot, up to %(most_x)sX. It goes back to 1X for the next ball.
Both flippers hurry the count. A tilted ball earns no bonus.</p></div>
<div><h2>Always scoring</h2>
<table>%(plain)s</table></div>
</div>

<div class=two>
<div><h2>Co-op</h2>
<ul>
<li>With no game on, <b>hold both flippers for a second and a half</b>: the game menu comes up. Step to <b>CO-OP</b> with a flipper and press Start. Other players join with Start as usual. (Or turn on the operator setting "Co-op play".)</li>
<li>A gold CO-OP sign over the television shows the whole table's score while the game is on.</li>
<li>Up to four players share one season: episodes won, multiballs played and the episode in progress pass from each player's ball to the next player's.</li>
<li>Only the first player chooses an episode. Scores stay each player's own.</li>
</ul></div>
<div><h2>Extra ball</h2>
<ul>
<li>Lit at the <b>lower left target</b> when a player has won %(extra_at)s episodes, once for each.</li>
<li>Hit the target while it is lit for an extra ball: Jet Again lights, and that player shoots again.</li>
</ul></div>
<div><h2>Saved players</h2>
<ul>
<li>Hold the <b>left flipper while pressing Start</b> and that player is asked who they are before their first ball.</li>
<li>Flippers step through the saved players and NEW PLAYER; <b>both flippers together</b> pick. A new player enters three initials the same way.</li>
<li>A saved player's name is on their score and goes on high score boards without asking. A plain Start plays as a guest.</li>
</ul></div>
<div><h2>Trophies</h2>
<p>Won once each by a saved player, and kept. In attract, <b>the flippers step through the screens</b>, forwards and back: how to play, the high score boards, and the trophy room with everyone ranked and a wall for each of the top three.</p>
<table>%(trophies)s</table></div>
<div><h2>Challenge</h2>
<ul>
<li>With no game on, <b>hold both flippers for a second and a half</b>: the game menu comes up. Step to <b>CHALLENGE</b> and press Start: a list of every episode and multiball comes up. Both flippers together go back.</li>
<li>Flippers choose, <b>Start</b> plays it. One player, <b>one ball</b>, just that mode.</li>
<li>When the mode is over the flippers go dead. The score of the ball goes on that mode's own challenge board.</li>
</ul></div>
<div><h2>High scores</h2>
<ul>
<li>A board of four for the whole game, and a board of three for every episode and multiball (the best single award).</li>
<li>Make any board and you enter three initials when the game ends: flippers change the letter, Launch enters it.</li>
<li>Attract shows the grand champions, then the champion of each episode.</li>
</ul></div>
</div>
</main></body></html>
"""


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
