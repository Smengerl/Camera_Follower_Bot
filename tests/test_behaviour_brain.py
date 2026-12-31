"""The brain's states, and what `behaviour/` and the app are allowed to depend on."""
import ast

import pytest
import importlib
import sys
from pathlib import Path

from behaviour import tuning
from behaviour.brain import Brain, FALLING_ASLEEP, IDLE, SLEEP, TRACKING, WAKING
from rpi_pico_code import protocol

PICO = Path(__file__).parent.parent / "src" / "rpi_pico_code"


def make():
    return Brain(0, lambda low, high: high)


def test_state_names_are_those_of_the_protocol():
    assert {TRACKING, IDLE, FALLING_ASLEEP, SLEEP, WAKING} <= set(protocol.STATES)


def test_a_blink_lasts_two_cycles_and_never_blocks():
    brain = make()
    lids = [brain.step(now, None, False)["lid_left"] for now in (0, 100, 200, 300)]
    assert lids == [90, 90, 170, 170]


def test_one_hour_connected_without_a_face_and_it_never_sleeps():
    brain = make()
    states = {brain.step(now, None, True) and brain.state for now in range(0, 3600 * 1000, 100)}
    assert states == {IDLE}


def test_the_eyes_settle_while_the_head_turns():
    brain = make()  # always the largest random value: looks at +30/+15 degrees
    poses = [dict(brain.step(now, None, False)) for now in range(0, 5000, 100)]
    assert poses[31]["eyes_hor"] == 120 and poses[31]["neck_hor"] == 90  # eyes first
    # the head takes 18 of the 30 degrees, for which its servo has to turn further; same direction
    assert poses[-1]["neck_hor"] == pytest.approx(90 + 18 * 38 / 28) and poses[-1]["eyes_hor"] == pytest.approx(102)


def test_behaviour_imports_nothing_but_itself():
    for path in (PICO / "behaviour").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            assert not isinstance(node, ast.Import), path.name
            if isinstance(node, ast.ImportFrom):
                assert node.level == 1, f"{path.name} imports {node.module}"


def test_app_loads_without_machine(monkeypatch):
    monkeypatch.setitem(sys.modules, "machine", None)  # any import of it now fails
    monkeypatch.delitem(sys.modules, "app", raising=False)
    importlib.import_module("app")


def follow_to_the_side(brain, x_error=-102.6, y_error=0, until=4000):
    """A face far off centre, long enough for the head to follow."""
    for now in range(0, until, 100):
        brain.step(now, (x_error if now == 100 else 0, y_error if now == 100 else 0), True)
    return brain


def test_after_off_the_head_stays_where_it_was():
    brain = follow_to_the_side(make())
    angles = tuple(brain.pose[name] for name in tuning.SERVOS)
    assert brain.pose["neck_hor"] > 90
    brain.hold_still(True)
    brain.resume(10000, angles, after_sweep=False)
    for now in range(10100, 11000, 100):
        pose = brain.step(now, (0, 0), True)
    assert pose["neck_hor"] >= angles[4]


def test_falling_asleep_never_lifts_the_head():
    brain = follow_to_the_side(make(), x_error=0, y_error=-999.9)  # face far below
    low = brain.pose["neck_ver"]
    assert low < tuning.SLEEP_NECK_VER
    brain.goodbye()
    for now in range(4000, 6000, 100):
        brain.step(now, None, False)
    assert brain.state == SLEEP and brain.pose["neck_ver"] == low


def test_the_neck_delay_starts_anew_when_a_face_reappears():
    brain = make()
    brain.step(100, (-102.6, 0), True)  # eyes far off centre, but not for long
    for now in range(200, 600, 100):
        brain.step(now, (0, 0), True)
    for now in range(600, 4000, 100):  # face gone, then tracking ends
        brain.step(now, None, True)
    brain.step(4000, (-102.6, 0), True)
    assert not brain.neck_aimed
