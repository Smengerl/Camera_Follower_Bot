"""Looking around without a face: a new direction every so often."""
from . import tuning


class Idle:
    def __init__(self, randint):
        self._randint = randint
        self.restart(0)

    def restart(self, first_look_ms):
        self._next_look_ms = first_look_ms

    def step(self, now_ms):
        """(yaw, pitch) to look at from now on, or None while the last one holds."""
        if now_ms < self._next_look_ms:
            return None
        self._next_look_ms = now_ms + self._randint(tuning.IDLE_GAZE_MIN_MS, tuning.IDLE_GAZE_MAX_MS)
        return (self._randint(-tuning.IDLE_GAZE_HOR, tuning.IDLE_GAZE_HOR),
                self._randint(-tuning.IDLE_GAZE_VER, tuning.IDLE_GAZE_VER))
