"""Servo test (HOLD): every servo to its limits and back, one position after the other."""
from . import tuning


def _positions():
    positions = []
    first = {name: tuning.default(name) for name in tuning.SERVOS}
    previous = None
    for name in ("neck_hor", "neck_ver", "lid_left", "lid_right"):
        low, high, _ = tuning.LIMITS[name]
        if previous:
            first = {previous: tuning.default(previous)}
        first[name] = low
        positions += [first, {name: high}]
        previous = name
    hor, ver = tuning.LIMITS["eyes_hor"], tuning.LIMITS["eyes_ver"]
    positions += [{previous: tuning.default(previous), "eyes_ver": ver[0], "eyes_hor": hor[0]},
                  {"eyes_ver": ver[1]}, {"eyes_hor": hor[1]}, {"eyes_ver": ver[0]}]
    return positions


class Sweep:
    def __init__(self):
        self.restart()

    def restart(self):
        self._index = -1
        self._since_ms = None

    def step(self, now_ms):
        """The angles to write now; empty while the current position is being held."""
        if self._since_ms is not None and now_ms - self._since_ms < tuning.SWEEP_DELAY_MS:
            return {}
        positions = _positions()
        self._index = (self._index + 1) % len(positions)
        self._since_ms = now_ms
        return positions[self._index]
