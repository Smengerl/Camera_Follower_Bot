"""The one place that turns degrees of view into servo angles, checked against the measured linkages."""
import pytest

from behaviour import lids, mechanics, tuning
from camera_follower_bot.sim import kinematics as k


def joints(**servo):
    angles = {**dict.fromkeys(k.SERVO_NAMES, 90), **servo}
    return k.joints([angles[name] for name in k.SERVO_NAMES])


@pytest.mark.parametrize("servo, name, joint, to_degrees, to_servo", [
    ("eyes_hor", "eye", "eye_yaw", mechanics.eye_yaw, mechanics.eye_hor_servo),
    ("eyes_ver", "eye", "eye_pitch", mechanics.eye_pitch, mechanics.eye_ver_servo),
    ("neck_hor", "head", "neck_yaw", mechanics.head_yaw, mechanics.neck_hor_servo),
    ("neck_ver", "head", "neck_pitch", mechanics.head_pitch, mechanics.neck_ver_servo),
])
def test_degrees_and_servo_angles_match_the_linkages(servo, name, joint, to_degrees, to_servo):
    low, high = tuning.LIMITS[servo][0], tuning.LIMITS[servo][1]
    for angle in range(low, high + 1, 5):
        assert to_degrees(angle) == pytest.approx(joints(**{servo: angle})[joint], abs=1.0), angle
        assert to_servo(to_degrees(angle)) == pytest.approx(angle, abs=1e-6)


def test_more_than_the_servo_can_do_stops_at_its_limit():
    assert mechanics.eye_hor_servo(90) == 140 and mechanics.eye_ver_servo(-90) == 75
    assert mechanics.neck_hor_servo(-90) == 10 and mechanics.neck_ver_servo(90) == 140


@pytest.mark.parametrize("opening", [0, 5, 15, 27.5, 35, 42])
def test_both_lids_open_as_far_as_asked(opening):
    j = joints(lid_left=mechanics.lid_left_servo(opening), lid_right=mechanics.lid_right_servo(opening))
    assert j["lid_left"] == pytest.approx(opening, abs=1.0) and j["lid_right"] == pytest.approx(opening, abs=1.0)


@pytest.mark.parametrize("eyes_hor", [40, 90, 140])
def test_no_reachable_eye_angle_puts_a_lid_in_front_of_the_camera(eyes_hor):
    low, high = tuning.LIMITS["eyes_ver"][0], tuning.LIMITS["eyes_ver"][1]
    for eyes_ver in range(low, high + 1):
        left, right = lids.follow(eyes_ver)
        angles = (eyes_hor, eyes_ver, left, right, 90, 90)
        for up in (-5, 0, 5):  # around the middle of the picture
            assert k.camera_sees(angles, up), (eyes_ver, up)
