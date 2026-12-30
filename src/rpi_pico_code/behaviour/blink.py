"""Blinking at random intervals."""
from . import tuning


class Blink:
    def __init__(self, randint):
        self._randint = randint
        self._next_ms = None

    def due(self, now_ms):
        """True if it is time to blink; the next blink is then scheduled."""
        if self._next_ms is not None and now_ms <= self._next_ms:
            return False
        self._next_ms = now_ms + self._randint(tuning.MIN_BLINK_WAIT_MS, tuning.MAX_BLINK_WAIT_MS)
        return True
