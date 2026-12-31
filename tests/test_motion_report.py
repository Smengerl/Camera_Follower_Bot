"""The numbers that show whether a change made the movement better."""
import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("motion_report",
                                              Path(__file__).parents[1] / "scripts" / "motion_report.py")
motion_report = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(motion_report)


def test_the_same_scene_gives_the_same_numbers_and_leaves_no_trace():
    from camera_follower_bot import link
    clock = link.time
    first, second = motion_report.jump((110, 90)), motion_report.jump((110, 90))
    assert first == second and link.time is clock
    assert 0 <= first["overshoot"] < 30 and 0 < first["head_share"] < 1
