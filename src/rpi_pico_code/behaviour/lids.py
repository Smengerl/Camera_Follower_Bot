"""Lids: open while looking level or up, coming down with the gaze; closed while blinking."""
from . import mechanics, tuning


def closed():
    """(left, right). This is also the default: a relaxed or calibrated robot has its eyes shut."""
    return tuning.LIMITS["lid_left"][0], tuning.LIMITS["lid_right"][0]


def follow(eye_ver):
    """(left, right) for the given vertical eye angle."""
    opening = tuning.LID_OPENING + min(0, mechanics.eye_pitch(eye_ver))
    return mechanics.lid_left_servo(opening), mechanics.lid_right_servo(opening)
