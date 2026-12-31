"""The robot on this computer: the Pico's own app with stand-ins for servos, clock and serial line.

A MockRobot is used in place of the serial port, so SerialManager talks to it like to the real board.
"""
import logging
import random
import sys
import time
from collections import deque
from pathlib import Path

PICO_DIR = str(Path(__file__).resolve().parents[2] / "rpi_pico_code")
if PICO_DIR not in sys.path:
    sys.path.insert(0, PICO_DIR)  # the Pico modules import each other by bare name, as on the device

from app import App  # noqa: E402
from behaviour import tuning  # noqa: E402
from link import Link  # noqa: E402
from remote_logger import CustomFormatter  # noqa: E402

from camera_follower_bot.sim.servo import Servos  # noqa: E402


class _Clock:
    """Virtual milliseconds: sleep() passes them at once, MockRobot.run() lets real time catch up."""

    def __init__(self):
        self.ms = 0

    def ticks_ms(self):
        return self.ms

    def ticks_diff(self, end, start):
        return end - start

    def sleep(self, seconds):
        self.ms += int(round(seconds * 1000))


class _Hardware:
    """What the robot program sees of its hardware; the servos behind it take time to get there.

    Always switched on, never in HOLD."""

    def __init__(self, clock):
        self.clock = clock
        self.pose = {name: tuning.default(name) for name in tuning.SERVOS}  # commanded
        self.servos = Servos(self.pose)
        self.relaxed = False

    def is_hold(self):
        return False

    def is_enabled(self):
        return True

    def led_toggle(self):
        pass

    def write(self, pose):
        for name, angle in pose.items():
            self.pose[name] = tuning.clamp(name, angle)
            self.servos.command(self.clock.ms, name, self.pose[name])
        self.relaxed = False

    def angles(self):
        return tuple(self.pose[name] for name in tuning.SERVOS)

    def relax(self):
        for name in tuning.SERVOS:
            self.servos.command(self.clock.ms, name, None)
        self.relaxed = True


class _Stdin:
    def __init__(self):
        self.data = bytearray()

    def read(self, size):
        data = bytes(self.data[:size])
        del self.data[:size]
        return data


class _Link(Link):
    def __init__(self, stdin, emit):
        super().__init__(stream=stdin, ready=lambda: bool(stdin.data))
        self.send = emit


class _LogToLink(logging.Handler):
    def __init__(self, emit):
        super().__init__()
        self.setFormatter(CustomFormatter("%(message)s"))
        self._emit = emit

    def emit(self, record):
        self._emit(self.format(record))


class MockRobot:
    """No thread: every access to the port first runs the cycles that are due by then."""

    is_open = True

    def __init__(self, clock=time.monotonic, randint=random.randint):
        self._time = clock
        self._started = clock()
        self.clock = _Clock()
        self.hw = _Hardware(self.clock)
        self._stdin = _Stdin()
        self._pending = deque()  # (virtual ms, bytes) the robot has printed
        self._received = bytearray()  # arrived at the host, not read yet
        self.app = App(self.hw, _Link(self._stdin, self._print), self.clock, randint)
        handler = _LogToLink(self._print)  # on the Pico the log goes to the serial line too
        for name in ("app", "link"):
            logger = logging.getLogger(name)
            logger.handlers = [handler]
            logger.propagate = False

    def _print(self, line):
        self._pending.append((self.clock.ms, (line + "\r\n").encode()))

    def _now_ms(self):
        return int(round((self._time() - self._started) * 1000))

    def run(self):
        now = self._now_ms()
        while self.clock.ms <= now:
            self.app.tick()

    def actual_angles(self):
        """Where the servos are now, which lags behind what the status line reports."""
        self.run()
        self.hw.servos.advance(self._now_ms())
        return self.hw.servos.angles()

    # --- the part of serial.Serial that SerialManager uses ---

    def write(self, data):
        self.run()
        self._stdin.data += data

    @property
    def in_waiting(self):
        self.run()
        now = self._now_ms()
        while self._pending and self._pending[0][0] <= now:  # the robot runs up to one cycle ahead
            self._received += self._pending.popleft()[1]
        return len(self._received)

    def read(self, size):
        data = bytes(self._received[:size])
        del self._received[:size]
        return data

    def close(self):
        self.is_open = False
