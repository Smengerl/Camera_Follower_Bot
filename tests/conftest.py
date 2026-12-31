import pytest

from pico_harness import Bot


@pytest.fixture
def bot(monkeypatch):
    return Bot(monkeypatch)


@pytest.fixture(autouse=True)
def no_habits(monkeypatch):
    """Most tests measure how the robot follows; what it does of its own accord would blur that."""
    from behaviour import tuning
    for name in ("LOOK_AWAY_DEG", "IDLE_GLANCE_DEG", "BETWEEN_EYES_DEG"):
        monkeypatch.setattr(tuning, name, 0)
