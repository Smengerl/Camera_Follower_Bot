"""Camera and face detection: which face to follow and how far it is from the centre.

Draws nothing and sends nothing.
"""
import math
from collections import namedtuple

import cv2
import mediapipe as mp
from mediapipe import Image, ImageFormat

# A detected face below this confidence is drawn but never chosen as the
# tracking target. Note the MediaPipe detector itself already drops anything
# below its own `min_detection_confidence` (default 0.5), so values under 0.5
# here have no additional effect.
MIN_DETECTION_SCORE = 0.5

# The sizes asked of the camera: the same crop, and so the same field of view, every time
FRAME_WIDTH, FRAME_HEIGHT = 640, 480
FIELD_OF_VIEW_DEG = 60.0  # horizontal; typical for a webcam, not measured (issue #21)

# image: the oriented frame; faces: all detections; target: the one to follow or None;
# error: its (x, y) offset from the centre in degrees, positive is left and up, or None
Sight = namedtuple("Sight", "image faces target error")


def make_face_detector(model_path: str):
    """Create a MediaPipe FaceDetector configured for IMAGE mode."""
    options = mp.tasks.vision.FaceDetectorOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=model_path),
        running_mode=mp.tasks.vision.RunningMode.IMAGE,
    )
    return mp.tasks.vision.FaceDetector.create_from_options(options)


def open_camera(camera_id: int):
    capture = cv2.VideoCapture(camera_id)
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)  # a camera may ignore this, the angles stay right
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
    return capture


def face_center(detection):
    """Pixel center (x, y) of a detection's bounding box."""
    bbox = detection.bounding_box
    return (
        int(bbox.origin_x + bbox.width / 2),
        int(bbox.origin_y + bbox.height / 2),
    )


def select_target(detections, center_x, center_y):
    """Choose which face to track.

    Among the detections that clear MIN_DETECTION_SCORE, pick the one whose
    bounding-box center is closest to the frame center - that is the face
    that needs the smallest gaze change, which keeps the eyes from jumping
    between people. Returns the chosen detection, or None if no detection is
    confident enough.
    """
    best = None
    best_dist_sq = None
    for detection in detections:
        if not detection.categories:
            continue
        if detection.categories[0].score < MIN_DETECTION_SCORE:
            continue
        face_x, face_y = face_center(detection)
        dist_sq = (center_x - face_x) ** 2 + (center_y - face_y) ** 2
        if best_dist_sq is None or dist_sq < best_dist_sq:
            best = detection
            best_dist_sq = dist_sq
    return best


def angles_from_centre(x, y, width, height, fov_deg=FIELD_OF_VIEW_DEG):
    """(degrees left, degrees up) of a pixel as the camera sees it, whatever its resolution."""
    focal = width / 2 / math.tan(math.radians(fov_deg) / 2)  # in pixels
    return (math.degrees(math.atan((width // 2 - x) / focal)),
            math.degrees(math.atan((height // 2 - y) / focal)))


def look(frame, detector, rotate: bool = True, flip: bool = True, fov_deg: float = FIELD_OF_VIEW_DEG) -> Sight:
    """Orient a BGR frame to match how the camera is mounted and find the face to follow."""
    if rotate:
        frame = cv2.rotate(frame, cv2.ROTATE_180)
    if flip:
        frame = cv2.flip(frame, 1)

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    faces = detector.detect(Image(image_format=ImageFormat.SRGB, data=rgb)).detections or []

    center_x, center_y = frame.shape[1] // 2, frame.shape[0] // 2
    target = select_target(faces, center_x, center_y)
    error = None
    if target is not None:
        face_x, face_y = face_center(target)
        error = angles_from_centre(face_x, face_y, frame.shape[1], frame.shape[0], fov_deg)
    return Sight(frame, faces, target, error)

