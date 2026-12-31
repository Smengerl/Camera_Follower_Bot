"""Eye contact: every few seconds the eyes look aside for a moment, as people do (#34)."""
from . import tuning


class Contact:
    def __init__(self, randint):
        self._randint = randint
        self.restart(0)

    def restart(self, now_ms):
        """A face has just been found."""
        self._away_ms = now_ms + self._randint(tuning.EYE_CONTACT_MIN_MS, tuning.EYE_CONTACT_MAX_MS)
        self._back_ms = 0
        self._aside = (0, 0)

    def aside(self, now_ms):
        """(yaw, pitch) by which to look past the face now; (0, 0) most of the time."""
        if now_ms >= self._away_ms:
            side = self._randint(0, 1) * 2 - 1
            self._aside = (side * tuning.LOOK_AWAY_DEG, -self._randint(0, tuning.LOOK_AWAY_DEG // 2))
            self._back_ms = now_ms + tuning.LOOK_AWAY_MS
            self._away_ms = self._back_ms + self._randint(tuning.EYE_CONTACT_MIN_MS, tuning.EYE_CONTACT_MAX_MS)
        return self._aside if now_ms < self._back_ms else (0, 0)
