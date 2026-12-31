"""The measured mechanics: which way every servo moves its part, and how far."""
import math

import pytest

from camera_follower_bot.sim import kinematics as k

NEUTRAL = dict(zip(k.SERVO_NAMES, (90,) * 6))


def angles(**changed):
    return tuple({**NEUTRAL, **changed}[name] for name in k.SERVO_NAMES)


def test_at_90_everything_is_as_in_the_files_and_the_lids_are_shut():
    j = k.joints(angles())
    assert all(abs(j[name]) < 1e-6 for name in j)
    for group, matrix in k.pose(angles()).items():
        if not group.startswith("lid"):
            assert matrix == pytest.approx(k.IDENTITY, abs=1e-9), group


@pytest.mark.parametrize("servo, joint", [("neck_hor", "neck_yaw"), ("eyes_hor", "eye_yaw"),
                                          ("neck_ver", "neck_pitch"), ("eyes_ver", "eye_pitch")])
def test_a_larger_angle_looks_right_or_up(servo, joint):
    """The behaviour code relies on this; here it follows from how an MG90S turns."""
    values = [k.joints(angles(**{servo: a}))[joint] for a in (50, 70, 90, 110, 130)]
    assert values == sorted(values) and values[0] < -5 < 5 < values[-1]


def test_gear_and_linkage_ratios():
    assert k.joints(angles(neck_hor=128))["neck_yaw"] == pytest.approx(28)  # 28 teeth drive 38
    assert k.joints(angles(neck_ver=100))["neck_pitch"] == pytest.approx(4.4, abs=0.2)
    assert k.joints(angles(eyes_ver=100))["eye_pitch"] == pytest.approx(11, abs=0.3)
    assert k.joints(angles(eyes_hor=100))["eye_yaw"] == pytest.approx(10.7, abs=0.2)


def test_lids_open_from_shut_in_opposite_servo_directions():
    assert k.joints(angles(lid_left=170, lid_right=10)) == pytest.approx(
        {**k.joints(angles()), "lid_left": 44.3, "lid_right": 44.3}, abs=0.5)
    # the limit in tuning.py stops the right one half way (issue #16)
    assert k.joints(angles(lid_right=40))["lid_right"] == pytest.approx(21.5, abs=0.5)


@pytest.mark.parametrize("linkage, horns", [(k.NECK_VER, range(-50, 51)), (k.EYES_VER, range(-50, 51)),
                                            (k.LID, range(-3, 78))])
def test_linkages_stay_closed_over_the_servo_range(linkage, horns):
    _, a0, b0, hinge = linkage
    for horn in horns:
        a, b, _ = k.four_bar(linkage, horn)
        assert math.dist(a, b) == pytest.approx(math.dist(a0, b0), abs=1e-6), horn
        assert math.dist(b, hinge) == pytest.approx(math.dist(b0, hinge), abs=1e-6), horn


def test_the_pins_of_the_moving_parts_meet():
    """Turn the neck and the eyes: crank, rod and driven part must still join."""
    pose = k.pose(angles(neck_hor=130, neck_ver=120, eyes_ver=60, eyes_hor=110))
    for linkage, horn, rod, driven in ((k.NECK_VER, "neck_crank", "neck_link", "head"),
                                       (k.EYES_VER, "eyes_ver_horn", "eyes_ver_link", "eyes_pitch")):
        _, a0, b0, _ = linkage
        assert k.apply(pose[horn], (0,) + a0) == pytest.approx(k.apply(pose[rod], (0,) + a0), abs=1e-6)
        assert k.apply(pose[rod], (0,) + b0) == pytest.approx(k.apply(pose[driven], (0,) + b0), abs=1e-6)
    pin = tuple(c + p for c, p in zip(k.EYE_L, k.EYE_PIN))  # eyeball and tie rod
    assert k.apply(pose["eye_l"], pin) == pytest.approx(k.apply(pose["tie_rod"], pin), abs=1e-6)


def test_every_part_has_a_group_that_moves():
    assert {group for _, _, group in k.PARTS} <= set(k.pose(angles()))
    assert set(k.SHAFTS) == set(k.CASES) == set(k.SERVO_NAMES)
