"""Lids: follow the height of the eyes, closed while blinking."""
from . import tuning


def closed():
    """(left, right). This is also the default: a relaxed or calibrated robot has its eyes shut."""
    return tuning.LIMITS["lid_left"][0], tuning.LIMITS["lid_right"][0]


def follow(eye_ver):
    """(left, right) for the given vertical eye angle."""
    ver_min, ver_max = tuning.LIMITS["eyes_ver"][0], tuning.LIMITS["eyes_ver"][1]
    height = (eye_ver - ver_min) / (ver_max - ver_min)  # 0 = looking down, 1 = up
    # TODO (issue #16): the lids are not mirror images. LID_SYNC_OFFSET opens both further (its comment says "more
    # closed"); the left one then hits its limit and moves 10 degrees over the eye range, the right one 40.
    left_min, left_max = tuning.LIMITS["lid_left"][0], tuning.LIMITS["lid_left"][1]
    right_min, right_max = tuning.LIMITS["lid_right"][0], tuning.LIMITS["lid_right"][1]
    left = int(left_max - (left_max - left_min) * (0.5 * height) - tuning.LID_SYNC_OFFSET)
    right = int(right_min + (right_max - right_min) * (0.5 * (1 - height)) + tuning.LID_SYNC_OFFSET)
    return tuning.clamp("lid_left", left), tuning.clamp("lid_right", right)
