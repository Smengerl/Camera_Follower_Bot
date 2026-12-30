"""The camera loop against a recording serial manager; no camera, window or model needed."""
import inspect
import re

import numpy as np

from camera_follower_bot import camera_processor as cp
from camera_follower_bot import serial_manager as sm


def test_loop_sends_a_heartbeat_without_a_face(monkeypatch):
    calls = []

    class Recorder(sm.SerialManager):
        def connect(self):
            return False

        def reconnect_if_needed(self):
            pass

        def get_status(self):
            return "tracking", (90, 90, 170, 40, 90, 90)  # makes the loop draw the robot

        def send_heartbeat(self):
            calls.append("heartbeat")
            return True

        def send_position(self, x, y):
            calls.append("position")
            return True

    class Capture:
        frames = 3

        def isOpened(self):
            return True

        def read(self):
            self.frames -= 1
            return self.frames >= 0, np.zeros((480, 640, 3), np.uint8)

        def release(self):
            pass

    class NoFaces:
        def detect(self, image):
            return type("R", (), {"detections": []})()

    monkeypatch.setattr(cp, "SerialManager", Recorder)
    monkeypatch.setattr(cp, "make_face_detector", lambda path: NoFaces())
    monkeypatch.setattr(cp, "open_camera", lambda camera_id: (Capture(), 640, 480, 320, 240))
    monkeypatch.setattr(cp.cv2, "imshow", lambda *a: None)
    monkeypatch.setattr(cp.cv2, "waitKey", lambda ms: -1)
    monkeypatch.setattr(cp.cv2, "destroyAllWindows", lambda: None)
    cp.main()
    assert calls == ["heartbeat"] * 3


def test_the_loop_only_uses_what_the_serial_manager_has():
    used = set(re.findall(r"serial_mgr\.(\w+)", inspect.getsource(cp)))
    manager = sm.SerialManager()
    assert not [name for name in used if not hasattr(manager, name)]
