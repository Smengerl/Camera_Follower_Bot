"""Eyes, lids and blinking: values in, angles out. Nothing is faked."""
import pytest

from behaviour import eyes, lids, tuning
from behaviour.blink import Blink


@pytest.mark.parametrize("x_error, y_error, expected", [  # degrees left and up
    (0, 0, (90, 90)),
    (2.5, -2.5, (90, 90)),            # edge of the dead zone
    (-12.5, 12.5, (93, 93)),          # proportional: three times the distance beyond the dead zone per second
    (12.5, -12.5, (87, 87)),
    (-999, 999, (140, 140)),          # limits
    (999, -999, (40, 40)),
])
def test_eyes(x_error, y_error, expected):
    assert eyes.follow(90, 90, x_error, y_error, 0.1) == pytest.approx(expected)


def test_lids_follow_the_eye_height():
    down, middle, up = lids.follow(40), lids.follow(90), lids.follow(140)
    assert down == (170, 20) and middle == (170, 40) and up == (160, 60)  # asymmetric, see TODO in lids.py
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
