"""Eyes: turn to the gaze target, whatever the head is doing (that keeps it in view while the head turns)."""
from . import mechanics, tuning


def _towards(angle, goal, step):
    return min(max(goal, angle - step), angle + step)


def follow(hor, ver, target, head_yaw, head_pitch, seconds):
    """New eye servo angles after `seconds`; `target` is the (yaw, pitch) to look at."""
    yaw, pitch = mechanics.eyes_for(target[0], target[1], head_yaw, head_pitch)
    step = tuning.EYE_SPEED_DEG_PER_S * seconds
    return (_towards(hor, mechanics.eye_hor_servo(yaw), step),
            _towards(ver, mechanics.eye_ver_servo(pitch), step))
