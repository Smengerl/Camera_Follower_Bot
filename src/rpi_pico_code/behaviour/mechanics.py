"""Degrees of view <-> servo angles, measured from the print files (issue #21: check on the robot).

Everything about gears and linkages is here; the rest of the behaviour counts in degrees of view.
+ is to the right of someone facing the robot and up, 0 is straight ahead (all servos at 90).
"""
from . import tuning

NECK_YAW_PER_DEG = 28 / 38  # gear; the eyes turn one degree per servo degree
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


def eye_hor_servo(degrees):
    return tuning.clamp("eyes_hor", 90 + degrees)


def eye_ver_servo(degrees):
    return tuning.clamp("eyes_ver", 90 + degrees)


def neck_hor_servo(degrees):
    return tuning.clamp("neck_hor", 90 + degrees / NECK_YAW_PER_DEG)


def neck_ver_servo(degrees):
    return tuning.clamp("neck_ver", _between(degrees, tuple((deg, servo) for servo, deg in NECK_PITCH)))
