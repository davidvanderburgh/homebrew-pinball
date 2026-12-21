"""The emulated board, in a process of its own (see pincore/stock.py).

The emulator needs a whole processor core: sharing MPF's process made every coil answer most of a
second late. So it runs here, and talks to two things:

    MPF (stock.py), over a pipe     switches in; coil pins, lamp levels and the display's keys out
    the display (core/stockview)    a socket on this PC: the picture and the sound out, keys in

Every message to or from the display is one letter, a 4-byte length and that many bytes.

    to it:    C  where the picture goes (JSON)      F  a frame: width, height, RGB
              A  sound it asked for, 16-bit stereo at 44100
    from it:  K  a key went down or up (JSON)        N  how many frames of sound it has room for
              Q  back to the new game
"""
import collections
import json
import os
import socket
import struct
import threading
import time
from pathlib import Path

PORT = 5061                 # PINBALL_STOCK_PORT changes it


def save(emu, last):
    """The old board's memory (settings, audits, high scores), kept as the board keeps it: a machine
    is switched off at the wall, so it is written whenever it has changed, not at the end."""
    from pinheck_emu.run import NVRAM
    now = [bytes(emu.pic.i2c_devices[0x50].data), bytes(emu.link.eeprom)]
    if now == last:
        return last
    folder = Path(emu.nvram)
    folder.mkdir(parents=True, exist_ok=True)
    for (name, _), data in zip(NVRAM, now):
        new = folder / (name + ".new")
        new.write_bytes(data)
        os.replace(new, folder / name)
    return now


def real_balls(emu):
    """Real balls close real switches: the emulator's stand-in balls are taken out."""
    balls = emu.balls
    if not balls:
        return
    if balls._tick in emu.pic.on_ms:
        emu.pic.on_ms.remove(balls._tick)
    balls._show = lambda: None
    for switch in list(balls.trough) + [balls.shooter_sw]:
        emu.board.set(switch, False)
    if balls.ready_bit is not None:
        emu.board.cabinet.discard(balls.ready_bit)
    emu.balls = None


class Display:
    """The socket core/stockview connects to."""

    def __init__(self, emu, picture, tell, port):
        self.emu, self.picture, self.tell = emu, picture, tell
        self.client = None
        self.closed = False
        self.server = socket.socket()
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("127.0.0.1", port))
        self.server.listen(1)
        threading.Thread(target=self._serve, name="stock-display", daemon=True).start()

    def _serve(self):
        while not self.closed:
            try:
                client, _ = self.server.accept()
            except OSError:
                return
            client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.client = client
            lock = threading.Lock()

            def send(kind, body, client=client, lock=lock):
                with lock:
                    client.sendall(kind + struct.pack("<I", len(body)) + body)
            threading.Thread(target=self._frames, args=(client, send), name="stock-frames", daemon=True).start()
            try:
                send(b"C", json.dumps(self.picture).encode())
                while True:
                    head = self._read(client, 5)
                    body = self._read(client, struct.unpack("<I", head[1:])[0])
                    kind = head[:1]
                    if kind == b"N":
                        frames = min(struct.unpack("<I", body)[0], 44100)
                        send(b"A", self.emu.sound.mix(frames).tobytes())
                    elif kind == b"K":
                        key = json.loads(body)
                        self.tell(("key", str(key["key"]), bool(key["down"])))
                    elif kind == b"Q":
                        self.tell(("leave",))
            except (OSError, ValueError, KeyError, struct.error):
                pass
            finally:
                self.client = None
                client.close()
                self.tell(("gone",))

    @staticmethod
    def _read(client, count):
        data = b""
        while len(data) < count:
            more = client.recv(count - len(data))
            if not more:
                raise OSError("the display went away")
            data += more
        return data

    def _frames(self, client, send):
        last = None
        emu = self.emu
        while self.client is client:
            try:        # no lock: the emulator's thread holds it nearly all the time, and a torn frame lasts 1/30 s
                image = emu.av.frame(emu.pic.millis if emu.pic.millis_addr else 0)
                raw = image.tobytes()
            except Exception:                           # noqa: BLE001  the picture changed under us: next time
                raw = last
            if raw != last:
                last = raw
                try:
                    send(b"F", struct.pack("<HH", *image.size) + raw)
                except OSError:
                    return
            time.sleep(1 / 30)


def host(conn, card, data, virtual, pins, cabinet, picture, volume, port):
    """Run until MPF says stop or goes away.

    pins: {port letter: [(mask, coil number)]}; cabinet: the cabinet inputs MPF will name, as numbers.
    To MPF: ("ready", title, their switches) ("edges", [(ms, coil, on)], ms) ("lamps", levels)
            ("key", name, down) ("leave",) ("gone",) ("error", text) ("speed", share of real time)
    From it: ("sw", key, closed) ("drain",) ("volume", level) ("stop",)
    """
    try:
        from pinheck_emu.machine import Machine
        emu = Machine(card, nvram=os.path.join(data, "nvram"), cache_dir=data)
    except Exception as e:                              # noqa: BLE001
        conn.send(("error", "%s: %s" % (type(e).__name__, e)))
        return
    game = emu.game or {}
    theirs = []                                 # what the stand-in balls close, for a desk PC
    if virtual and emu.balls:
        theirs = [("m", n) for n in game.get("trough", ())] + [("m", game.get("shooter")), ("c", game.get("ready"))]
    else:
        real_balls(emu)
    for number in cabinet:
        emu.board.names["c%d" % number] = number
    edges = collections.deque()

    def pin(letter, old, new):                  # on the emulator's thread
        changed = old ^ new
        for mask, number in pins[letter]:
            if changed & mask:
                edges.append((emu.pic.millis, number, bool(new & mask)))
    emu.pic.watch("".join(pins), pin)
    emu.sound.master = volume
    out = threading.Lock()

    def tell(message):
        with out:
            try:
                conn.send(message)
            except (OSError, ValueError):
                pass
    display = Display(emu, picture, tell, port)
    tell(("ready", emu.title, theirs))
    emu.start()
    saved, lamps = None, None
    next_lamps = next_save = next_time = 0.0
    next_speed = time.monotonic() + 30
    try:
        while True:
            while conn.poll(0.001):
                message = conn.recv()
                what = message[0]
                if what == "sw":
                    (emu.press if message[2] else emu.release)(message[1])
                elif what == "drain":
                    emu.drain()
                elif what == "volume":
                    emu.sound.master = message[1]
                elif what == "stop":
                    return
            now = emu.pic.millis if emu.pic.millis_addr else 0
            wall = time.monotonic()
            if edges:
                batch = []
                while edges:
                    batch.append(edges.popleft())
                tell(("edges", batch, now))
            elif wall >= next_time:
                next_time = wall + 0.01
                tell(("edges", [], now))
            if wall >= next_lamps:
                next_lamps = wall + 0.033
                levels = [round(v, 2) for v in emu.lamps.level]
                if levels != lamps:
                    lamps = levels
                    tell(("lamps", levels))
                if emu.error:
                    tell(("error", emu.error))
                    return
            if wall >= next_speed:
                next_speed = wall + 300
                tell(("speed", emu.speed))
            if wall >= next_save:
                next_save = wall + 10
                saved = save(emu, saved)
    except (EOFError, OSError):
        pass                                    # MPF went away
    finally:
        display.closed = True
        display.server.close()
        emu.stop()
        save(emu, saved)
