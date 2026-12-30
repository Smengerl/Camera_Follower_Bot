"""A simulated robot behind the real SerialManager, on a clock the test sets."""
import types

from camera_follower_bot import serial_manager as sm
from camera_follower_bot.sim import loop


class SimClock:
    def __init__(self, monkeypatch, randint=lambda low, high: 3000):
        self.now = 0.0  # seconds
        monkeypatch.setattr(sm, "time", types.SimpleNamespace(time=lambda: 1000 + self.now,
                                                              sleep=self._sleep))
        self.manager = loop.simulated_manager(clock=lambda: self.now, randint=randint)
        self.manager.connect()

    def _sleep(self, seconds):
        self.now += seconds
