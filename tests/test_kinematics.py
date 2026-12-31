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


# The numbers below come from the print files, fitted to the ball joints (not from kinematics.py).

@pytest.mark.parametrize("angle", [40, 65, 90, 115, 140])
def test_the_eyes_turn_one_degree_per_servo_degree(angle):
    """Both eye linkages are parallelograms."""
    assert k.joints(angles(eyes_hor=angle))["eye_yaw"] == pytest.approx(angle - 90, abs=0.1)
    assert k.joints(angles(eyes_ver=angle))["eye_pitch"] == pytest.approx(angle - 90, abs=0.5)


@pytest.mark.parametrize("angle, pitch", [(40, -19.5), (60, -12.7), (80, -4.5), (100, 4.8), (120, 14.7), (140, 24.6)])
def test_neck_tilt_is_not_linear(angle, pitch):
    assert k.joints(angles(neck_ver=angle))["neck_pitch"] == pytest.approx(pitch, abs=0.2)


def test_neck_turns_by_a_gear():
    assert k.joints(angles(neck_hor=128))["neck_yaw"] == pytest.approx(28)  # 28 teeth drive 38


def test_lids_open_from_shut_in_opposite_servo_directions():
    assert k.joints(angles(lid_left=170, lid_right=10)) == pytest.approx(
        {**k.joints(angles()), "lid_left": 42.6, "lid_right": 42.6}, abs=0.5)
    # lids.follow() sends it only to 40, half way (issue #16)
    assert k.joints(angles(lid_right=40))["lid_right"] == pytest.approx(20.8, abs=0.5)


@pytest.mark.parametrize("linkage, horns", [(k.NECK_VER, range(-50, 51)), (k.EYES_VER, range(-50, 51)),
                                            (k.LID, range(0, 80))])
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


def test_gaze_follows_the_tilted_eye_axis():
    """The eyes turn about an axis leaning back 20 degrees, so a sideways look also sinks a little."""
    yaw = math.degrees(math.atan2(math.sin(math.radians(30)), math.cos(math.radians(30)) * math.cos(math.radians(20))))
    pitch = math.degrees(math.asin(math.cos(math.radians(30)) * math.sin(math.radians(20)))) - 20
    assert k.gaze(angles(eyes_hor=120)) == pytest.approx((yaw, pitch), abs=0.05)
    assert k.gaze(angles(neck_hor=128)) == pytest.approx((28, 0), abs=0.05)  # the neck axis is vertical
    assert k.gaze(angles(eyes_ver=100, neck_ver=100)) == pytest.approx((0, 14.8), abs=0.3)


@pytest.mark.parametrize("eyes_ver, up, seen", [
    (90, 0, True), (90, 25, False), (90, -25, False),   # lids above and below the picture centre
    (108, 0, True), (113, 0, False),                     # looking up: the upper lid comes down over the lens
    (70, 0, True), (65, 0, False),                       # looking down: the lower lid
])
def test_the_lids_hide_parts_of_the_picture_from_the_camera(eyes_ver, up, seen):
    assert k.camera_sees(angles(eyes_ver=eyes_ver, lid_left=170), up) is seen


def test_a_closed_lid_blinds_the_camera():
    assert not k.camera_sees(angles(lid_left=90), 0)
    assert k.camera_sees(angles(lid_left=170, lid_right=90), 0)  # the other lid does not matter
