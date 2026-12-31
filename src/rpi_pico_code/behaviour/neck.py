"""Neck: for a big turn of the gaze the head takes over part of it; small ones are left to the eyes.
Up and down the eyes only have a little room, the head takes whatever is beyond."""
from math import sqrt

from . import mechanics, tuning

SMALLEST_TURN = 2  # degrees; the head does not bother with less


def _head_part(angle, share):
    """How much of the `angle` the eyes would have to turn the head takes: nothing up to DEADZONE_NECK,
    `share` of it from NECK_FULL_SHARE_DEG on."""
    ramp = (abs(angle) - tuning.DEADZONE_NECK) / max(1, tuning.NECK_FULL_SHARE_DEG - tuning.DEADZONE_NECK)
    return angle * share * min(max(ramp, 0), 1)


def _approach(angle, speed, goal, seconds):
    """(angle, speed) after `seconds`: speed up and slow down gently, stop at the goal."""
    gap = goal - angle
    change = tuning.NECK_ACCEL_DEG_PER_S2 * seconds
    # as fast as it may and can still stop in time
    wanted = min(tuning.NECK_SPEED_DEG_PER_S,
                 sqrt(change * change / 4 + 2 * tuning.NECK_ACCEL_DEG_PER_S2 * abs(gap)) - change / 2)
    if gap < 0:
        wanted = -wanted
    speed += min(max(wanted - speed, -change), change)
    if abs(speed * seconds) >= abs(gap) and speed * gap >= 0:
        return goal, 0.0
    return angle + speed * seconds, speed


class Neck:
    """The head in degrees of view; `hor` and `ver` are the servo angles for that."""

    def __init__(self, now_ms):
        self.yaw = self.pitch = 0.0
        self.goal_yaw = self.goal_pitch = 0.0
        self._yaw_speed = self._pitch_speed = 0.0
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
        self._yaw_speed = self._pitch_speed = 0.0
        self._moved_ms = now_ms
        self.forget()

    def forget(self):
        """Restart the delay."""
        self._off_centre_since = None

    def look(self, yaw, pitch):
        """Set the goal, as far as the servos can reach it; move() then approaches it."""
        self.goal_yaw = mechanics.head_yaw(mechanics.neck_hor_servo(yaw))
        self.goal_pitch = mechanics.head_pitch(mechanics.neck_ver_servo(pitch))

    def watch(self, now_ms, turn_yaw, turn_pitch):
        """`turn_*`: how far the gaze target is from where the head will point. True if that has been
        much for a while and the head got a new goal."""
        yaw = _head_part(turn_yaw, tuning.NECK_HOR_SHARE)
        pitch = _head_part(turn_pitch, tuning.NECK_VER_SHARE)
        beyond = abs(turn_pitch) - tuning.EYE_VER_COMFORT  # further up or down the lids would be in the way
        if beyond > abs(pitch):
            pitch = beyond if turn_pitch > 0 else -beyond
        if abs(yaw) < SMALLEST_TURN and abs(pitch) < SMALLEST_TURN:
            self._off_centre_since = None
            return False
        if self._off_centre_since is None:
            self._off_centre_since = now_ms
        if now_ms - self._off_centre_since < tuning.NECK_DELAY_MS:
            return False
        self.look(self.goal_yaw + yaw, self.goal_pitch + pitch)
        self._off_centre_since = None
        return True

    def move(self, now_ms):
        """One step towards the goal."""
        seconds = (now_ms - self._moved_ms) / 1000.0
        self._moved_ms = now_ms
        if seconds > 0:
            self.yaw, self._yaw_speed = _approach(self.yaw, self._yaw_speed, self.goal_yaw, seconds)
            self.pitch, self._pitch_speed = _approach(self.pitch, self._pitch_speed, self.goal_pitch, seconds)
