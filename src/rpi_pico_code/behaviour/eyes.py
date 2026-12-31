"""Eyes: move towards the face at a speed proportional to its distance, not at all inside the dead zone."""
from . import mechanics, tuning


def _towards(angle, error, seconds):
    if abs(error) <= tuning.DEADZONE_EYE:
        return angle
    beyond = error - tuning.DEADZONE_EYE if error > 0 else error + tuning.DEADZONE_EYE
    return angle + tuning.KP * beyond * seconds


def follow(hor, ver, x_error, y_error, seconds):
    """New eye servo angles after `seconds`; the errors are the face's degrees left of and above the
    middle of the picture."""
    return (mechanics.eye_hor_servo(_towards(mechanics.eye_yaw(hor), -x_error, seconds)),
            mechanics.eye_ver_servo(_towards(mechanics.eye_pitch(ver), y_error, seconds)))
