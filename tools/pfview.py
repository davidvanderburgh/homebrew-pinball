"""A live playfield view for a game running in MPF: a drawing of the playfield with its lamps, switches,
mechanisms and ball paths, and a ball that follows those paths shot to shot.

    python tools/pfview.py <game> [--record <folder>] [--port 5052] [--web 8052]
    python tools/pfview.py <game> --still <picture.png>        the drawing alone, no game

MPF connects to this as a second display (machines/<game>/config: bcp connection
`playfield`), and it draws machines/<game>/playfield.yaml: an engineering-style
schematic, not the artwork. http://localhost:8052 is the dev console
(tools/devconsole.py): this drawing, a button for every switch, and every
event, mode and value live. With --record it saves every frame and, when the
game ends, joins them into <folder>/playfield.mp4.

The ball is drawn, not simulated: MPF knows switches, not positions. When a
switch closes the ball is run from a flipper to it and then along the path the
layout gives that switch (round the ramp, over the orbit, out of the scoop),
and it is held where a scoop or saucer holds it.
"""
import argparse
import asyncio
import io
import math
import json
import pathlib
import subprocess
import sys
import time

from PIL import Image, ImageDraw, ImageFont
from ruamel.yaml import YAML

import devconsole

ROOT = pathlib.Path(__file__).resolve().parents[1]
WIDE, TALL, PAD = 540, 1080, 20
S = 2                               # drawn this many times larger, then shrunk: smooth lines
FPS = 30
# The Spike 2 emulator's virtual playfield colours: a dark field, grey line work, blue switches, red coils,
# magenta for a coil firing, amber for what is picked out. Lamps keep their own colours.
PAPER, GRID, GRID_MAJOR = (16, 16, 16), (22, 23, 25), (31, 33, 36)
EDGE, INK, DIM, FAINT = (139, 145, 150), (233, 234, 231), (139, 145, 150), (70, 76, 83)
CORAL, YELLOW, STEEL = (240, 112, 95), (126, 203, 255), (210, 214, 218)
AMBER, FIRE, FILL, HOLE, KEY_DIM = (232, 163, 61), (236, 72, 200), (27, 30, 34), (6, 6, 6), (62, 104, 134)
COIL, COIL_HOT, COIL_EDGE = (255, 64, 64), (255, 0, 192), (255, 128, 255)      # a coil: a red square, magenta while it fires
RIP = (255, 149, 0)                 # a spinner being ripped from the console: its ring goes orange
RING, MADE = (42, 140, 255), (0, 200, 83)      # a switch: a blue ring, with a green dot while it is made
FAST, SLOW = 300.0, 170.0           # map units a second: a shot, and a ball rolling back to a flipper


def smooth(points, per=10):
    """A smooth curve through the points (Catmull-Rom), as many more points."""
    pts = [tuple(map(float, p)) for p in points]
    if len(pts) < 3:
        return pts
    out = []
    for n in range(len(pts) - 1):
        p0, p1, p2, p3 = pts[max(n - 1, 0)], pts[n], pts[n + 1], pts[min(n + 2, len(pts) - 1)]
        for k in range(per):
            t = k / per
            out.append(tuple(0.5 * (2 * p1[i] + (p2[i] - p0[i]) * t + (2 * p0[i] - 5 * p1[i] + 4 * p2[i] - p3[i]) * t * t
                                    + (3 * p1[i] - p0[i] - 3 * p2[i] + p3[i]) * t ** 3) for i in (0, 1)))
    return out + [pts[-1]]


def beside(points, by):
    """The line `by` to the side of a line of points."""
    out = []
    for n, (x, y) in enumerate(points):
        ax, ay = points[max(n - 1, 0)]
        bx, by_ = points[min(n + 1, len(points) - 1)]
        dx, dy = bx - ax, by_ - ay
        length = math.hypot(dx, dy) or 1.0
        out.append((x - dy / length * by, y + dx / length * by))
    return out


