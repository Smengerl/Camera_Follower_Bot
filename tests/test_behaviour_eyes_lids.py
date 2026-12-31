"""Eyes, lids and blinking: values in, angles out. Nothing is faked."""
import pytest

from behaviour import eyes, lids, tuning
from behaviour.blink import Blink


@pytest.mark.parametrize("target, head, expected", [  # (yaw, pitch) in degrees
    ((0, 0), (0, 0), (90, 90)),
    ((10, 5), (0, 0), (99.1, 95.3)),  # the eyes turn about a tilted axis: a bit less than 10 sideways
    ((10, 0), (10, 0), (90, 90)),     # the head looks there already
    ((0, 0), (20, 0), (71.3, 91.2)),  # the head turned away: the eyes turn back
])
def test_eyes(target, head, expected):
    assert eyes.follow(90, 90, target, *head, 1.0) == pytest.approx(expected, abs=0.1)


def test_the_eyes_stop_at_their_limits():
    assert eyes.follow(90, 90, (80, 0), 0, 0, 1.0)[0] == 140
    assert eyes.follow(90, 90, (0, -80), 0, 0, 1.0)[1] == 75


def test_the_eyes_are_not_faster_than_their_speed(monkeypatch):
    monkeypatch.setattr(tuning, "EYE_SPEED_DEG_PER_S", 100)
    assert eyes.follow(90, 90, (30, -30), 0, 0, 0.02) == pytest.approx((92, 88))


def test_lids_follow_the_eye_height():
    down, middle, up = lids.follow(75), lids.follow(90), lids.follow(105)
    assert down[0] < middle[0] == up[0]  # the upper lid comes down with the gaze, and is open otherwise
    for left, right in (down, middle, up):
        assert left - 90 == pytest.approx(90 - right)  # both alike (#16)
    assert lids.closed() == (90, 90)


def test_blink_starts_at_once_and_again_after_the_random_wait():
    blink = Blink(lambda low, high: 3000)
    assert blink.update(0)
    assert blink.closed(100) and not blink.closed(200)
    assert not blink.update(2999)
    assert blink.update(3000) and blink.closed(3100)


@pytest.mark.parametrize("name, angle, expected", [
    ("neck_hor", 5, 10), ("neck_hor", 200, 170),
    ("lid_right", 0, 10), ("lid_right", 100, 90),  # mirrored servo: limits given high to low
])
def test_clamp(name, angle, expected):
    assert tuning.clamp(name, angle) == expected
