"""The brain's two-phase cycle, and what `behaviour/` and the app are allowed to depend on."""
import ast
import importlib
import sys
from pathlib import Path

from behaviour.brain import Brain

PICO = Path(__file__).parent.parent / "src" / "rpi_pico_code"


def make():
    return Brain(0, lambda low, high: 3000)


def test_blink_cycle_has_two_phases():
    brain = make()
    pose = brain.step(100, None)
    assert brain.blinking
    assert pose == {"eyes_hor": 90, "eyes_ver": 90, "lid_left": 90, "lid_right": 90}  # neck not driven yet
    pose = brain.after_blink(300)
    assert (pose["lid_left"], pose["lid_right"], pose["neck_hor"], pose["neck_ver"]) == (170, 40, 90, 90)


def test_cycle_without_blink_is_complete_after_step():
    brain = make()
    brain.step(100, None)
    brain.after_blink(300)
    pose = brain.step(400, (-200, 0))
    assert not brain.blinking and pose["eyes_hor"] > 90


def test_rest_forgets_where_the_servos_were():
    brain = make()
    brain.step(100, (-9999, 0))
    brain.after_blink(300)
    brain.rest()
    assert brain.pose["eyes_hor"] == 90 and brain.neck.hor == 90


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
