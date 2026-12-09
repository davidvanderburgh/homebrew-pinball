"""A live playfield view for a game running in MPF: lamps, switches and a ball travelling shot to shot.

    python tools/pfview.py <game> [--record <folder>] [--port 5052] [--web 8052]

MPF connects to this as a second display (machines/<game>/config: bcp connection
`playfield`), and it draws machines/<game>/playfield.yaml: a schematic, not the
artwork. Open http://localhost:8052 to watch. With --record it saves every frame
and, when the game ends, joins them into <folder>/playfield.mp4.

The ball is drawn, not simulated: MPF knows switches, not positions, so a ball
is flown from a flipper to each switch that closes, and held where a scoop or
saucer holds it.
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
from mpf.core.bcp.bcp_socket_client import decode_command_string, encode_command_string

ROOT = pathlib.Path(__file__).resolve().parents[1]
WIDE, TALL, PAD = 540, 1080, 20
FPS = 15
BOARD, EDGE, INK, DIM = (14, 26, 62), (64, 201, 180), (255, 247, 214), (112, 128, 170)
FLIGHT, REST = 0.35, 0.6          # seconds a ball takes to reach a switch, and to roll back to a flipper


class Field:
    def __init__(self, game):
        self.map = YAML(typ="safe").load((ROOT / "machines" / game / "playfield.yaml").read_text())
        fonts = ROOT / "machines" / game / "fonts" / "Righteous-Regular.ttf"
        self.font = ImageFont.truetype(str(fonts), 13) if fonts.exists() else ImageFont.load_default()
        self.big = ImageFont.truetype(str(fonts), 22) if fonts.exists() else ImageFont.load_default()
        self.lights = {}            # name: (r, g, b)
        self.switches = {}          # name: 0/1
        self.flash = {}             # name: when it last closed
        self.ball = None            # (x, y) on the map, or None when no ball is out
        self.flight = None          # (from, to, started, seconds)
        self.trail = []
        self.note = "waiting for the game"
        self.frames = 0
        self.flipped = {}           # flipper side: when it last flipped
        self.shaking = 0            # until when the shaker motor runs

    # --- what the game says -------------------------------------------------------------------------------
    def light(self, name, state):
        color = state.get("color") or state.get("_color") or (0, 0, 0)
        self.lights[name] = tuple(int(c) for c in color[:3])

    def switch(self, name, on):
        was = self.switches.get(name, 0)
        self.switches[name] = on
        spot = (self.map.get("switches") or {}).get(name)
        if not spot:
            return
        now = time.monotonic()
        if on and not was:
            self.flash[name] = now
            by, at = spot.get("by"), tuple(spot["at"])
            if by == "drain":
                if self.ball:
                    self.fly(at, FLIGHT)
                    self.ball_after = None
            elif by == "lane":
                self.ball, self.flight, self.trail = at, None, []
            elif by in ("left", "right"):
                tip = tuple(self.map["flippers"][by]["tip"])
                self.flipped[by] = now               # that flipper made the shot
                self.ball = tip
                self.fly(at, FLIGHT, rest=not spot.get("holds"))
            else:                                  # bounce or fall: from wherever the ball is
                self.fly(at, FLIGHT / 2, rest=by != "bounce" or True)
        elif was and not on:
            if spot.get("by") == "lane" and self.ball == tuple(spot["at"]):
                self.path(self.map.get("launch") or [spot["at"]])
            elif spot.get("holds") and self.ball:
                self.rest()

    def fly(self, to, seconds, rest=False):
        start = self.ball or tuple(self.map["shooter"])
        self.flight = (start, tuple(to), time.monotonic(), seconds, rest)

    def path(self, points):
        self.flight = None
        self.queue = [tuple(p) for p in points[1:]]
        self.ball = tuple(points[0])
        self.next_leg()

    def next_leg(self):
        queue = getattr(self, "queue", [])
        if queue:
            self.fly(queue.pop(0), FLIGHT)
        else:
            self.rest()

    def rest(self):
        """Roll down to the nearer flipper."""
        if not self.ball:
            return
        side = "left" if self.ball[0] < 50 else "right"
        self.flight = (self.ball, tuple(self.map["flippers"][side]["tip"]), time.monotonic(), REST, False)

    def tick(self):
        if not self.flight:
            return
        a, b, started, seconds, rest = self.flight
        k = min(1.0, (time.monotonic() - started) / seconds)
        self.ball = (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
        self.trail = (self.trail + [self.ball])[-10:]
        if k >= 1.0:
            self.flight = None
            if b == tuple(self.map["drain"]) or b[1] > 194:
                self.ball, self.trail = None, []
            elif getattr(self, "queue", []):
                self.next_leg()
            elif rest:
                self.rest()

    # --- the picture --------------------------------------------------------------------------------------
    def xy(self, at):
        return PAD + at[0] / 100.0 * (WIDE - 2 * PAD), PAD + at[1] / 200.0 * (TALL - 2 * PAD)

    def flipper(self, d, flip, side, up):
        """A flipper bat: a fat round end at the pivot tapering to a small round tip, swung up when it flips."""
        px, py = self.xy(flip["pivot"])
        tx, ty = self.xy(flip["tip"])
        if up:                                         # swing the tip up about the pivot
            turn = math.radians(-52 if side == "left" else 52)
            dx, dy = tx - px, ty - py
            tx, ty = px + dx * math.cos(turn) - dy * math.sin(turn), py + dx * math.sin(turn) + dy * math.cos(turn)
        big, small = 15, 7
        angle = math.atan2(ty - py, tx - px)
        nx, ny = -math.sin(angle), math.cos(angle)
        body = [(px + nx * big, py + ny * big), (tx + nx * small, ty + ny * small),
                (tx - nx * small, ty - ny * small), (px - nx * big, py - ny * big)]
        fill = (255, 247, 214)
        for pts, grow in ((body, 3), (body, 0)):       # outline, then the bat
            colour = (20, 20, 20) if grow else fill
            d.polygon(pts, fill=colour, outline=(20, 20, 20), width=3 if grow else 1)
        for (cx, cy), r in (((px, py), big), ((tx, ty), small)):
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill, outline=(20, 20, 20), width=3)
        d.polygon(body, fill=fill)
        band = 0.45                                    # the rubber: a coral band along the middle
        bx0, by0 = px + (tx - px) * 0.12, py + (ty - py) * 0.12
        bx1, by1 = px + (tx - px) * 0.92, py + (ty - py) * 0.92
        d.line([(bx0, by0), (bx1, by1)], fill=(242, 97, 90), width=int(small * 2 * band) + 2)
        d.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(20, 20, 20))

    def draw(self):
        self.tick()
        im = Image.new("RGB", (WIDE, TALL), (6, 10, 28))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((PAD - 8, PAD - 8, WIDE - PAD + 8, TALL - PAD + 8), 26, fill=BOARD, outline=EDGE, width=4)
        m = self.map
        for tri in m.get("slings", []):
            d.polygon([self.xy(p) for p in tri], outline=EDGE, width=3)
        for pop in m.get("pops", []):
            x, y = self.xy(pop)
            d.ellipse((x - 22, y - 22, x + 22, y + 22), outline=EDGE, width=3)
        if m.get("launch"):
            d.line([self.xy(p) for p in m["launch"]], fill=DIM, width=2)
        now = time.monotonic()
        for side, flip in m["flippers"].items():
            up = self.switches.get("s_flipper_" + side, 0) or now - self.flipped.get(side, 0) < 0.18
            self.flipper(d, flip, side, up)
        for name, lamp in (m.get("lights") or {}).items():
            x, y = self.xy(lamp["at"])
            color = self.lights.get(name, (0, 0, 0))
            lit = max(color) > 20
            r = 13 if lamp.get("big") else 8
            if lit:
                d.ellipse((x - r - 4, y - r - 4, x + r + 4, y + r + 4), fill=tuple(c // 3 for c in color))
            d.ellipse((x - r, y - r, x + r, y + r), fill=color if lit else (36, 48, 92), outline=INK if lit else DIM, width=2)
            d.text((x + r + 3, y - 7), lamp.get("name", ""), font=self.font, fill=INK if lit else DIM)
        for name, spot in (m.get("switches") or {}).items():
            x, y = self.xy(spot["at"])
            hot = self.switches.get(name, 0) or now - self.flash.get(name, 0) < 0.35
            d.rectangle((x - 6, y - 6, x + 6, y + 6), fill=(255, 219, 77) if hot else None, outline=INK if hot else DIM, width=2)
        for n, p in enumerate(self.trail):
            x, y = self.xy(p)
            r = 2 + n // 2
            d.ellipse((x - r, y - r, x + r, y + r), fill=(120, 130, 160))
        if self.ball:
            x, y = self.xy(self.ball)
            d.ellipse((x - 10, y - 10, x + 10, y + 10), fill=(225, 228, 236), outline=(20, 20, 20), width=2)
        d.text((PAD + 4, PAD - 2), self.note, font=self.big, fill=INK)
        if now < self.shaking:                      # the shaker motor: say so, and shake the picture
            d.rounded_rectangle((WIDE - PAD - 150, PAD - 2, WIDE - PAD - 4, PAD + 28), 10, fill=(242, 97, 90))
            d.text((WIDE - PAD - 138, PAD + 1), "SHAKER", font=self.big, fill=(20, 20, 20))
            jolt = 4 if self.frames % 2 else -4
            im = im.transform(im.size, Image.AFFINE, (1, 0, jolt, 0, 1, -jolt // 2))
        self.frames += 1
        return im


async def game_link(reader, writer, field):
    """One MPF connection: say hello, ask for every device and switch change, follow them."""
    def send(command, **params):
        writer.write((encode_command_string(command, **params) + "\n").encode())

    field.note = "game connected"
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
    field.note = "game ended"
    field.over = True


async def web(reader, writer, field):
    request = (await reader.readline()).decode(errors="replace")
    while (await reader.readline()).strip():
        pass
    if " /stream" in request:
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: multipart/x-mixed-replace; boundary=f\r\n\r\n")
        try:
            while True:
                data = field.jpeg
                writer.write(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(data) + data + b"\r\n")
                await writer.drain()
                await asyncio.sleep(1 / FPS)
        except (ConnectionError, asyncio.CancelledError):
            pass
    else:
        page = (b"<body style='margin:0;background:#060a1c;display:flex;justify-content:center'>"
                b"<img src='/stream' style='height:100vh'></body>")
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: %d\r\n\r\n" % len(page) + page)
    try:
        await writer.drain()
        writer.close()
    except ConnectionError:
        pass


async def run(args):
    field = Field(args.game)
    field.over = False
    field.jpeg = b""
    out = pathlib.Path(args.record).resolve() if args.record else None
    if out:
        (out / "pf").mkdir(parents=True, exist_ok=True)
    await asyncio.start_server(lambda r, w: game_link(r, w, field), "127.0.0.1", args.port)
    await asyncio.start_server(lambda r, w: web(r, w, field), "127.0.0.1", args.web)
    print("playfield view: http://localhost:%d (MPF connects on %d)" % (args.web, args.port), flush=True)
    quiet = 0
    while True:
        im = field.draw()
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
        field.jpeg = buf.getvalue()
        if out and field.note != "waiting for the game":
            (out / "pf" / ("%d.jpg" % int(time.time() * 1000))).write_bytes(field.jpeg)
        if field.over:
            quiet += 1
            if out and quiet > FPS:
                break
        await asyncio.sleep(1 / FPS)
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
    parser.add_argument("--port", type=int, default=5052)
    parser.add_argument("--web", type=int, default=8052)
    try:
        asyncio.run(run(parser.parse_args()))
    except KeyboardInterrupt:
        sys.exit(0)