class Field:
    def __init__(self, game):
        self.map = YAML(typ="safe").load((ROOT / "machines" / game / "playfield.yaml").read_text())
        self.game = game
        mono = pathlib.Path("C:/Windows/Fonts/consolab.ttf")
        face = ROOT / "machines" / game / "fonts" / "Righteous-Regular.ttf"

        def font(size, plain=False):
            for path in ((mono,) if plain else ()) + (face, mono):
                if path.exists():
                    return ImageFont.truetype(str(path), size * S)
            return ImageFont.load_default()
        self.tiny, self.small, self.big = font(7, True), font(9), font(15)
        self.paths = {name: smooth(spec["points"]) for name, spec in (self.map.get("paths") or {}).items()}
        self.launch = smooth(self.map.get("launch") or [self.map["shooter"]])
        self.lights = {}            # name: (r, g, b)
        self.switches = {}          # name: 0/1
        self.flash = {}             # name: when it last closed
        self.ball = None            # (x, y) on the map, or None when no ball is out
        self.route = []             # the points the ball is still to pass
        self.speed, self.then = FAST, None
        self.moved = time.monotonic()
        self.trail = []
        self.note = "waiting for the game"
        self.frames = 0
        self.flipped = {}           # flipper side: when it last flipped
        self.shaking = 0            # until when the shaker motor runs
        self.log = devconsole.Log() # everything the game says, for the dev console
        self.static = self._static()
        # Coils. MPF does not report a coil firing, so each is shown firing with what makes it fire:
        # a slingshot's, pop bumper's or flipper's own switch, a ball device ejecting, the shaker running.
        devices = YAML(typ="safe").load((ROOT / "machines" / game / "config" / "devices.yaml").read_text()) or {}
        self.coil_names = {name: (spec or {}).get("label", name) for name, spec in (devices.get("coils") or {}).items()}
        self.coil_shakes = {name for name, spec in (devices.get("coils") or {}).items() if "shaker" in str((spec or {}).get("tags", ""))}
        self.coil_pulse, self.coil_hold, self.coil_event = {}, {}, {}      # switch: coils pulsed on closing; switch: coils on while closed; event: coil
        for spec in (devices.get("autofire_coils") or {}).values():
            self.coil_pulse.setdefault(spec["switch"], []).append(spec["coil"])
        for spec in (devices.get("flippers") or {}).values():
            self.coil_pulse.setdefault(spec["activation_switch"], []).append(spec["main_coil"])
            if spec.get("hold_coil"):
                self.coil_hold.setdefault(spec["activation_switch"], []).append(spec["hold_coil"])
        for name, spec in (devices.get("ball_devices") or {}).items():
            if spec.get("eject_coil"):
                self.coil_event["balldevice_%s_ball_eject_attempt" % name] = spec["eject_coil"]
        self.fired = {}             # coil: when it last fired
        self.ripping = {}           # a spinner the console is spinning: {"held": bool, "gap": seconds a turn}
        self._glows = {}            # pixel radius: the soft round mask a lit lamp's glow is pasted through
        self._washed = (None, None) # the general lighting as it was last drawn, and the picture with it on

    # --- what the game says -------------------------------------------------------------------------------
    def light(self, name, state):
        color = state.get("color") or state.get("_color") or (0, 0, 0)
        self.lights[name] = tuple(int(c) for c in color[:3])

    def _along(self, spot):
        """Where the ball goes on to from this switch: along its path, from the nearest point, then the tail."""
        name = spot.get("path")
        if not name:
            return []
        spec, points = self.map["paths"][name], list(self.paths[name])
        tail = spec.get("tail") or []
        if spot.get("back"):
            points.reverse()
            tail = spec.get("back_tail") or []
        at = spot["at"]
        nearest = min(range(len(points)), key=lambda n: math.hypot(points[n][0] - at[0], points[n][1] - at[1]))
        return points[nearest + 1:] + [tuple(p) for p in tail]

    def switch(self, name, on):
        was = self.switches.get(name, 0)
        self.switches[name] = on
        if bool(was) != bool(on):
            self.log.add("switch", name, "closed" if on else "open")
            if on:
                for coil in self.coil_pulse.get(name, ()):
                    self.fired[coil] = time.monotonic()
        spot = (self.map.get("switches") or {}).get(name)
        if not spot:
            return
        now = time.monotonic()
        by, at = spot.get("by"), tuple(spot["at"])
        if on and not was:
            self.flash[name] = now
            if by == "pass":                        # on a path: it only blinks
                return
            if by == "drain":
                if self.ball:
                    self.go([self.ball, at], FAST, "gone")
            elif by == "lane":
                self.ball, self.route, self.trail = at, [], []
            elif by in ("left", "right"):
                self.flipped[by] = now               # that flipper made the shot
                tip = tuple(self.map["flippers"][by]["tip"])
                self.go([tip, at] + self._along(spot), FAST, None if spot.get("holds") else "rest")
            else:                                   # bounce or fall: from wherever the ball is
                self.go([self.ball or at, at] + self._along(spot), FAST, "rest")
        elif was and not on:
            if by == "lane" and self.ball == at:
                self.go(self.launch, FAST, "rest")
            elif spot.get("holds") and self.ball:
                kick = self.paths.get(spot.get("kick") or "")
                if kick:
                    self.flash[name] = now
                    self.go(kick, FAST, "rest")
                else:
                    self.rest()

    def event(self, name):
        """A game event: a ball device ejecting fires its coil."""
        if name in self.coil_event:
            self.fired[self.coil_event[name]] = time.monotonic()

    def firing(self, coil, now):
        if now - self.fired.get(coil, 0) < 0.25 or (coil in self.coil_shakes and now < self.shaking):
            return True
        return any(self.switches.get(switch, 0) for switch, coils in self.coil_hold.items() if coil in coils)

    def go(self, points, speed, then=None):
        """Run the ball along these points; `then` is what follows: rest (roll to a flipper), gone, or nothing."""
        points = [tuple(p) for p in points]
        self.ball, self.route = points[0], points[1:]
        self.speed, self.then, self.moved = speed, then, time.monotonic()

    def rest(self):
        """Roll down to the nearer flipper."""
        if self.ball:
            side = "left" if self.ball[0] < 50 else "right"
            self.go([self.ball, tuple(self.map["flippers"][side]["tip"])], SLOW)

    def tick(self):
        now = time.monotonic()
        left, self.moved = self.speed * (now - self.moved), now
        if not self.ball:
            return
        while self.route and left > 0:
            (x, y), (tx, ty) = self.ball, self.route[0]
            gap = math.hypot(tx - x, ty - y)
            if gap <= left:
                self.ball, left = self.route.pop(0), left - gap
            else:
                self.ball, left = (x + (tx - x) * left / gap, y + (ty - y) * left / gap), 0
            if not self.route:
                then, self.then = self.then, None
                if then == "gone":
                    self.ball, self.trail = None, []
                    return
                if then == "rest":
                    self.rest()
        self.trail = (self.trail + [self.ball])[-6:]

    # --- the picture --------------------------------------------------------------------------------------
    def xy(self, at):
        return (PAD + at[0] / 100.0 * (WIDE - 2 * PAD)) * S, (PAD + at[1] / 200.0 * (TALL - 2 * PAD)) * S

    def u(self, units):
        """Map units to pixels."""
        return units * (WIDE - 2 * PAD) / 100.0 * S

    def line(self, d, points, fill, width):
        d.line([self.xy(p) for p in points], fill=fill, width=int(width * S), joint="curve")

    def dashes(self, d, points, fill, width=1, on=3.0, off=2.5):
        """A dashed line along the points; `on` and `off` in map units."""
        run, draw, start = 0.0, True, points[0]
        for a, b in zip(points, points[1:]):
            gap = math.hypot(b[0] - a[0], b[1] - a[1])
            while gap > 0:
                want = (on if draw else off) - run
                if gap < want:
                    run += gap
                    if draw:
                        d.line([self.xy(start), self.xy(b)], fill=fill, width=int(width * S))
                    start, gap = b, 0
                else:
                    k = want / gap
                    cut = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
                    if draw:
                        d.line([self.xy(start), self.xy(cut)], fill=fill, width=int(width * S))
                    a, start, gap, run, draw = cut, cut, gap - want, 0.0, not draw

    def arrow(self, d, at, toward, size, fill, outline=None):
        """A triangle at `at` pointing toward `toward`."""
        x, y = self.xy(at)
        tx, ty = self.xy(toward)
        angle = math.atan2(ty - y, tx - x)
        r = self.u(size)
        pts = [(x + r * math.cos(angle + turn), y + r * math.sin(angle + turn)) for turn in (0, 2.5, -2.5)]
        d.polygon(pts, fill=fill, outline=outline)

    def circle(self, d, at, r, fill=None, outline=None, width=1.0):
        x, y = self.xy(at)
        r = self.u(r)
        d.ellipse((x - r, y - r, x + r, y + r), fill=fill, outline=outline, width=int(width * S))

    def text(self, d, at, words, font=None, fill=DIM, anchor="mm"):
        d.text(self.xy(at), words, font=font or self.tiny, fill=fill, anchor=anchor)

    def bar(self, d, at, long, turn, fill, outline, thick=1.1):
        """A stand-up target: a short thick bar, turned `turn` degrees."""
        x, y = self.xy(at)
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        h, t = self.u(long) / 2, self.u(thick) / 2
        d.polygon([(x + c * a - s * b, y + s * a + c * b) for a, b in ((-h, -t), (h, -t), (h, t), (-h, t))],
                  fill=fill, outline=outline)

    def _static(self):
        """Everything that never changes: the sheet, the playfield, its lanes, paths and mechanisms."""
        m = self.map
        im = Image.new("RGB", (WIDE * S, TALL * S), PAPER)
        d = ImageDraw.Draw(im)
        for n in range(0, 101, 5):                                   # the drawing sheet's grid
            d.line([self.xy((n, 0)), self.xy((n, 200))], fill=GRID_MAJOR if n % 25 == 0 else GRID, width=S)
        for n in range(0, 201, 5):
            d.line([self.xy((0, n)), self.xy((100, n))], fill=GRID_MAJOR if n % 25 == 0 else GRID, width=S)
        # the cabinet, and the arch across the top
        (x0, y0), (x1, y1) = self.xy((0, 0)), self.xy((100, 200))
        d.rounded_rectangle((x0 - 6 * S, y0 - 6 * S, x1 + 6 * S, y1 + 6 * S), 20 * S, outline=FAINT, width=S)
        d.rounded_rectangle((x0, y0, x1, y1), 16 * S, outline=INK, width=2 * S)
        arch = [(50 - 50 * math.cos(math.radians(a)), 47 - 45 * math.sin(math.radians(a))) for a in range(0, 181, 3)]
        self.line(d, arch, INK, 1.5)
        self.text(d, (3, 2.6), "THE %s" % self.game.upper(), self.small, AMBER, "lm")
        self.text(d, (3, 5.4), "PLAYFIELD SCHEMATIC", fill=DIM, anchor="lm")
        self.text(d, (97, 2.6), "NOT TO SCALE", fill=DIM, anchor="rm")
        self.text(d, (97, 5.4), "POSITIONS BY EYE", fill=DIM, anchor="rm")
        # the apron
        apron = [(0.6, 180), (34, 193.5), (66, 193.5), (92, 180), (92, 199.4), (0.6, 199.4)]
        d.polygon([self.xy(p) for p in apron], fill=(21, 23, 26))
        self.line(d, apron[:4], EDGE, 1.2)

        # lanes on the playfield first, the ramp (which passes over them) after
        over = Image.new("RGBA", im.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(over)
        for is_over in (False, True):
            for name, spec in (m.get("paths") or {}).items():
                pts = self.paths[name]
                if bool(spec.get("over")) != is_over:
                    continue
                if spec.get("rails"):
                    half = spec["rails"] / 2.0
                    left, right = beside(pts, half), beside(pts, -half)
                    colour = AMBER if is_over else EDGE
                    od.polygon([self.xy(p) for p in left + right[::-1]], fill=colour + ((46,) if is_over else (20,)))
                    im.paste(Image.alpha_composite(im.convert("RGBA"), over).convert("RGB"))
                    od.rectangle((0, 0) + over.size, fill=(0, 0, 0, 0))
                    for side in (left, right):
                        self.line(d, side, colour, 1.3 if is_over else 1.0)
                    if not is_over:                                # lane guides: flared at each mouth, a post on each end
                        for end, inward in ((0, 1), (-1, -2)):
                            for side, out in ((left, 1), (right, -1)):
                                a, b = side[end], side[inward]
                                ahead = math.hypot(a[0] - b[0], a[1] - b[1]) or 1.0
                                ux, uy = (a[0] - b[0]) / ahead, (a[1] - b[1]) / ahead
                                flare = (a[0] + ux * 3.4 - uy * 1.6 * out, a[1] + uy * 3.4 + ux * 1.6 * out)
                                self.line(d, [a, flare], STEEL, 1.1)
                                self.circle(d, flare, 0.8, fill=PAPER, outline=STEEL, width=0.8)
                    if is_over:                                    # the ramp's cross ribs, like the clear plastic's
                        for n in range(6, len(pts) - 2, 7):
                            self.line(d, [left[n], right[n]], (120, 88, 40), 0.5)
                        self.line(d, [left[0], right[0]], AMBER, 2.0)        # the flap at its entrance
                self.dashes(d, pts + [tuple(p) for p in spec.get("tail") or []], FAINT if spec.get("rails") else (60, 65, 71), 0.6)
                step = 16 if spec.get("rails") else 12
                for n in range(step // 2, len(pts) - 1, step):              # which way the ball runs
                    self.arrow(d, pts[n], pts[n + 1], 1.1, DIM if spec.get("rails") else FAINT)
                label = spec.get("label")
                if label:
                    self.text(d, label["at"], label["text"], fill=AMBER if is_over else INK)
        self.dashes(d, self.launch, (60, 65, 71), 0.6)
        for n in range(8, len(self.launch) - 1, 14):
            self.arrow(d, self.launch[n], self.launch[n + 1], 1.1, FAINT)

        # pop bumpers and slingshots
        for pop in m.get("pops", []):
            self.circle(d, pop, 5.6, fill=FILL, outline=INK, width=1.3)
            self.circle(d, pop, 4.0, outline=CORAL, width=0.8)
            self.circle(d, pop, 1.6, outline=DIM, width=0.8)
            for a in range(0, 360, 45):
                self.line(d, [(pop[0] + 4.0 * math.cos(math.radians(a)), pop[1] + 4.0 * math.sin(math.radians(a))),
                              (pop[0] + 5.6 * math.cos(math.radians(a)), pop[1] + 5.6 * math.sin(math.radians(a)))], FAINT, 0.5)
        if m.get("pops"):
            self.text(d, (sum(p[0] for p in m["pops"]) / len(m["pops"]), 37.5), "POP BUMPERS", fill=DIM)
        for tri in m.get("slings", []):
            d.polygon([self.xy(p) for p in tri], fill=FILL, outline=INK, width=int(1.3 * S))
            cx, cy = sum(p[0] for p in tri) / 3.0, sum(p[1] for p in tri) / 3.0
            inner = [(cx + (p[0] - cx) * 0.55, cy + (p[1] - cy) * 0.55) for p in tri]
            d.polygon([self.xy(p) for p in inner], outline=FAINT)
            for p in tri:
                self.circle(d, p, 0.9, fill=PAPER, outline=INK, width=0.8)

        for mech in m.get("mechs", []):
            kind, at = mech["kind"], mech.get("at")
            if kind == "disc":                                     # the edge of the round platform: the lower half of an ellipse
                edge = [(at[0] + mech["wide"] * math.cos(math.radians(a)), at[1] + mech["tall"] * math.sin(math.radians(a)))
                        for a in range(8, 173, 3)]
                self.line(d, edge, FAINT, 0.8)
            elif kind == "lane_guide":
                self.line(d, [mech["from"], mech["to"]], STEEL, 2.2)
                self.line(d, [mech["from"], mech["to"]], PAPER, 1.0)
                for end in (mech["from"], mech["to"]):
                    self.circle(d, end, 1.05, outline=STEEL, width=0.8)
            elif kind == "rail":
                self.line(d, mech["points"], STEEL, 1.4)
            elif kind == "wall":
                self.line(d, mech["points"], INK, 1.3)
            elif kind == "scoop":
                x, y = self.xy(at)
                w, h = self.u(5.2), self.u(4.4)
                d.rounded_rectangle((x - w, y - h, x + w, y + h), self.u(2.2), fill=HOLE, outline=INK, width=int(1.4 * S))
                d.rounded_rectangle((x - w * 0.62, y - h * 0.6, x + w * 0.62, y + h * 0.6), self.u(1.4), outline=CORAL, width=S)
            elif kind == "saucer":
                size = mech.get("size", 4.6)
                self.circle(d, at, size, fill=HOLE, outline=INK, width=1.4)
                self.circle(d, at, size * 0.65, outline=CORAL, width=0.8)
            elif kind == "toy":                                    # a model that stands over the playfield: a dashed outline
                w, h = mech["wide"] / 2.0, mech["tall"] / 2.0
                box = [(at[0] - w, at[1] - h), (at[0] + w, at[1] - h), (at[0] + w, at[1] + h), (at[0] - w, at[1] + h), (at[0] - w, at[1] - h)]
                self.dashes(d, box, (104, 110, 116), 0.7, 1.6, 1.2)
                self.text(d, (at[0], at[1] - h + 2.2), mech.get("label", ""), fill=(120, 126, 132))
                self.text(d, (at[0], at[1] - h + 4.6), mech.get("note", ""), fill=(120, 126, 132))
            elif kind == "captive":
                a, b = mech["from"], mech["to"]
                for colour, wide in ((INK, 5.2), (HOLE, 4.4)):          # a short lane closed at both ends
                    d.line([self.xy(a), self.xy(b)], fill=colour, width=int(self.u(wide)))
                    for end in (a, b):
                        self.circle(d, end, wide / 2.0, fill=colour)
                self.bar(d, b, 3.6, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) + 90, YELLOW, PAPER, 1.0)
                self.circle(d, ((a[0] * 2 + b[0]) / 3.0, (a[1] * 2 + b[1]) / 3.0), 1.7, fill=STEEL, outline=PAPER)
                at = ((a[0] + b[0]) / 2.0 - 9, (a[1] + b[1]) / 2.0 + 1.5)
            elif kind == "spinner":
                self.line(d, [(at[0] - 3.4, at[1]), (at[0] + 3.4, at[1])], STEEL, 0.8)
                self.bar(d, at, 4.4, 0, (42, 47, 53), STEEL, 2.0)
            elif kind == "post":
                self.circle(d, at, 1.5, fill=PAPER, outline=STEEL, width=1.0)
                self.line(d, [(at[0] - 1.0, at[1]), (at[0] + 1.0, at[1])], STEEL, 0.6)
                self.line(d, [(at[0], at[1] - 1.0), (at[0], at[1] + 1.0)], STEEL, 0.6)
            elif kind == "launcher":
                x, y = self.xy(at)
                d.rectangle((x - self.u(1.9), y - self.u(2.0), x + self.u(1.9), y + self.u(5.5)), fill=FILL, outline=STEEL, width=S)
                self.arrow(d, (at[0], at[1] - 3.5), (at[0], at[1] - 8), 1.6, STEEL)
            elif kind == "trough":
                x, y = self.xy(at)
                d.rounded_rectangle((x - self.u(11), y - self.u(2.2), x + self.u(11), y + self.u(2.2)), self.u(2.2), fill=HOLE, outline=STEEL, width=S)
            label, note = mech.get("label"), mech.get("note")
            if kind == "scoop":
                self.text(d, (at[0], at[1] + 6.4), label or "", fill=DIM)
            elif kind == "saucer":
                self.text(d, (at[0] + 0.5, at[1] - mech.get("size", 4.6) - 2.0), label or "", fill=DIM)
            elif kind == "toy":
                pass
            elif kind in ("bank", "standup"):
                pass                                               # the targets are drawn live; the label goes with them
            elif kind == "launcher":
                self.text(d, (at[0] - 9.5, at[1] - 2.5), "AUTO", fill=DIM)
                self.text(d, (at[0] - 9.5, at[1] - 0.1), "LAUNCH", fill=DIM)
            elif kind == "trough":
                self.text(d, (at[0] + 17, at[1]), label, fill=DIM)
            elif kind == "spinner":
                self.text(d, (at[0] + (9.5 if at[0] < 50 else -9.5), at[1] + 0.2), label, fill=DIM)
            elif kind == "post":
                self.text(d, (at[0] - 4, at[1] + 3.4), label, fill=DIM)
            elif kind == "captive":
                self.text(d, at, "CAPTIVE", fill=DIM)
                self.text(d, (at[0], at[1] + 2.4), "BALL", fill=DIM)
        for mech in m.get("mechs", []):
            if mech["kind"] in ("bank", "standup") and mech.get("label"):
                turn = math.radians(mech.get("turn", 0))
                away = 4.6 if mech["kind"] == "bank" else 3.4
                at = (mech["at"][0] + away * math.sin(turn) * (1 if mech["at"][0] > 50 else -1) * (1 if turn else 0),
                      mech["at"][1] - (away if not turn else 0) - (9.5 if turn and mech["kind"] == "bank" else 0))
                if mech["kind"] == "standup":
                    at = (mech["at"][0] + 3.5, mech["at"][1] - 4.2)
                self.text(d, at, mech["label"], fill=DIM)
        return im

    def flipper(self, d, flip, side, up):
        """A flipper bat: a fat round end at the pivot tapering to a small round tip, swung up when it flips."""
        px, py = self.xy(flip["pivot"])
        tx, ty = self.xy(flip["tip"])
        if up:                                         # swing the tip up about the pivot
            turn = math.radians(-52 if side == "left" else 52)
            dx, dy = tx - px, ty - py
            tx, ty = px + dx * math.cos(turn) - dy * math.sin(turn), py + dx * math.sin(turn) + dy * math.cos(turn)
        big, small = 15 * S, 7 * S
        angle = math.atan2(ty - py, tx - px)
        nx, ny = -math.sin(angle), math.cos(angle)
        body = [(px + nx * big, py + ny * big), (tx + nx * small, ty + ny * small),
                (tx - nx * small, ty - ny * small), (px - nx * big, py - ny * big)]
        for (cx, cy), r in (((px, py), big), ((tx, ty), small)):
            d.ellipse((cx - r - S, cy - r - S, cx + r + S, cy + r + S), fill=PAPER)
        d.polygon(body, fill=PAPER, outline=PAPER, width=3 * S)
        for (cx, cy), r in (((px, py), big), ((tx, ty), small)):
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=INK)
        d.polygon(body, fill=INK)
        bx0, by0 = px + (tx - px) * 0.14, py + (ty - py) * 0.14            # the rubber: a coral band along the middle
        bx1, by1 = px + (tx - px) * 0.92, py + (ty - py) * 0.92
        d.line([(bx0, by0), (bx1, by1)], fill=CORAL, width=8 * S)
        d.ellipse((px - 5 * S, py - 5 * S, px + 5 * S, py + 5 * S), fill=PAPER)
        d.ellipse((px - 2 * S, py - 2 * S, px + 2 * S, py + 2 * S), fill=STEEL)

    def glow(self, im, at, r, color):
        """Soft light round a point: full colour at the middle, nothing at r. Brighter lamps glow harder."""
        size = int(self.u(r))
        mask = self._glows.get(size)
        if mask is None:
            mask = Image.radial_gradient("L").resize((2 * size, 2 * size)).point(lambda v: max(0, 181 - v) * 170 // 181)      # the gradient is 181 at the middle of an edge
            self._glows[size] = mask
        level = max(color) / 255.0
        if level < 0.98:
            mask = mask.point(lambda v: int(v * level))
        full = tuple(min(255, int(c / max(level, 0.01))) for c in color)       # the hue at full strength; the mask carries the level
        x, y = self.xy(at)
        im.paste(full, (int(x) - size, int(y) - size), mask)

    def wash(self):
        """The picture with the general lighting on: each side's colour, strongest at its edge of the playfield."""
        lit = tuple((name, self.lights.get(name, (0, 0, 0))) for name, lamp in (self.map.get("lights") or {}).items()
                    if lamp.get("wash"))
        if self._washed[0] == lit:
            return self._washed[1]
        im = self.static.copy()
        w, h = im.size
        for name, color in lit:
            if max(color) <= 20:
                continue
            left = self.map["lights"][name]["at"][0] < 50
            level = max(color) / 255.0
            row = [int(70 * level * max(0.0, 1 - (x if left else w - 1 - x) / (0.75 * w)) ** 1.3) for x in range(w)]
            mask = Image.new("L", (w, 1))
            mask.putdata(row)
            im.paste(tuple(min(255, int(c / level)) for c in color), (0, 0), mask.resize((w, h)))
        self._washed = (lit, im)
        return im

    def lamp(self, d, name, lamp):
        """An insert: a name plate, an arrow toward its shot, a letter, or a round lamp with its name beside it."""
        at, label = lamp["at"], lamp.get("name", "")
        color = self.lights.get(name, (0, 0, 0))
        lit = max(color) > 20
        dark, edge = (34, 38, 43), INK if lit else FAINT
        fill = color if lit else dark
        if lit and not lamp.get("wash"):               # the glow round a lit insert, in its own colour
            self.glow(d._image, at, 9.0 if lamp.get("big") else 6.5, color)
        aim = (self.map.get("switches") or {}).get(lamp.get("aim") or "")
        if lamp.get("plate"):
            x, y = self.xy(at)
            w, h = self.u(6.6), self.u(2.7)
            d.rounded_rectangle((x - w, y - h, x + w, y + h), h, fill=fill, outline=edge, width=S)
            d.text((x, y), label, font=self.small, fill=PAPER if lit else DIM, anchor="mm")
        elif lamp.get("disc"):                         # a large round insert with its name inside
            self.circle(d, at, 3.3, fill=fill, outline=edge, width=0.9)
            self.text(d, at, label, fill=PAPER if lit else DIM)
        elif aim:                                      # an arrow at its shot: it needs no name
            self.arrow(d, at, aim["at"], 2.5, fill, edge)
        elif lamp.get("big"):                          # a flasher or general lighting: a dome
            self.circle(d, at, 2.9, fill=fill, outline=edge, width=0.9)
            self.circle(d, at, 1.4, outline=edge, width=0.6)
            left = at[0] > 50
            self.text(d, (at[0] + (-4 if left else 4), at[1]), label, fill=INK if lit else DIM, anchor="rm" if left else "lm")
        elif len(label) == 1:
            self.circle(d, at, 2.3, fill=fill, outline=edge, width=0.8)
            d.text(self.xy(at), label, font=self.small, fill=PAPER if lit else DIM, anchor="mm")
        else:
            self.circle(d, at, 1.9, fill=fill, outline=edge, width=0.8)
            left = at[0] > 78
            self.text(d, (at[0] + (-3 if left else 3), at[1]), label, fill=INK if lit else DIM, anchor="rm" if left else "lm")

    def draw(self):
        self.tick()
        im = self.wash().copy()
        d = ImageDraw.Draw(im)
        m = self.map
        now = time.monotonic()

        def hot(name, seconds=0.3):
            return self.switches.get(name, 0) or now - self.flash.get(name, 0) < seconds

        for name, lamp in (m.get("lights") or {}).items():
            self.lamp(d, name, lamp)
        # mechanisms that show what they are doing
        for n, pop in enumerate(m.get("pops", [])):
            name = ("s_pop_left", "s_pop_right", "s_pop_lower")[n] if n < 3 else ""
            if hot(name, 0.18):
                self.circle(d, pop, 6.6, outline=FIRE, width=1.6)
                self.circle(d, pop, 4.0, fill=FIRE)
        for name, tri in zip(("s_sling_left", "s_sling_right"), m.get("slings", [])):
            if hot(name, 0.18):
                d.polygon([self.xy(p) for p in tri], fill=FIRE, outline=INK)
        for mech in m.get("mechs", []):
            if mech["kind"] == "shaker":
                x, y = self.xy(mech["at"])
                on = now < self.shaking
                d.rounded_rectangle((x - self.u(7), y - self.u(1.9), x + self.u(7), y + self.u(1.9)), self.u(1.9),
                                    fill=CORAL if on else FILL, outline=CORAL if on else FAINT, width=S)
                d.text((x, y), mech.get("label", "SHAKER"), font=self.tiny, fill=PAPER if on else DIM, anchor="mm")
        # switches, as the Spike 2 emulator's playfield draws them: a blue ring where the switch is, a green
        # dot in it while it is made, and the ring bright for a moment when it has just been hit
        for name, spot in (m.get("switches") or {}).items():
            at, made = spot["at"], self.switches.get(name, 0)
            just = now - self.flash.get(name, 0) < 0.3
            if spot.get("holds") and just and not made:                  # just kicked out
                self.circle(d, at, 5.6, outline=FIRE, width=1.6)
            self.circle(d, at, 1.6, fill=PAPER, outline=RIP if name in self.ripping else INK if just else RING, width=2.2 if name in self.ripping else 1.6)
            if made or just:
                self.circle(d, at, 0.8, fill=MADE)
            if made and (spot.get("holds") or spot.get("by") in ("drain", "lane")):      # a ball sits on it
                self.circle(d, (at[0] + 2.6, at[1] - 2.2), 1.5, fill=STEEL, outline=PAPER)
        for name, spot in (m.get("coils") or {}).items():      # coils, as the Spike 2 playfield draws them
            x, y = self.xy(spot["at"])
            h, hot = self.u(1.4), self.firing(name, now)
            d.rectangle((x - h, y - h, x + h, y + h), fill=COIL_HOT if hot else None, outline=COIL_EDGE if hot else COIL, width=int((2.0 if hot else 1.4) * S))
        for side, flip in m["flippers"].items():
            up = self.switches.get("s_flipper_" + side, 0) or now - self.flipped.get(side, 0) < 0.18
            self.flipper(d, flip, side, up)
        for n in range(1, len(self.trail)):               # where the ball has just been: a streak that fades behind it
            a, b = self.trail[n - 1], self.trail[n]
            if math.hypot(b[0] - a[0], b[1] - a[1]) < 40:                    # not across a jump to a flipper
                shade = tuple(PAPER[i] + (STEEL[i] - PAPER[i]) * (n + 1) // 16 for i in range(3))
                d.line([self.xy(a), self.xy(b)], fill=shade, width=int(self.u(0.3 + n * 0.2)))
                self.circle(d, b, (0.3 + n * 0.2) / 2.0, fill=shade)
        if self.ball:
            self.circle(d, self.ball, 2.1, fill=STEEL, outline=PAPER, width=1.0)
            self.circle(d, (self.ball[0] - 0.6, self.ball[1] - 0.7), 0.65, fill=(255, 255, 255))
        self.text(d, (3, 197), self.note.upper(), self.small, INK, "lm")
        im = im.reduce(S)
        if now < self.shaking:                            # the shaker motor: the whole picture shakes
            jolt = 4 if self.frames % 2 else -4
            im = im.transform(im.size, Image.AFFINE, (1, 0, jolt, 0, 1, -jolt // 2))
        self.frames += 1
        return im


async def game_link(reader, writer, field):
    """One MPF connection: say hello, ask for every device and switch change, follow them."""
    from mpf.core.bcp.bcp_socket_client import decode_command_string, encode_command_string

    def send(command, **params):
        writer.write((encode_command_string(command, **params) + "\n").encode())

    if field.log.send is not None:                  # a game is linked already: a second one (a test run started beside
        writer.close()                              # it) must not take the console away from the first
        return
    field.note = "game connected"
    field.log.send = send
    while True:
        line = await reader.readline()
        if not line:
            break
        try:
            command, params = decode_command_string(line.decode().strip())
        except Exception:
            continue
        if command == "hello":
            send("hello", version="1.1")
            send("monitor_start", category="devices")
            send("monitor_start", category="switches")
            send("monitor_start", category="core_events")
            for more in ("events", "modes", "player_vars", "machine_vars"):       # for the dev console
                send("monitor_start", category=more)
            send("register_trigger", event="shaker_on")
        elif command == "reset":
            send("reset_complete")
        elif command == "device":
            state = params.get("state") or {}
            if isinstance(state, str):
                state = json.loads(state)
            if params.get("type") == "light":
                field.light(params.get("name"), state)
            elif params.get("type") == "switch":
                field.switch(params.get("name"), int(state.get("state", 0)))
        elif command == "switch":
            field.switch(params.get("name"), int(params.get("state", 0)))
        elif command == "trigger" and params.get("name") == "shaker_on":
            field.shaking = time.monotonic() + float(params.get("seconds", 0.4))
        elif command == "ball_start":
            field.note = "player %s  ball %s" % (params.get("player_num", "?"), params.get("ball", "?"))
        elif command == "goodbye":
            break
        else:
            if command == "monitored_event":
                field.event(params.get("event_name", ""))
            devconsole.heard(field.log, command, params)
    field.log.send = None
    field.note = "game ended"
    field.over = True


async def stand_in(reader, writer):
    """Answer MPF in the display's place, and show nothing: for running with no display window."""
    from mpf.core.bcp.bcp_socket_client import decode_command_string, encode_command_string
    while True:
        line = await reader.readline()
        if not line:
            break
        try:
            command, _ = decode_command_string(line.decode().strip())
        except Exception:
            continue
        if command == "hello":
            writer.write((encode_command_string("hello", version="1.1") + "\n").encode())
        elif command == "reset":
            writer.write((encode_command_string("reset_complete") + "\n").encode())
        elif command == "goodbye":
            break


async def web(reader, writer, field):
    """The dev console's page, its live picture, and what it asks for."""
    import urllib.parse
    request = (await reader.readline()).decode(errors="replace")
    while (await reader.readline()).strip():
        pass
    target = request.split(" ")[1] if request.count(" ") >= 2 else "/"
    path, _, query = target.partition("?")
    query = urllib.parse.parse_qs(query)

    def answer(body, kind):
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: %s\r\nCache-Control: no-store\r\nContent-Length: %d\r\n\r\n"
                     % (kind.encode(), len(body)) + body)

    if path == "/stream":
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: multipart/x-mixed-replace; boundary=f\r\n\r\n")
        try:
            while True:
                data = field.jpeg
                writer.write(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(data) + data + b"\r\n")
                await writer.drain()
                await asyncio.sleep(1 / FPS)
        except (ConnectionError, asyncio.CancelledError):
            pass
    elif path == "/frame":                          # the picture as it is now, for the console page
        answer(field.jpeg, "image/jpeg")
    elif path == "/favicon.ico" or path.startswith("/fonts/"):
        # the game's icon, and the page's fonts (IBM Plex, in tools/devfonts)
        file = (ROOT / "machines" / field.game / "art" / "icon.ico" if path == "/favicon.ico"
                else ROOT / "tools" / "devfonts" / pathlib.PurePosixPath(path).name)
        if file.is_file():
            answer(file.read_bytes(), "image/x-icon" if path == "/favicon.ico" else "font/woff2")
        else:
            writer.write(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n")
    elif path == "/layout":
        answer(json.dumps(devconsole.layout(field, field.game)).encode(), "application/json")
    elif path == "/state":
        since = int((query.get("since") or ["0"])[0] or 0)
        answer(json.dumps(devconsole.state(field, since), default=str).encode(), "application/json")
    elif path.startswith("/do/"):
        answer(json.dumps(devconsole.act(field, path[4:], query)).encode(), "application/json")
    else:
        answer(devconsole.PAGE.encode("utf-8"), "text/html; charset=utf-8")
    try:
        await writer.drain()
        writer.close()
    except ConnectionError:
        pass

async def run(args):
    field = Field(args.game)
    field.over = False
    field.jpeg = b""
    field.loop = asyncio.get_running_loop()
    out = pathlib.Path(args.record).resolve() if args.record else None
    if out:
        (out / "pf").mkdir(parents=True, exist_ok=True)
    await asyncio.start_server(lambda r, w: game_link(r, w, field), "127.0.0.1", args.port)
    await asyncio.start_server(lambda r, w: web(r, w, field), "127.0.0.1", args.web)
    if args.stand_in:
        await asyncio.start_server(stand_in, "127.0.0.1", args.stand_in)
    print("playfield view: http://localhost:%d (MPF connects on %d)" % (args.web, args.port), flush=True)
    quiet = 0
    while True:
        began = time.monotonic()
        im = field.draw()
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=92)
        field.jpeg = buf.getvalue()
        if out and field.note != "waiting for the game":
            (out / "pf" / ("%d.jpg" % int(time.time() * 1000))).write_bytes(field.jpeg)
        if field.log.stop:                          # the console's Stop button: end, and tools/dev.py ends the rest
            break
        if field.over:
            quiet += 1
            if out and quiet > FPS:
                break
            if not out:                             # watching, not recording: wait for the next game
                field.over, quiet = False, 0
        await asyncio.sleep(max(0.001, 1 / FPS - (time.monotonic() - began)))
    if not out:
        return 75 if field.log.update else 0          # 75: the Update button, see tools/dev.py
    frames = sorted((out / "pf").glob("*.jpg"), key=lambda f: int(f.stem))
    if frames:
        listing = out / "pf" / "frames.txt"
        listing.write_text("".join("file '%s'\n" % f.name for f in frames))
        subprocess.call(["ffmpeg", "-v", "error", "-y", "-r", str(FPS), "-f", "concat", "-safe", "0", "-i", str(listing),
                         "-pix_fmt", "yuv420p", str(out / "playfield.mp4")], cwd=out / "pf")
        print("%d frames -> %s" % (len(frames), out / "playfield.mp4"), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("game")
    parser.add_argument("--record")
    parser.add_argument("--still", help="write the drawing to this picture and stop: no game needed")
    parser.add_argument("--port", type=int, default=5052)
    parser.add_argument("--web", type=int, default=8052)
    parser.add_argument("--stand-in", type=int, default=0, help="also answer MPF on this port in the display's place")
    args = parser.parse_args()
    if args.still:
        field = Field(args.game)
        field.note = "player 1  ball 1"
        field.draw().save(args.still)
        sys.exit(0)
    try:
        sys.exit(asyncio.run(run(args)) or 0)
    except KeyboardInterrupt:
        sys.exit(0)
