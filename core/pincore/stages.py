"""Stage types an episode can be built from, so an episode is mostly a list.

    from pincore.stages import collect, each, order, rush, hurry, norepeat, finish

    class Shopping(StagedMode):
        stages = (collect("FILL THE CART", "SHOOT THE RAMP OR THE LOOP", ("ramp", "loop"), need=3),
                  (hurry("THE SALE", "THE SAUCER BEFORE IT ENDS", "saucer"),
                   rush("BARGAIN BIN", "EVERY SHOT COUNTS", EVERY, seconds=20)),
                  finish("CHECK OUT", "THE SCOOP TO PAY", "scoop"))

Each call returns a Stage class. A tuple of them in `stages` is a pool: one is drawn per play.
"""
from pincore.staged import Stage


def _stage(base, title, goal, **more):
    return type(title.title().replace(" ", "").replace("'", ""), (base,), dict(more, title=title, goal=goal))


class _Collect(Stage):
    shots, need, points = (), 3, 1000000

    def start(self):
        self.made = 0
        self.light(*self.shots)

    def shot(self, name):
        if name not in self.shots:
            return
        self.made += 1
        self.build(self.points)
        self.pay(self.points // 5)
        left = self.need - self.made
        if left <= 0:
            self.done()
        else:
            self.say(goal="%s  -  %d MORE" % (self.goal, left))


class _Each(Stage):
    shots, points = (), 1200000

    def start(self):
        self.left = list(self.shots)
        self.light(*self.left)

    def shot(self, name):
        if name not in self.left:
            return
        self.left.remove(name)
        self.build(self.points)
        self.pay(self.points // 5)
        self.light(*self.left)
        if not self.left:
            self.done()
        else:
            self.say(goal="%s  -  %d LEFT" % (self.goal, len(self.left)))


class _Order(Stage):
    shots, points = (), 1200000

    def start(self):
        self.at = 0
        self.light(self.shots[0])

    def shot(self, name):
        if name != self.shots[self.at]:
            return
        self.at += 1
        self.build(self.points * self.at)             # each one in the row is worth more
        self.pay(self.points // 5)
        if self.at >= len(self.shots):
            self.done()
        else:
            self.light(self.shots[self.at])
            self.say(goal="%s  -  %d OF %d" % (self.goal, self.at + 1, len(self.shots)))


class _NoRepeat(Stage):
    shots, need, points = (), 4, 1200000

    def start(self):
        self.made, self.last = 0, None
        self.light(*self.shots)

    def shot(self, name):
        if name not in self.shots:
            return
        if name == self.last:
            self.mode.value //= 2
            self.say(goal="NOT THE SAME SHOT TWICE! VALUE HALVED")
            self.trouble()
            return
        self.last = name
        self.made += 1
        self.build(self.points)
        self.pay(self.points // 5)
        self.light(*(s for s in self.shots if s != name))
        if self.made >= self.need:
            self.done()
        else:
            self.say(goal="%s  -  %d MORE" % (self.goal, self.need - self.made))


class _Rush(Stage):
    shots, points = (), 800000

    def start(self):
        self.light(*self.shots)

    def shot(self, name):
        if name in self.shots:
            self.build(self.points)
            self.pay(self.points // 5)


class _Hurry(Stage):
    target, top, floor = "", 8000000, 2000000

    def start(self):
        self.worth = self.top
        self.light(self.target)
        self.say(stat="WORTH %s" % format(self.worth, ","))

    def tick(self, left):
        drop = (self.top - self.floor) // max(1, self.seconds)
        self.worth = max(self.floor, self.worth - drop)
        self.say(stat="WORTH %s" % format(self.worth, ","))

    def shot(self, name):
        if name == self.target:
            self.build(self.worth)
            self.pay(self.worth // 5)
            self.done()

    def timeout(self):
        self.build(self.floor)
        self.trouble()
        self.done()


class _Finish(Stage):
    target, times = "", 2

    def start(self):
        self.light(self.target)
        self.say(stat="PAYS %dX" % self.times)

    def shot(self, name):
        if name == self.target:
            self.mode.win(self.mode.value * self.times)


class _Park(Stage):
    """Lock balls to start a multiball. The locks are VIRTUAL: nothing on the playfield keeps a ball.

    Each listed shot is lit; a ball made there is counted as locked and comes straight back out as it
    always does. With `need` locked the mode's multiball starts (on `<mode>_multiball_start`) and serves
    its balls from the trough. Locks made are kept through a drain, as the episode's place is. For the
    display: player values locks_state ("shot:1,shot:0", 1 for a lock made there) and locks_need.
    """
    shots, need, points = (), 2, 3000000

    def start(self):
        self.memory.setdefault("locked", [])
        self._show()

    def _open(self):
        return [shot for shot in self.shots if shot not in self.memory["locked"]]

    def _show(self):
        self.light(*self._open())
        self.mode.player["locks_state"] = ",".join("%s:%d" % (shot, shot in self.memory["locked"]) for shot in self.shots)
        self.mode.player["locks_need"] = self.need

    def shot(self, name):
        locked = self.memory["locked"]
        if name not in self._open() or len(locked) >= self.need:
            return
        locked.append(name)
        self.jackpot(self.points)
        self._show()
        if len(locked) >= self.need:
            self.light()
            self.say(goal="LOCKED  -  HERE THEY COME")
            self.mode.delay.add(1500, self._go, "park_go")       # a moment to see the last lock land
        else:
            left = self.need - len(locked)
            self.say(goal="%d LOCKED  -  %d MORE: THE %s" % (len(locked), left, " OR THE ".join(s.upper() for s in self._open())))

    def _go(self):
        self.mode.player["locks_state"] = ""
        self.mode.machine.events.post("%s_multiball_start" % self.mode.name)
        self.done()


def park(title, goal, shots, need=None, points=3000000):
    """Lock `need` balls (virtual locks) at these shots, one each, to start the mode's multiball."""
    return _stage(_Park, title, goal, shots=tuple(shots), need=need or len(shots), points=points)

def collect(title, goal, shots, need=3, points=1000000, seconds=0):
    """Make `need` of these shots, any of them, repeats allowed."""
    return _stage(_Collect, title, goal, shots=tuple(shots), need=need, points=points, seconds=seconds)


def each(title, goal, shots, points=1200000, seconds=0):
    """Make every one of these shots once."""
    return _stage(_Each, title, goal, shots=tuple(shots), points=points, seconds=seconds)


def order(title, goal, shots, points=1200000):
    """Make these shots in this order; each is worth more than the last."""
    return _stage(_Order, title, goal, shots=tuple(shots), points=points)


def norepeat(title, goal, shots, need=4, points=1200000):
    """Make `need` shots, never the same one twice running, or the value halves."""
    return _stage(_NoRepeat, title, goal, shots=tuple(shots), need=need, points=points)


def rush(title, goal, shots, seconds=20, points=800000):
    """As many of these shots as you can before the clock runs out."""
    return _stage(_Rush, title, goal, shots=tuple(shots), seconds=seconds, points=points)


def hurry(title, goal, target, seconds=15, top=8000000, floor=2000000):
    """One shot whose worth falls every second; the clock running out gives the least."""
    return _stage(_Hurry, title, goal, target=target, seconds=seconds, top=top, floor=floor)


def finish(title, goal, target, times=2):
    """The last stage: one shot pays the episode's value `times` over and wins it."""
    return _stage(_Finish, title, goal, target=target, times=times)
