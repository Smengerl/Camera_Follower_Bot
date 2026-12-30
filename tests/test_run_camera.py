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
    monkeypatch.setattr(loop, "run", lambda source, world, manager: calls.append((source, world.neck_ratio)))
    rc.main(["--simulate", "script", "--sim-neck-ratio", "1.6", "--model-path", "/does/not/exist"])
    assert calls == [("script", 1.6)]


def test_simulate_without_a_value_means_mouse():
    assert rc.build_parser().parse_args(["--simulate"]).simulate == "mouse"
    assert rc.build_parser().parse_args([]).simulate is None
