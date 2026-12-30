"""Neck behaviour: time and targets in, angles out. Nothing is faked."""
import pytest

from behaviour import tuning
from behaviour.brain import Brain
from behaviour.neck import Neck

JUMP = 1026  # pixel error that moves an eye by 30 degrees in one cycle


@pytest.mark.parametrize("neck, eye, goal", [
    (90, 90, 90),     # centered
    (90, 120, 108),   # head takes 60 % of the gaze direction
    (108, 102, 108),  # same gaze after the head has moved: same goal
    (90, 60, 72),     # other side
])
@pytest.mark.parametrize("axis", ["hor", "ver"])
def test_neck_goal_is_a_share_of_the_gaze_direction(axis, neck, eye, goal):
    head = Neck(0)
    setattr(head, axis, neck)
    head.aim(eye if axis == "hor" else 90, eye if axis == "ver" else 90)
    assert getattr(head, f"goal_{axis}") == goal


def drive(seconds, target_at):
    """Run the brain like the app does; `target_at(t, pose)` is what the camera reports."""
    brain = Brain(0, lambda low, high: high)
    now = 0
    while now < seconds * 1000:
        brain.step(now, target_at(now / 1000, brain.pose))
        if brain.blinking:
            now += int(tuning.BLINK_TIME_S * 1000)
            brain.after_blink(now)
        else:
            now += int(tuning.CYCLE_TIME_S * 1000)


def neck_moved_at(seconds, eye_at):
    """Jump the horizontal eye between 90 and 120 degrees; time of the first neck movement."""
    moved = []

    def target(t, pose):
        if pose.get("neck_hor", 90) != 90:
            moved.append(t)
        eye = pose.get("eyes_hor", 90)
        if eye == eye_at(t):
            return None
        return (-JUMP, 0) if eye_at(t) > eye else (JUMP, 0)

    drive(seconds, target)
    return moved[0]


def test_neck_starts_after_the_delay():
    assert 2.2 <= neck_moved_at(4, lambda t: 120 if t >= 1.0 else 90) <= 2.8


def test_neck_delay_restarts_after_a_short_deflection():
    # deflected 1.0-1.5 s (too short), centered, deflected again from 3.0 s
    assert 4.2 <= neck_moved_at(6, lambda t: 120 if 1.0 <= t < 1.5 or t >= 3.0 else 90) <= 4.8


def follow_face(axis, ratio):
    """Closed loop with the camera in the eyeball: view = neck * ratio + eye. 10 px per degree."""
    steps = [(2, 90), (22, 125), (42, 150), (62, 100), (82, 90)]  # (until second, face direction)
    seen = []

    def target(t, pose):
        neck, eye = pose.get(f"neck_{axis}", 90), pose.get(f"eyes_{axis}", 90)
        face = next((f for until, f in steps if t < until), 90)
        if axis == "ver":
            face = 90 + (face - 90) * 0.6
        offset = int((90 + ratio * (neck - 90) + (eye - 90) - face) * 10)
        seen.append((t, neck))
        return (offset, 0) if axis == "hor" else (0, -offset)

    drive(82, target)
    return {end: [neck for t, neck in seen if end - 6 <= t < end] for end in (22, 42, 62, 82)}


@pytest.mark.parametrize("ratio", [0.6, 1.0, 1.6])
@pytest.mark.parametrize("axis", ["hor", "ver"])
def test_neck_settles_without_swinging(axis, ratio):
    for end, necks in follow_face(axis, ratio).items():
        assert max(necks) - min(necks) <= 5, f"swinging before {end} s: {necks}"


def test_head_follows_the_face_partially():
    final = {end: necks[-1] for end, necks in follow_face("hor", 1.0).items()}
    assert 100 <= final[22] <= 120   # face at 125
    assert 117 <= final[42] <= 137   # face at 150
    assert 88 <= final[62] <= 108    # face at 100
