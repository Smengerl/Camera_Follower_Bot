"""Face detection and target choice, on images only: no port, no window."""
import ast
import inspect
import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from camera_follower_bot import run_camera as rc
from camera_follower_bot import vision

IMAGE = os.path.join(os.path.dirname(__file__), "testimage.png")
W, H, CX, CY = 640, 480, 320, 240


class _FakeBBox:
    def __init__(self, origin_x, origin_y, width, height):
        self.origin_x = origin_x
        self.origin_y = origin_y
        self.width = width
        self.height = height


class _FakeCategory:
    def __init__(self, score):
        self.score = score


class _FakeDetection:
    def __init__(self, bbox, score):
        self.bounding_box = bbox
        self.categories = [_FakeCategory(score)]


class _FakeResults:
    def __init__(self, detections):
        self.detections = detections


def _fake_detector(detections):
    class FakeDetector:
        def detect(self, _img):
            return _FakeResults(detections)

    return FakeDetector()


def look(*detections, **orientation):
    return vision.look(np.zeros((H, W, 3), np.uint8), _fake_detector(list(detections)), **orientation)


def face(dx, dy, score=0.9):
    """A 40 px face whose centre is (dx, dy) from the middle of the picture."""
    return _FakeDetection(_FakeBBox(CX - 20 + dx, CY - 20 + dy, 40, 40), score)


def test_a_centred_face_has_no_error():
    assert look(face(0, 0, 0.98)).error == (0, 0)


def test_the_closest_confident_face_is_followed():
    near, weak_but_centred = face(20, 10), face(0, 0, 0.2)
    sight = look(face(-300, -220, 0.95), near, weak_but_centred)
    assert sight.target is near and sight.error == pytest.approx(vision.angles_from_centre(CX + 20, CY + 10, W, H))
    assert len(sight.faces) == 3  # the others are still shown


def test_no_confident_face_no_target():
    sight = look(face(0, 0, 0.3))
    assert sight.target is None and sight.error is None


def test_no_face_at_all():
    assert look().error is None


def test_the_picture_is_turned_as_the_camera_is_mounted():
    frame = np.zeros((H, W, 3), np.uint8)
    frame[0, 0] = 255
    for rotate, flip, corner in [(False, False, (0, 0)), (True, False, (H - 1, W - 1)),
                                 (False, True, (0, W - 1)), (True, True, (H - 1, 0))]:
        image = vision.look(frame, _fake_detector([]), rotate, flip).image
        assert image[corner].tolist() == [255, 255, 255], (rotate, flip)


def test_saved_picture_with_the_real_model():
    if not os.path.isfile(rc.MODEL_PATH):
        pytest.skip(f"no model at {rc.MODEL_PATH}")
    image = cv2.imread(IMAGE)
    sight = vision.look(image, vision.make_face_detector(rc.MODEL_PATH))
    assert sight.target is not None
    assert abs(sight.error[0]) <= image.shape[1] / 2 and abs(sight.error[1]) <= image.shape[0] / 2


def test_cv2_open_and_close():
    """Attempt to open the default camera and close it. Skip if no camera available."""
    cap = vision.open_camera(0)
    if not cap.isOpened():
        pytest.skip("No camera available on this system")
    cap.release()
    assert not cap.isOpened()


def test_vision_neither_sends_nor_draws():
    tree = ast.parse(Path(inspect.getfile(vision)).read_text())
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
                for alias in node.names} | {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert not [name for name in imported if "serial" in name or "link" in name or "preview" in name]
    used = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert not used & {"imshow", "waitKey", "namedWindow", "destroyAllWindows", "rectangle", "putText", "circle"}


def test_the_error_is_an_angle_and_does_not_depend_on_the_resolution():
    assert vision.angles_from_centre(0, 240, 640, 480, fov_deg=60) == pytest.approx((30, 0))  # left edge
    assert vision.angles_from_centre(320, 0, 640, 480, fov_deg=60) == pytest.approx((0, 23.41), abs=0.01)
    assert vision.angles_from_centre(100, 100, 640, 480) == pytest.approx(vision.angles_from_centre(200, 200, 1280, 960))
