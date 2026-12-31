import os
import sys
import tempfile
import pytest

from camera_follower_bot import run_camera as rc


def test_validate_model_path_fails_on_missing(tmp_path, monkeypatch):
    missing = tmp_path / 'no_model.tflite'
    # ensure file doesn't exist
    if missing.exists():
        missing.unlink()

    with pytest.raises(SystemExit) as excinfo:
        rc.validate_model_path(str(missing))
    assert excinfo.value.code == 2


def test_validate_model_path_passes_with_file(tmp_path):
    p = tmp_path / 'model.tflite'
    p.write_bytes(b'data')
    # should not raise
    rc.validate_model_path(str(p))


def test_simulation_with_a_script_needs_neither_model_nor_camera(monkeypatch):
    from camera_follower_bot.sim import loop
    calls = []
    monkeypatch.setattr(loop, "run", lambda source, world, manager, view: calls.append((source, world.neck_ratio)))
    rc.main(["--simulate", "script", "--sim-neck-ratio", "1.6", "--model-path", "/does/not/exist"])
    assert calls == [("script", 1.6)]


def test_simulate_without_a_value_means_mouse():
    assert rc.build_parser().parse_args(["--simulate"]).simulate == "mouse"
    assert rc.build_parser().parse_args([]).simulate is None


def test_options_reach_the_camera_and_the_link(monkeypatch, tmp_path):
    from camera_follower_bot import app, vision
    model = tmp_path / "model.tflite"
    model.write_bytes(b"data")
    seen = {}
    monkeypatch.setattr(vision, "make_face_detector", lambda path: seen.update(model=path) or "detector")
    monkeypatch.setattr(vision, "open_camera", lambda camera_id: seen.update(camera=camera_id) or "capture")
    monkeypatch.setattr(app, "run", lambda link, detector, capture, rotate, flip, fov_deg: seen.update(
        link=link, rest=(detector, capture, rotate, flip, fov_deg)))
    rc.main(["--model-path", str(model), "--camera-id", "2", "--no-flip", "--serial-port", "/dev/x", "--baud", "9600", "--camera-fov", "70"])
    assert seen["model"] == str(model) and seen["camera"] == 2
    assert seen["rest"] == ("detector", "capture", True, False, 70)
    assert (seen["link"].port, seen["link"].baud) == ("/dev/x", 9600)


def test_the_3d_view_alone_starts_the_mouse_simulation(monkeypatch):
    from camera_follower_bot.sim import loop
    calls = []
    monkeypatch.setattr(rc, "open_view3d", lambda path: "view of " + path)
    monkeypatch.setattr(loop, "run", lambda source, world, manager, view: calls.append((source, view)))
    rc.main(["--view3d", "parts.zip"])
    assert calls == [("mouse", "view of parts.zip")]


def test_missing_print_files_say_where_to_get_them(tmp_path):
    with pytest.raises(SystemExit, match="README"):
        rc.open_view3d(str(tmp_path / "robot.zip"))
