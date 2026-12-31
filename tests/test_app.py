"""The host loop with a recording link, a fake camera and a fake detector."""
import inspect
import re
import types

import numpy as np
import pytest

from camera_follower_bot import app, preview
from camera_follower_bot import link as sm


class Recorder(sm.SerialManager):
    def __init__(self):
        super().__init__()
        self.calls = []

    def connect(self):
        self.calls.append("connect")

    def reconnect_if_needed(self):
        pass

    def send_heartbeat(self):
        self.calls.append("heartbeat")

    def send_position(self, x, y):
        self.calls.append((x, y))
        return True

    def get_status(self):
        return "tracking", (90, 90, 170, 40, 90, 90)  # makes the preview draw the robot

    def close(self):
        self.calls.append("close")


class Capture:
    def __init__(self, frames):
        self.frames, self.released = frames, False

    def isOpened(self):
        return True

    def read(self):
        self.frames -= 1
        return self.frames >= 0, np.zeros((480, 640, 3), np.uint8)

    def release(self):
        self.released = True


def detector(faces):
    return types.SimpleNamespace(detect=lambda image: types.SimpleNamespace(detections=faces))


@pytest.fixture(autouse=True)
def no_window(monkeypatch):
    keys = []
    monkeypatch.setattr(preview.cv2, "imshow", lambda *a: None)
    monkeypatch.setattr(preview.cv2, "waitKey", lambda ms: keys.pop(0) if keys else -1)
    monkeypatch.setattr(preview.cv2, "destroyAllWindows", lambda: None)
    return keys


def test_without_a_face_it_sends_heartbeats_and_says_goodbye_at_the_end():
    link, capture = Recorder(), Capture(3)
    app.run(link, detector([]), capture)
    assert link.calls == ["connect"] + ["heartbeat"] * 3 + ["close"]
    assert capture.released


def test_a_face_is_sent():
    box = types.SimpleNamespace(origin_x=200, origin_y=220, width=40, height=40)
    face = types.SimpleNamespace(bounding_box=box, categories=[types.SimpleNamespace(score=0.9)])
    link = Recorder()
    app.run(link, detector([face]), Capture(1), rotate=False, flip=False)
    assert link.calls == ["connect", pytest.approx((10.23, 0), abs=0.01), "heartbeat", "close"]


def test_escape_ends_the_loop(no_window):
    no_window.extend([-1, preview.ESC])
    link = Recorder()
    app.run(link, detector([]), Capture(10))
    assert link.calls.count("heartbeat") == 2 and link.calls[-1] == "close"


def test_app_and_preview_only_use_what_the_link_has():
    used = set(re.findall(r"\blink\.(\w+)", inspect.getsource(app) + inspect.getsource(preview)))
    link = sm.SerialManager()
    assert used and not [name for name in used if not hasattr(link, name)]
