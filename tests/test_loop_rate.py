"""The movement must not depend on how often the loop runs or how often pictures arrive (#18, #24)."""
import pytest

from behaviour import tuning
from behaviour.brain import Brain
from behaviour.neck import Neck


def watch(cycle_ms, picture_ms, seconds, error=(-150, 100)):
    """Poses of a brain that keeps seeing the same error."""
    brain = Brain(0, lambda low, high: high)
    pose = None
    for now in range(cycle_ms, int(seconds * 1000) + 1, cycle_ms):
        new_picture = now % picture_ms == 0
        pose = brain.step(now, error if new_picture else None, True)
    return pose


@pytest.mark.parametrize("cycle_ms, picture_ms", [(100, 100), (20, 20), (20, 40), (10, 100)])
def test_the_eyes_move_at_the_same_speed_at_any_rate(cycle_ms, picture_ms):
    pose = watch(cycle_ms, picture_ms, 0.6)
    reference = watch(100, 100, 0.6)
    assert pose["eyes_hor"] == pytest.approx(reference["eyes_hor"], abs=4)
    assert pose["eyes_ver"] == pytest.approx(reference["eyes_ver"], abs=3)


def test_without_new_pictures_the_eyes_stop_soon():
    brain = Brain(0, lambda low, high: high)
    brain.step(20, (-300, 0), True)
    poses = [brain.step(now, None, True)["eyes_hor"] for now in range(40, 1000, 20)]
    assert poses[-1] == poses[15] < 140


@pytest.mark.parametrize("speed, cycle_ms", [(5, 100), (20, 20), (60, 20)])
def test_the_neck_moves_at_its_speed_even_in_tiny_steps(monkeypatch, speed, cycle_ms):
    monkeypatch.setattr(tuning, "NECK_SPEED_DEG_PER_S", speed)
    neck = Neck(0)
    neck.goal_hor = 160
    for now in range(cycle_ms, 2001, cycle_ms):
        neck.move(now)
    assert neck.hor == pytest.approx(90 + 2 * speed, abs=0.01) or neck.hor == 160
