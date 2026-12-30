"""Host tests for the Pico control loop: fake hardware, fake clock, real follower_bot.main()."""
import importlib
import sys
import types

import pytest

ENABLE_PIN, MODE_PIN = 6, 7
EYE_HOR, EYE_VER, NECK_HOR = 10, 11, 13


class _Stop(BaseException):
    """Ends main() after the scripted time. BaseException, so main() does not swallow it."""


class Bot:
    """follower_bot with fake `machine`, clock and input."""

    def __init__(self, monkeypatch):
        self.now = 0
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
        monkeypatch.setattr(self.fb, "monotonic_ms", lambda: self.now)
        monkeypatch.setattr(self.fb, "time", types.SimpleNamespace(sleep=self._sleep))
        monkeypatch.setattr(self.fb.logger, "exception", lambda msg, *a: self.errors.append(msg))
        self.fb.random.seed(1)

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
