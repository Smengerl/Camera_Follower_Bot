"""Neck: after the eyes have been off centre for a while, the head takes over part of the gaze."""
from . import tuning


def _towards(angle, goal, step):
    if abs(goal - angle) <= step:
        return goal
    return angle + step if goal > angle else angle - step


class Neck:
    def __init__(self, now_ms):
        self.hor = tuning.default("neck_hor")
        self.ver = tuning.default("neck_ver")
        self.goal_hor = 90
        self.goal_ver = 90
        self._moved_ms = now_ms
        self._off_centre_since = None

    def place(self, now_ms, hor, ver):
        """The head is here now, moved by someone else, and shall stay."""
        self.hor, self.ver = hor, ver
        self.goal_hor, self.goal_ver = hor, ver
        self._moved_ms = now_ms
        self.forget()

    def forget(self):
        """Restart the delay: what the eyes did so far does not count."""
        self._off_centre_since = None

    def aim(self, eye_hor, eye_ver):
        """Set the goal from the gaze direction; move() then approaches it."""
        # the camera sits in the eyeball, so the face direction is neck + eye - 90, not the eye angle alone
        gaze_hor = self.hor + eye_hor - 90
        gaze_ver = self.ver + eye_ver - 90
        self.goal_hor = int(round(90 + tuning.NECK_HOR_SHARE * (gaze_hor - 90)))
        self.goal_ver = int(round(90 + tuning.NECK_VER_SHARE * (gaze_ver - 90)))

    def watch(self, now_ms, eye_hor, eye_ver):
        """True if the eyes have been off centre long enough and a new goal was set."""
        off_centre = (abs(eye_ver - tuning.default("eyes_ver")) >= tuning.DEADZONE_NECK
                      or abs(eye_hor - tuning.default("eyes_hor")) >= tuning.DEADZONE_NECK)
        if not off_centre:
            self._off_centre_since = None
            return False
        if self._off_centre_since is None:
            self._off_centre_since = now_ms
        if now_ms - self._off_centre_since < tuning.NECK_DELAY_MS:
            return False
        self.aim(eye_hor, eye_ver)
        self._off_centre_since = None
        return True

    def move(self, now_ms):
        """One step towards the goal at constant speed. False if no time has passed."""
        elapsed = now_ms - self._moved_ms
        self._moved_ms = now_ms
        if elapsed <= 0:
            return False
        step = tuning.NECK_SPEED_DEG_PER_S * elapsed / 1000.0
        hor = _towards(float(self.hor), float(self.goal_hor), step)
        ver = _towards(float(self.ver), float(self.goal_ver), step)
        self.hor = tuning.clamp("neck_hor", hor)  # not rounded: small steps would get lost
        self.ver = tuning.clamp("neck_ver", ver)
        return True
