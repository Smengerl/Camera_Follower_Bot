"""Neck behaviour: time and targets in, angles out. Nothing is faked."""
import pytest

from behaviour import mechanics
from behaviour import tuning
from behaviour.brain import Brain
from behaviour.neck import Neck

@pytest.mark.parametrize("turn, hor, ver", [  # degrees: of the gaze -> of the head
    (10, 0, 0),           # small: the eyes alone
    (15, 0, 0),
    (22.5, 6.75, 7.5),    # half way; up and down never more than 15 left to the eyes
    (30, 18, 15),         # big: the head takes its share
    (35, 21, 20),
    (-30, -18, -15),
])
def test_the_head_takes_part_of_big_turns_only(turn, hor, ver):
    for eye_yaw, eye_pitch, goal in ((turn, 0, (hor, 0)), (0, turn, (0, ver))):
        neck = Neck(0)
        neck.watch(0, eye_yaw, eye_pitch)
        neck.watch(tuning.NECK_DELAY_MS, eye_yaw, eye_pitch)
        reachable = Neck(0)
        reachable.look(*goal)
        assert (neck.goal_yaw, neck.goal_pitch) == pytest.approx((reachable.goal_yaw, reachable.goal_pitch))


def test_up_and_down_the_head_takes_whatever_is_beyond_the_eyes_comfort():
    neck = Neck(0)
    neck.watch(0, 0, 19)
    neck.watch(tuning.NECK_DELAY_MS, 0, 19)
    assert neck.goal_pitch == pytest.approx(19 - tuning.EYE_VER_COMFORT, abs=0.01)


def test_neck_starts_after_the_delay_and_the_delay_restarts():
    neck = Neck(0)
    assert not neck.watch(0, 30, 0)
    assert not neck.watch(tuning.NECK_DELAY_MS // 2, 0, 0)  # back again: forgotten
    assert not neck.watch(tuning.NECK_DELAY_MS, 30, 0)
    assert neck.watch(2 * tuning.NECK_DELAY_MS, 30, 0) and neck.goal_yaw == 18


def test_the_neck_speeds_up_and_slows_down_without_overshoot():
    neck = Neck(0)
    neck.look(30, 0)
    yaws = [neck.yaw]
    for now in range(20, 2000, 20):
        neck.move(now)
        yaws.append(neck.yaw)
    steps = [b - a for a, b in zip(yaws, yaws[1:])]
    assert yaws[-1] == neck.goal_yaw and max(yaws) <= neck.goal_yaw
    assert max(steps) == pytest.approx(tuning.NECK_SPEED_DEG_PER_S * 0.02)
    change = tuning.NECK_ACCEL_DEG_PER_S2 * 0.02 * 0.02
    assert max(abs(b - a) for a, b in zip(steps[:-3], steps[1:-3])) <= 1.5 * change  # no jerks


def test_the_neck_goal_stays_within_what_the_linkage_reaches():
    neck = Neck(0)
    neck.look(90, -90)
    assert (neck.goal_yaw, neck.goal_pitch) == pytest.approx((80 * 28 / 38, -19.5))


def follow_face(axis, ratio):
    """Closed loop with the camera in the eyeball and pictures 160 ms late: view = head + eye, in degrees.
    `ratio`: how far the head really turns compared with what mechanics.py assumes."""
    head_deg = mechanics.head_yaw if axis == "hor" else mechanics.head_pitch
    steps = [(2, 90), (22, 125), (42, 150), (62, 100), (82, 90)]  # (until second, face direction)
    brain = Brain(0, lambda low, high: high)
    views, seen = [0.0] * 8, []
    for now in range(0, 82000, 20):
        t = now / 1000
        face = next((f for until, f in steps if t < until), 90) - 90
        if axis == "ver":
            face *= 0.6
        offset = views[-8] - face
        pose = brain.step(now, (offset, 0) if axis == "hor" else (0, -offset), True)
        views.append(ratio * head_deg(pose[f"neck_{axis}"]) + pose[f"eyes_{axis}"] - 90)
        seen.append((t, pose[f"neck_{axis}"]))
    return {end: [neck for t, neck in seen if end - 6 <= t < end] for end in (22, 42, 62, 82)}


@pytest.mark.parametrize("ratio", [0.6, 1.0, 1.6])
@pytest.mark.parametrize("axis", ["hor", "ver"])
def test_neck_settles_without_swinging(axis, ratio):
    for end, necks in follow_face(axis, ratio).items():
        assert max(necks) - min(necks) <= 5, f"swinging before {end} s: {sorted(set(necks))}"


def test_head_follows_the_face_partially():
    final = {end: mechanics.head_yaw(necks[-1]) for end, necks in follow_face("hor", 1.0).items()}
    assert final[22] == pytest.approx(0.6 * 35, abs=8)  # face 35 degrees to the side
    assert 0.6 * 60 - 8 <= final[42] <= 60 - tuning.DEADZONE_NECK + 8  # 60 degrees: more than one turn
    assert 10 <= final[62] <= 10 + tuning.DEADZONE_NECK + 5  # back to 10 degrees: the eyes take the rest
