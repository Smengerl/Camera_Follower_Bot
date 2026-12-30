import pytest

from pico_harness import Bot


@pytest.fixture
def bot(monkeypatch):
    return Bot(monkeypatch)
