"""Neck behaviour: time and targets in, angles out. Nothing is faked."""
import pytest

from behaviour import mechanics
from behaviour import tuning
from behaviour.brain import Brain
from behaviour.neck import Neck

# error that moves an eye by 30 degrees in one cycle
JUMP = 30 / (tuning.KP * tuning.CYCLE_TIME_S) + tuning.DEADZONE_EYE


@pytest.mark.parametrize("head, eye, goal", [  # degrees of view
    (0, 0, 0),       # centered
    (0, 30, 18),     # head takes 60 % of the gaze direction
    (18, 12, 18),    # same gaze after the head has moved: same goal
    (0, -30, -18),   # other side
])
@pytest.mark.parametrize("axis, goal_name", [("yaw", "goal_yaw"), ("pitch", "goal_pitch")])
def test_neck_goal_is_a_share_of_the_gaze_direction(axis, goal_name, head, eye, goal):
    neck = Neck(0)
    setattr(neck, axis, head)
    neck.aim(eye if axis == "yaw" else 0, eye if axis == "pitch" else 0)
    assert getattr(neck, goal_name) == pytest.approx(goal)


def test_the_neck_goal_stays_within_what_the_linkage_reaches():
    neck = Neck(0)
    neck.look(90, -90)
    assert (neck.goal_yaw, neck.goal_pitch) == pytest.approx((80 * 28 / 38, -19.5))


def drive(seconds, target_at):
    """Run the brain like the app does, a face always in sight at `target_at(t, pose)`."""
    brain = Brain(0, lambda low, high: high)
    step_ms = int(tuning.CYCLE_TIME_S * 1000)
    for now in range(0, int(seconds * 1000), step_ms):
        brain.step(now, target_at(now / 1000, brain.pose), True)


def neck_moved_at(seconds, eye_at):
    """Jump the horizontal eye between 90 and 120 degrees; time of the first neck movement."""
    moved = []

    def target(t, pose):
        if pose["neck_hor"] != 90:
            moved.append(t)
        eye = round(pose["eyes_hor"])
        if eye == eye_at(t):
            return 0, 0
        return (-JUMP, 0) if eye_at(t) > eye else (JUMP, 0)

    drive(seconds, target)
    return moved[0]


def test_neck_starts_after_the_delay():
    assert 2.2 <= neck_moved_at(4, lambda t: 120 if t >= 1.0 else 90) <= 2.8


def test_neck_delay_restarts_after_a_short_deflection():
    # deflected 1.0-1.5 s (too short), centered, deflected again from 3.0 s
    assert 4.2 <= neck_moved_at(6, lambda t: 120 if 1.0 <= t < 1.5 or t >= 3.0 else 90) <= 4.8


def follow_face(axis, ratio):
    """Closed loop with the camera in the eyeball: view = head + eye, in degrees. `ratio`: how far the
    head really turns compared with what mechanics.py assumes."""
    head_deg = mechanics.head_yaw if axis == "hor" else mechanics.head_pitch
    steps = [(2, 90), (22, 125), (42, 150), (62, 100), (82, 90)]  # (until second, face direction)
    seen = []

    def target(t, pose):
        neck, eye = pose[f"neck_{axis}"], pose[f"eyes_{axis}"]
        face = next((f for until, f in steps if t < until), 90)
        if axis == "ver":
            face = 90 + (face - 90) * 0.6
        offset = 90 + ratio * head_deg(neck) + (eye - 90) - face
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
    final = {end: mechanics.head_yaw(necks[-1]) for end, necks in follow_face("hor", 1.0).items()}
    assert final[22] == pytest.approx(0.6 * 35, abs=10)  # face 35 degrees to the side
    assert final[42] == pytest.approx(0.6 * 60, abs=10)  # face 60 degrees
    assert final[62] == pytest.approx(0.6 * 10, abs=10)  # face 10 degrees
