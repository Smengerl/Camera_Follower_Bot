"""What the robot does of its own accord: look away (#34), small glances (#35), aim between the eyes (#36)."""
import pytest

from behaviour import tuning
from behaviour.brain import Brain
from test_gaze_target import gaze_of


@pytest.fixture
def habits(monkeypatch):
    """The other tests switch the habits off, see conftest."""
    def on(**values):
        for name, value in values.items():
            monkeypatch.setattr(tuning, name, value)
    return on


def follow(face, seconds):
    """(time, gaze, neck servo) while the robot looks at a face that stands still."""
    brain = Brain(0, lambda low, high: high)
    gazes, rows = [(0, (0.0, 0.0))], []
    for now in range(20, int(seconds * 1000) + 1, 20):
        error = None
        if now % 40 == 0:
            yaw, pitch = [gaze for ms, gaze in gazes if ms <= max(0, now - 150)][-1]
            error = (yaw - face[0], face[1] - pitch)
        pose = brain.step(now, error, True)
        gazes.append((now, gaze_of(pose)))
        rows.append((now / 1000, gazes[-1][1], pose["neck_hor"]))
    return rows


def test_after_a_while_it_looks_away_and_back_without_moving_the_head(habits):
    habits(LOOK_AWAY_DEG=12, EYE_CONTACT_MIN_MS=2000, EYE_CONTACT_MAX_MS=3000, LOOK_AWAY_MS=800)
    rows = follow((10, 0), 5)
    away = [t for t, gaze, _ in rows if t > 1 and abs(gaze[0] - 10) > 8]
    assert 3.0 <= away[0] <= 3.2 and 3.7 <= away[-1] <= 4.0
    assert all(gaze == pytest.approx((10, 0), abs=2) for t, gaze, _ in rows if 1 < t < 3 or t > 4.2)
    assert {neck for _, _, neck in rows} == {90}


def test_both_eyes_aim_so_that_the_point_between_them_is_on_the_face(habits):
    habits(BETWEEN_EYES_DEG=4.0)
    assert follow((10, 0), 2)[-1][1] == pytest.approx((6, 0), abs=1.5)  # the camera eye looks past it


def test_without_a_face_small_glances_come_between_the_big_ones(habits):
    habits(IDLE_GLANCE_DEG=4, IDLE_GLANCE_MIN_MS=500, IDLE_GLANCE_MAX_MS=1000,
           IDLE_GAZE_MIN_MS=5000, IDLE_GAZE_MAX_MS=5000)
    turns = iter([1, -1, -1, 1] * 20)
    brain = Brain(0, lambda low, high: next(turns) * high if low == -high and high == 4 else high)
    targets = []
    for now in range(0, 7000, 20):  # one big look at 3 s, the next at 8 s
        brain.step(now, None, False)
        if not targets or targets[-1] != brain.target:
            targets.append(brain.target)
    assert targets == [(0.0, 0.0), (30, 15), (34, 11), (26, 19), (34, 11)]
