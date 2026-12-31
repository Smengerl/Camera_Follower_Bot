"""Neck: after the eyes have been off centre for a while, the head takes over part of the gaze."""
from . import mechanics, tuning


def _towards(angle, goal, step):
    if abs(goal - angle) <= step:
        return goal
    return angle + step if goal > angle else angle - step


class Neck:
    """The head in degrees of view; `hor` and `ver` are the servo angles for that."""

    def __init__(self, now_ms):
        self.yaw = self.pitch = 0.0
        self.goal_yaw = self.goal_pitch = 0.0
        self._moved_ms = now_ms
        self._off_centre_since = None

    @property
    def hor(self):
        return mechanics.neck_hor_servo(self.yaw)

    @property
    def ver(self):
        return mechanics.neck_ver_servo(self.pitch)

    def place(self, now_ms, hor, ver):
        """The servos are here now, moved by someone else, and shall stay."""
        self.yaw, self.pitch = mechanics.head_yaw(hor), mechanics.head_pitch(ver)
        self.goal_yaw, self.goal_pitch = self.yaw, self.pitch
        self._moved_ms = now_ms
        self.forget()

    def forget(self):
        """Restart the delay: what the eyes did so far does not count."""
        self._off_centre_since = None

    def look(self, yaw, pitch):
        """Set the goal, as far as the servos can reach it; move() then approaches it."""
        self.goal_yaw = mechanics.head_yaw(mechanics.neck_hor_servo(yaw))
        self.goal_pitch = mechanics.head_pitch(mechanics.neck_ver_servo(pitch))

    def aim(self, eye_yaw, eye_pitch):
        """Take over a share of the gaze direction, given the eyes' degrees."""
        # the camera sits in the eyeball, so the face direction is head + eye, not the eye angle alone
        self.look(tuning.NECK_HOR_SHARE * (self.yaw + eye_yaw), tuning.NECK_VER_SHARE * (self.pitch + eye_pitch))

    def watch(self, now_ms, eye_yaw, eye_pitch):
        """True if the eyes have been off centre long enough and a new goal was set."""
        if abs(eye_yaw) < tuning.DEADZONE_NECK and abs(eye_pitch) < tuning.DEADZONE_NECK:
            self._off_centre_since = None
            return False
        if self._off_centre_since is None:
            self._off_centre_since = now_ms
        if now_ms - self._off_centre_since < tuning.NECK_DELAY_MS:
            return False
        self.aim(eye_yaw, eye_pitch)
        self._off_centre_since = None
        return True

    def move(self, now_ms):
        """One step towards the goal at constant speed. False if no time has passed."""
        elapsed = now_ms - self._moved_ms
        self._moved_ms = now_ms
        if elapsed <= 0:
            return False
        step = tuning.NECK_SPEED_DEG_PER_S * elapsed / 1000.0
        self.yaw = _towards(self.yaw, self.goal_yaw, step)
        self.pitch = _towards(self.pitch, self.goal_pitch, step)
        return True
