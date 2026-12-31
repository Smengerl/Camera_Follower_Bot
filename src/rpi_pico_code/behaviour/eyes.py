"""Eyes: move towards the face at a speed proportional to its distance, not at all inside the dead zone."""
from . import tuning


def _towards(angle, error, seconds):
    if abs(error) <= tuning.DEADZONE_EYE:
        return angle
    beyond = error - tuning.DEADZONE_EYE if error > 0 else error + tuning.DEADZONE_EYE
    return angle + tuning.KP * beyond * seconds


def follow(hor, ver, x_error, y_error, seconds):
    """New eye angles after `seconds`; the errors are the face's pixel offset from the image centre."""
    return (tuning.clamp("eyes_hor", _towards(hor, -x_error, seconds)),
            tuning.clamp("eyes_ver", _towards(ver, y_error, seconds)))
