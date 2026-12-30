"""Runs the Pico program on the host.

Tests reach it only through pins and PWM pulses, the clock and the serial lines. A restructured
program therefore needs a new `_load()` and `_start()` here and no new tests.
"""
import importlib
import random
import sys
import types

ENABLE_PIN, MODE_PIN = 6, 7
EYE_HOR, EYE_VER, LID_LEFT, NECK_HOR, LID_RIGHT, NECK_VER = 10, 11, 12, 13, 14, 15
SERVO_PINS = {EYE_HOR, EYE_VER, LID_LEFT, NECK_HOR, LID_RIGHT, NECK_VER}


class _Stop(BaseException):
    """Ends the program after the scripted time. BaseException, so it does not swallow it."""


def to_angle(pulse_ns):
    return round((pulse_ns / 1000 - 544) * 180 / (2400 - 544), 1)


class Bot:
    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.now = 0  # ms
        self.tick_period = None  # set by wrap_ticks()
        self.levels = {ENABLE_PIN: 1, MODE_PIN: 1}  # enabled, AUTO
        self.writes = []  # (ms, pin, pulse in ns)
        self.pulse = {}  # pin -> latest pulse
        self.relaxed = set()  # pins without a PWM signal after deinit()
        self.relaxed_at_ack = None  # pins already relaxed when ACK_RELAX was sent
        self.acks = []  # (seconds, relaxed pins) of every ACK_RELAX
        self.states = []  # (seconds, state) of every status line
        self.errors = []
        self.stdin = bytearray()  # host -> Pico
        self.stdout = bytearray()  # Pico -> host, without log lines
        self.on_sleep = lambda: None
        self._script = None
        self._fed_at = None
        self._install_machine()
        self._load()

    # --- adapter: the only part that knows the program's modules ---

    def _load(self):
        for name in ("main", "app", "hardware", "link"):  # bind them to this test's fakes
            self.monkeypatch.delitem(sys.modules, name, raising=False)
        self.program = importlib.import_module("main")
        link = importlib.import_module("link")
        patch = self.monkeypatch.setattr
        patch(sys, "stdin", types.SimpleNamespace(buffer=types.SimpleNamespace(read=self._read)))
        patch(link, "select", types.SimpleNamespace(select=self._select))
        patch(link, "print", self._print, raising=False)
        patch(self.program, "time", types.SimpleNamespace(
            ticks_ms=self._ticks_ms, ticks_diff=self._ticks_diff, sleep=self._sleep))
        patch(self.program.logger, "exception", lambda msg, *a: self.errors.append(msg))
        random.seed(1)

    def _start(self):
        self.program.main()

    # --- fake hardware, clock and serial line ---

    def _install_machine(self):
        bot = self

        class Pin:
            IN = OUT = PULL_UP = 0

            def __init__(self, number, *args):
                self.number = number

            def value(self, *args):
                return bot.levels.get(self.number, 1)

        class PWM:
            def __init__(self, pin):
                self.number = pin.number
                self.dead = False
                bot.relaxed.discard(self.number)

            def freq(self, hz):
                pass

            def duty_ns(self, ns):
                assert not self.dead, "a PWM must be created again after deinit()"
                bot.writes.append((bot.now, self.number, ns))
                bot.pulse[self.number] = ns

            def deinit(self):
                self.dead = True
                bot.relaxed.add(self.number)

        self.monkeypatch.setitem(sys.modules, "machine", types.SimpleNamespace(Pin=Pin, PWM=PWM))

    def _ticks_ms(self):
        return self.now % self.tick_period if self.tick_period else self.now

    def _ticks_diff(self, end, start):
        if not self.tick_period:
            return end - start
        half = self.tick_period // 2
        return (end - start + half) % self.tick_period - half

    def _sleep(self, seconds):
        self.on_sleep()
        self.now += max(1, int(seconds * 1000))
        if self.now >= self.stop_ms:
            raise _Stop

    def _select(self, readers, writers, errors, timeout):
        if self._script and self._fed_at != self.now:  # once per cycle, when the program looks
            self._fed_at = self.now
            self.stdin += (self._script(self.now / 1000) or "").encode()
        return (readers if self.stdin else []), [], []

    def _read(self, size):
        assert self.stdin, "read() on an empty stream would block on the Pico"
        data = bytes(self.stdin[:size])
        del self.stdin[:size]
        return data

    def _print(self, line):
        if line == "ACK_RELAX":
            self.relaxed_at_ack = set(self.relaxed)
            self.acks.append((self.now / 1000, set(self.relaxed)))
        elif line.startswith("S:"):
            self.states.append((self.now / 1000, line[2:].split(",")[0]))
        self.stdout += (line + "\r\n").encode()

    # --- what tests use ---

    def wrap_ticks(self, period):
        """Tick counter with MicroPython semantics: wraps at `period`, only ticks_diff is valid."""
        self.tick_period = period

    def run(self, seconds, script=None, expect_errors=False):
        """Run the program until the clock reaches `seconds`; `script(t)` returns the text the host
        sends in the cycle at `t`. True if the program ended by itself."""
        self.stop_ms = seconds * 1000
        self._script, self._fed_at = script, None
        try:
            self._start()
            ended = True
        except _Stop:
            ended = False
        assert expect_errors or not self.errors, self.errors
        return ended

    def state_at(self, seconds):
        """The last state reported up to that time."""
        return [state for t, state in self.states if t <= seconds][-1]

    def first(self, state, after=0):
        """Time of the first report of `state`, or None."""
        return next((t for t, reported in self.states if reported == state and t >= after), None)

    def lines(self):
        return self.stdout.decode().splitlines()

    def history(self, pin):
        """[(seconds, angle)] of every write to the pin."""
        return [(ms / 1000, to_angle(ns)) for ms, written, ns in self.writes if written == pin]

    def angle(self, pin):
        """Last commanded angle; 90, the default, before the first write."""
        return to_angle(self.pulse[pin]) if pin in self.pulse else 90

    def changes(self):
        """Every change of a pulse as "pin ms ns" lines, sorted by pin."""
        last, lines = {}, []
        for ms, pin, ns in sorted(self.writes, key=lambda write: write[1]):  # stable: keeps the time order
            if last.get(pin) != ns:
                last[pin] = ns
                lines.append(f"{pin} {ms} {ns}")
        return lines
