"""Degrees of view <-> servo angles, measured from the print files (issue #21: check on the robot).

Everything about gears and linkages is here; the rest of the behaviour counts in degrees of view.
+ is to the right of someone facing the robot and up, 0 is straight ahead (all servos at 90).
"""
from math import asin, atan2, cos, degrees, radians, sin

from . import tuning

CAMERA_TILT = 20.0  # with all servos at 90 the camera looks this far up: the pose of the print files
NECK_YAW_PER_DEG = 28 / 38  # gear; the eyes turn one degree per servo degree
# degrees of servo travel from shut -> degrees the upper lid is open (linkage, the same for both)
LID = ((0, 0.0), (10, 1.1), (20, 4.2), (30, 8.8), (40, 14.4), (50, 20.8), (60, 27.7), (70, 35.0), (80, 42.6))
NECK_PITCH = ((40, -19.5), (60, -12.7), (80, -4.5), (90, 0.0), (100, 4.8), (120, 14.7), (140, 24.6))  # linkage


def _between(value, table):
    """The second column at `value` of the first one, straight lines between the rows, ends beyond."""
    for low, high in zip(table, table[1:]):
        if value <= high[0]:
            break
    share = min(max((value - low[0]) / (high[0] - low[0]), 0.0), 1.0)
    return low[1] + share * (high[1] - low[1])


def eye_yaw(servo):
    return servo - 90


def eye_pitch(servo):
    return servo - 90


def head_yaw(servo):
    return (servo - 90) * NECK_YAW_PER_DEG


def head_pitch(servo):
    return _between(servo, NECK_PITCH)


def eye_hor_servo(angle):
    return tuning.clamp("eyes_hor", 90 + angle)


def eye_ver_servo(angle):
    return tuning.clamp("eyes_ver", 90 + angle)


def neck_hor_servo(angle):
    return tuning.clamp("neck_hor", 90 + angle / NECK_YAW_PER_DEG)


def neck_ver_servo(angle):
    return tuning.clamp("neck_ver", _between(angle, tuple((deg, servo) for servo, deg in NECK_PITCH)))


def _lid_travel(opening):
    return _between(opening, tuple((open_, travel) for travel, open_ in LID))


def lid_left_servo(opening):
    return tuning.clamp("lid_left", 90 + _lid_travel(opening))


def lid_right_servo(opening):
    return tuning.clamp("lid_right", 90 - _lid_travel(opening))  # mounted mirrored


def gaze(head_yaw, head_pitch, eye_yaw, eye_pitch):
    """(yaw, pitch) the camera looks at. The eyes turn about an axis that leans with them, so the angles
    do not simply add up once the eyes are turned (that the camera also rolls a little is ignored)."""
    side, up = radians(eye_yaw), radians(CAMERA_TILT + head_pitch + eye_pitch)
    return (head_yaw + degrees(atan2(sin(side), cos(side) * cos(up))),
            degrees(asin(cos(side) * sin(up))) - CAMERA_TILT)


def eyes_for(yaw, pitch, head_yaw, head_pitch):
    """(eye_yaw, eye_pitch) with which the camera looks at (yaw, pitch); gaze() reversed."""
    aside, up = radians(yaw - head_yaw), radians(CAMERA_TILT + pitch)
    return (degrees(asin(cos(up) * sin(aside))),
            degrees(atan2(sin(up), cos(up) * cos(aside))) - CAMERA_TILT - head_pitch)
