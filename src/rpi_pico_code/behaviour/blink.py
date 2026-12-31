"""Blinking at random intervals, without ever stopping the loop."""
from . import tuning


class Blink:
    def __init__(self, randint):
        self._randint = randint
        self._next_ms = None
        self._open_again_ms = 0

    def update(self, now_ms):
        """True if a blink starts now."""
        if self._next_ms is not None and now_ms < self._next_ms:
            return False
        self.start(now_ms)
        return True

    def start(self, now_ms):
        """Blink now; the next one of its own comes a random while later."""
        self._open_again_ms = now_ms + tuning.BLINK_TIME_MS
        self._next_ms = now_ms + self._randint(tuning.MIN_BLINK_WAIT_MS, tuning.MAX_BLINK_WAIT_MS)

    def closed(self, now_ms):
        return now_ms < self._open_again_ms
