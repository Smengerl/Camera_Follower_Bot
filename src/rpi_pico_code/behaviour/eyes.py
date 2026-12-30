"""Eyes: proportional steps towards the face, nothing inside the dead zone."""
from . import tuning


def _towards(angle, error):
    if abs(error) <= tuning.DEADZONE_EYE:
        return angle
    beyond = error - tuning.DEADZONE_EYE if error > 0 else error + tuning.DEADZONE_EYE
    step = int(tuning.KP * beyond) or (1 if beyond > 0 else -1)
    return angle + step


def follow(hor, ver, x_error, y_error):
    """New eye angles for one cycle; the errors are the face's pixel offset from the image centre."""
    return (tuning.clamp("eyes_hor", _towards(hor, -x_error)),
            tuning.clamp("eyes_ver", _towards(ver, y_error)))
