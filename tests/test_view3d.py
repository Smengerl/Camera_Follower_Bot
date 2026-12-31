"""The 3D view's server, fed with made-up print files of the right shape."""
import io
import json
import struct
import zipfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from camera_follower_bot.sim import kinematics, loop, view3d
from camera_follower_bot.sim.world import World
from sim_clock import SimClock


def triangle(centre):
    x, y, z = centre
    corners = (x - 1, y - 1, z, x + 1, y - 1, z, x, y + 1, z)
    return struct.pack("<12fH", 0, 0, 1, *corners, 0)


def fake_zip():
    """Every part as one triangle per body, at the measured body centres."""
    bodies = {}
    for name, centre, _ in kinematics.PARTS:
        bodies.setdefault(name, []).append(triangle(centre or (0, 0, 0)))
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name, triangles in bodies.items():
            file = name.replace("E_", "EyeMech ε3.1 - ", 1) if name.startswith("E_") else name
            archive.writestr(file.replace("_", " ") + ".stl",
                             bytes(80) + struct.pack("<I", len(triangles)) + b"".join(triangles))
    return data.getvalue()


@pytest.fixture
def view():
    served = view3d.View3D(fake_zip())
    yield served
    served.close()


@pytest.fixture(autouse=True)
def restore_values():
    before = {name: getattr(view3d.tuning, name) for name in view3d.SLIDERS}
    yield
    for name, value in before.items():
        setattr(view3d.tuning, name, value)


def get(view, path, **headers):
    with urlopen(Request(view.url.rstrip("/") + path, headers=headers)) as answer:
        return answer.read()


def post(view, path, body, content_type="application/json"):
    request = Request(view.url.rstrip("/") + path, json.dumps(body).encode(), {"Content-Type": content_type})
    with urlopen(request) as answer:
        return json.loads(answer.read())


def test_every_part_is_picked_by_its_place():
    parts = view3d.load_parts(fake_zip())
    assert [group for group, _ in parts] == [group for _, _, group in kinematics.PARTS]
    assert all(len(mesh) == 36 for _, mesh in parts)


def test_page_scene_and_meshes_are_served(view):
    assert b"<canvas>" in get(view, "/")
    scene = json.loads(get(view, "/scene"))
    assert sum(p["kind"] == "servo" for p in scene) == 6
    assert len(get(view, "/mesh/0")) == 36


def test_state_follows_the_simulated_robot(view, monkeypatch):
    sim = SimClock(monkeypatch)
    for frame in range(90):
        sim.now = frame / 30
        loop.step(sim.now, (75, 90), World(mechanics=kinematics.gaze), sim.manager)
        view.show(sim.manager, (75, 90))
    state = json.loads(get(view, "/state"))
    assert state["state"] == "tracking" and state["face"] == [-15, 0]
    assert state["gaze"][0] == pytest.approx(-15, abs=3)  # it looks at the face
    assert set(state["matrices"]) == set(kinematics.pose((90,) * 6))


def test_state_goes_on_when_the_cable_is_pulled(view, monkeypatch):
    sim = SimClock(monkeypatch)
    seen = []
    for frame in range(360):
        sim.now = frame / 30
        loop.step(sim.now, (75, 90), World(mechanics=kinematics.gaze), sim.manager, plugged_in=frame < 60)
        view.show(sim.manager, (75, 90))
        seen.append(view.state.get("state"))
    assert seen[50] == "tracking" and seen[-1] not in (None, "tracking")


def test_a_slider_changes_the_running_behaviour(view):
    assert post(view, "/values", {"name": "NECK_DELAY_MS", "value": 300}) == {"ok": True}
    assert view3d.tuning.NECK_DELAY_MS == 300
    assert {v["name"]: v["value"] for v in json.loads(get(view, "/values"))}["NECK_DELAY_MS"] == 300


@pytest.mark.parametrize("body", [{"name": "NECK_DELAY_MS", "value": -1}, {"name": "LIMITS", "value": 1},
                                  {"name": "DEADZONE_EYE", "value": "1"}, {"name": "MIN_BLINK_WAIT_MS", "value": 9000}])
def test_odd_values_are_refused(view, body):
    with pytest.raises(HTTPError) as error:
        post(view, "/values", body)
    assert error.value.code == 400


def test_other_websites_cannot_reach_it(view):
    with pytest.raises(HTTPError):
        get(view, "/state", Host="evil.example")
    for path in ("/values", "/save"):
        with pytest.raises(HTTPError) as error:  # what a plain cross-site form would send
            post(view, path, {"name": "DEADZONE_EYE", "value": 1}, content_type="text/plain")
        assert error.value.code == 403


def test_saving_changes_only_the_numbers(tmp_path, monkeypatch):
    monkeypatch.undo()  # the values as they are in tuning.py, habits included
    monkeypatch.setattr(view3d.tuning, "NECK_DELAY_MS", view3d.tuning.NECK_DELAY_MS)
    monkeypatch.setattr(view3d.tuning, "DEADZONE_EYE", view3d.tuning.DEADZONE_EYE)
    path = tmp_path / "tuning.py"
    original = open(view3d.tuning.__file__, encoding="utf-8").read()
    path.write_text(original, encoding="utf-8")
    assert view3d.save_values(path) == []
    view3d.set_value("NECK_DELAY_MS", 400)
    view3d.set_value("DEADZONE_EYE", 2.5)
    assert sorted(view3d.save_values(path)) == ["DEADZONE_EYE", "NECK_DELAY_MS"]
    changed = [(a, b) for a, b in zip(original.splitlines(), path.read_text(encoding="utf-8").splitlines()) if a != b]
    assert [b.split("#")[0].split() for _, b in changed] == [["DEADZONE_EYE", "=", "2.5"], ["NECK_DELAY_MS", "=", "400"]]
    assert all(a.split("#")[1:] == b.split("#")[1:] for a, b in changed)
