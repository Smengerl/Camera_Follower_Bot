"""Falling asleep and waking up: slow movements between two poses, progress 0 to 1."""
from . import lids, tuning


def _blend(start, end, progress):
    return int(round(start + (end - start) * progress))


def _move(start, goals, progress):
    pose = dict(start)
    for name, goal in goals.items():
        pose[name] = _blend(start[name], goal, progress)
    return pose


def falling(start, progress):
    """The lids close and the head sinks (it is never lifted for this)."""
    left, right = lids.closed()
    low = min(start["neck_ver"], tuning.SLEEP_NECK_VER)
    return _move(start, {"lid_left": left, "lid_right": right, "neck_ver": low}, progress)


def waking(start, progress):
    """The lids open, the head comes up and the eyes look ahead."""
    left, right = lids.follow(tuning.default("eyes_ver"))
    return _move(start, {"lid_left": left, "lid_right": right, "neck_ver": tuning.default("neck_ver"),
                         "eyes_hor": tuning.default("eyes_hor"), "eyes_ver": tuning.default("eyes_ver")}, progress)
