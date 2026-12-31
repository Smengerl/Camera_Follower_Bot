"""Looking around without a face: a new direction every so often, small glances around it in between."""
from . import tuning


class Idle:
    def __init__(self, randint):
        self._randint = randint
        self.restart(0)

    def restart(self, first_look_ms):
        self._next_look_ms = first_look_ms
        self._next_glance_ms = None  # not before the first look
        self._direction = (0, 0)

    def step(self, now_ms):
        """(yaw, pitch) to look at from now on, or None while the last one holds."""
        if now_ms >= self._next_look_ms:
            self._next_look_ms = now_ms + self._randint(tuning.IDLE_GAZE_MIN_MS, tuning.IDLE_GAZE_MAX_MS)
            self._wait_for_a_glance(now_ms)
            self._direction = (self._randint(-tuning.IDLE_GAZE_HOR, tuning.IDLE_GAZE_HOR),
                               self._randint(-tuning.IDLE_GAZE_VER, tuning.IDLE_GAZE_VER))
            return self._direction
        if tuning.IDLE_GLANCE_DEG and self._next_glance_ms is not None and now_ms >= self._next_glance_ms:
            self._wait_for_a_glance(now_ms)
            return tuple(angle + self._randint(-tuning.IDLE_GLANCE_DEG, tuning.IDLE_GLANCE_DEG)
                         for angle in self._direction)
        return None

    def _wait_for_a_glance(self, now_ms):
        self._next_glance_ms = now_ms + self._randint(tuning.IDLE_GLANCE_MIN_MS, tuning.IDLE_GLANCE_MAX_MS)
