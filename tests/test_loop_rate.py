"""The neck's movement must not depend on how often the loop runs (#18, #24); the eyes: test_gaze_target."""
import pytest

from behaviour import tuning
from behaviour.neck import Neck


@pytest.mark.parametrize("speed, cycle_ms", [(5, 100), (20, 20), (60, 20)])
def test_the_neck_moves_at_its_speed_even_in_tiny_steps(monkeypatch, speed, cycle_ms):
    monkeypatch.setattr(tuning, "NECK_SPEED_DEG_PER_S", speed)
    monkeypatch.setattr(tuning, "NECK_ACCEL_DEG_PER_S2", 1e9)
    neck = Neck(0)
    neck.goal_yaw = 160
    for now in range(cycle_ms, 2001, cycle_ms):
        neck.move(now)
    assert neck.yaw == pytest.approx(min(2 * speed, 160), abs=0.01)
