"""Host tests for the Pico control loop: fake hardware, fake clock, real follower_bot.main()."""
import importlib
import sys
import types

import pytest

from rpi_pico_code import protocol

ENABLE_PIN, MODE_PIN = 6, 7
EYE_HOR, EYE_VER, NECK_HOR = 10, 11, 13


class _Stop(BaseException):
    """Ends main() after the scripted time. BaseException, so main() does not swallow it."""


class Bot:
    """follower_bot with fake `machine`, clock and input."""

    def __init__(self, monkeypatch):
        self.now = 0
        self.tick_period = None  # set to make the tick counter wrap, as on MicroPython
        self.levels = {ENABLE_PIN: 1, MODE_PIN: 1}  # enabled, AUTO
        self.pulses = {}  # pin -> pulses written
        self.relaxed = set()
        self.errors = []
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

            def freq(self, hz):
                pass

            def duty_ns(self, ns):
                bot.pulses.setdefault(self.number, []).append(ns)

            def deinit(self):
                bot.relaxed.add(self.number)

        monkeypatch.setitem(sys.modules, "machine", types.SimpleNamespace(Pin=Pin, PWM=PWM))
        monkeypatch.delitem(sys.modules, "follower_bot", raising=False)
        self.fb = importlib.import_module("follower_bot")
        self.monkeypatch = monkeypatch
        monkeypatch.setattr(self.fb, "monotonic_ms", self._ticks_ms)
        monkeypatch.setattr(self.fb, "time", types.SimpleNamespace(sleep=self._sleep))
        monkeypatch.setattr(self.fb.logger, "exception", lambda msg, *a: self.errors.append(msg))
        self.fb.random.seed(1)

    def _ticks_ms(self):
        return self.now % self.tick_period if self.tick_period else self.now

    def wrap_ticks(self, period):
        """Tick counter with MicroPython semantics: wraps at `period`, only ticks_diff/ticks_add are valid."""
        self.tick_period = period
        half = period // 2
        self.monkeypatch.setattr(self.fb, "ticks_diff", lambda end, start: (end - start + half) % period - half,
                                 raising=False)
        self.monkeypatch.setattr(self.fb, "ticks_add", lambda ticks, delta: (ticks + delta) % period, raising=False)

    def _sleep(self, seconds):
        self.now += max(1, int(seconds * 1000))
        if self.now >= self.stop_ms:
            raise _Stop

    def run(self, seconds, script=lambda t, controller: (0, 0, False)):
        """Run main() for `seconds`; `script(t, controller)` stands in for the serial input."""
        self.stop_ms = seconds * 1000
        bot = self
        box = {}

        class Controller(self.fb.ServoController):
            def __init__(self):
                super().__init__()
                box["controller"] = self

        class Reader:
            def read_latest(self):
                return script(bot.now / 1000, box["controller"])

        self.monkeypatch.setattr(self.fb, "ServoController", Controller)
        self.monkeypatch.setattr(self.fb, "InputReader", Reader)
        try:
            self.fb.main()
        except _Stop:
            pass
        assert not self.errors, self.errors
        return box["controller"]


@pytest.fixture
def bot(monkeypatch):
    return Bot(monkeypatch)


def test_relax_command_ends_loop_and_relaxes_all_servos(bot, capsys):
    bot.run(60, lambda t, c: (None, None, True))
    assert bot.now < 1000
    assert bot.relaxed == {10, 11, 12, 13, 14, 15}
    assert "ACK_RELAX" in capsys.readouterr().out


def test_eye_servos_get_a_signal_with_a_centered_face(bot):
    bot.run(3)
    assert EYE_HOR in bot.pulses and EYE_VER in bot.pulses


def test_eye_servos_stay_off_while_disabled_and_start_once_enabled(bot):
    bot.levels[ENABLE_PIN] = 0
    bot.run(3)
    assert EYE_HOR not in bot.pulses and EYE_VER not in bot.pulses

    bot.levels[ENABLE_PIN] = 1
    bot.now = 0
    bot.run(3)
    assert EYE_HOR in bot.pulses and EYE_VER in bot.pulses


def neck_angles(bot, seconds, eye_hor_at):
    """Drive the horizontal eye angle directly and record the neck angle each cycle."""
    seen = []

    def script(t, controller):
        controller.servo_eyes_hor.write(eye_hor_at(t))
        seen.append((t, controller.servo_neck_hor.target))
        return 0, 0, False

    bot.run(seconds, script)
    return seen


def moved_at(seen):
    return next(t for t, angle in seen if angle != 90)


def test_neck_starts_after_the_delay(bot):
    seen = neck_angles(bot, 4, lambda t: 120 if t >= 1.0 else 90)
    assert 2.2 <= moved_at(seen) <= 2.8


def test_neck_delay_restarts_after_a_short_deflection(bot):
    # deflected 1.0-1.5 s (too short), centered, deflected again from 3.0 s
    seen = neck_angles(bot, 6, lambda t: 120 if 1.0 <= t < 1.5 or t >= 3.0 else 90)
    assert 4.2 <= moved_at(seen) <= 4.8


@pytest.mark.parametrize("neck, eye, target", [
    (90, 90, 90),     # centered
    (90, 120, 108),   # head takes 60 % of the gaze direction
    (108, 102, 108),  # same gaze after the head has moved: same target
    (90, 60, 72),     # other side
])
@pytest.mark.parametrize("axis", ["hor", "ver"])
def test_neck_target_is_a_share_of_the_gaze_direction(bot, axis, neck, eye, target):
    controller = bot.fb.ServoController()
    getattr(controller, f"servo_neck_{axis}").write(neck)
    getattr(controller, f"servo_eyes_{axis}").write(eye)
    controller.neck_target()
    assert getattr(controller, f"neck_{axis}_target") == target


def follow_face(bot, axis, ratio):
    """Closed loop with the camera in the eyeball: view = neck * ratio + eye. 10 px per degree."""
    steps = [(2, 90), (22, 125), (42, 150), (62, 100), (82, 90)]  # (until second, face direction)
    seen = []

    def script(t, controller):
        neck = getattr(controller, f"servo_neck_{axis}").target
        eye = getattr(controller, f"servo_eyes_{axis}").target
        face = next((f for until, f in steps if t < until), 90)
        if axis == "ver":
            face = 90 + (face - 90) * 0.6
        offset = int((90 + ratio * (neck - 90) + (eye - 90) - face) * 10)
        seen.append((t, neck))
        return (offset, 0, False) if axis == "hor" else (0, -offset, False)

    bot.run(82, script)
    return {end: [neck for t, neck in seen if end - 6 <= t < end] for end in (22, 42, 62, 82)}


@pytest.mark.parametrize("ratio", [0.6, 1.0, 1.6])
@pytest.mark.parametrize("axis", ["hor", "ver"])
def test_neck_settles_without_swinging(bot, axis, ratio):
    for end, necks in follow_face(bot, axis, ratio).items():
        assert max(necks) - min(necks) <= 5, f"swinging before {end} s: {necks}"


def test_head_follows_the_face_partially(bot):
    final = {end: necks[-1] for end, necks in follow_face(bot, "hor", 1.0).items()}
    assert 100 <= final[22] <= 120   # face at 125
    assert 117 <= final[42] <= 137   # face at 150
    assert 88 <= final[62] <= 108    # face at 100


def test_loop_survives_tick_counter_wraparound(bot):
    bot.wrap_ticks(2 ** 14)  # wraps every 16 s instead of days
    cycles, blinks = [], []
    bot.monkeypatch.setattr(bot.fb.ServoController, "blink_eyes", lambda self: blinks.append(bot.now / 1000))

    def script(t, controller):
        cycles.append(t)
        return 0, 0, False

    bot.run(120, script)
    assert cycles[-1] > 119 and max(b - a for a, b in zip(cycles, cycles[1:])) < 1, "loop stalled"
    assert blinks[-1] > 114 and max(b - a for a, b in zip(blinks, blinks[1:])) < 6, "blinking stopped"


@pytest.mark.parametrize("start", [14.0, 15.0, 15.5, 16.0])  # around the wrap at 16.384 s
def test_neck_delay_across_tick_counter_wraparound(bot, start):
    bot.wrap_ticks(2 ** 14)
    seen = neck_angles(bot, start + 4, lambda t: 120 if t >= start else 90)
    assert start + 1.2 <= moved_at(seen) <= start + 1.8


def test_tick_wraparound_during_a_cycle_does_not_stall_the_loop(bot):
    bot.wrap_ticks(2 ** 14)
    bot.now = 2 ** 14 - 600  # the counter wraps while the first cycle is blinking
    cycles = []

    def script(t, controller):
        cycles.append(t)
        return 0, 0, False

    bot.run(30, script)
    assert cycles[-1] > 29 and max(b - a for a, b in zip(cycles, cycles[1:])) < 1


def status_lines(out):
    return [protocol.decode_status(line) for line in out.splitlines() if line.startswith("S:")]


@pytest.mark.parametrize("mode_level, enable_level, state", [
    (1, 1, "tracking"),
    (1, 0, "off"),
    (0, 1, "hold"),
])
def test_status_is_reported_in_every_mode(bot, capsys, mode_level, enable_level, state):
    bot.levels[MODE_PIN], bot.levels[ENABLE_PIN] = mode_level, enable_level
    bot.run(30)
    lines = status_lines(capsys.readouterr().out)
    assert len(lines) >= 2 and all(line[0] == state for line in lines)
    assert lines[-1][1][0] == 90  # eyes horizontal


@pytest.mark.parametrize("mode_level, enable_level", [(1, 0), (0, 1)])
def test_relax_is_answered_while_disabled_and_in_hold(bot, capsys, mode_level, enable_level):
    bot.levels[MODE_PIN], bot.levels[ENABLE_PIN] = mode_level, enable_level
    bot.run(60, lambda t, c: (None, None, True) if t > 2 else (None, None, None))
    assert bot.now < 30000
    assert "ACK_RELAX" in capsys.readouterr().out


def test_an_unfinished_line_does_not_stall_the_loop(bot):
    stdin = bytearray(b"12,")

    class Stdin:
        def read(self, size):
            assert stdin, "read() on an empty stream would block on the Pico"
            chunk = bytes(stdin[:size])
            del stdin[:size]
            return chunk

    cycles = []
    real_reader = bot.fb.InputReader
    bot.monkeypatch.setattr(bot.fb, "InputReader",
                            lambda: real_reader(stream=Stdin(), ready=lambda: cycles.append(bot.now) or bool(stdin)))
    bot.stop_ms = 3000
    try:
        bot.fb.main()
    except _Stop:
        pass
    assert cycles[-1] > 2500 and not bot.errors
