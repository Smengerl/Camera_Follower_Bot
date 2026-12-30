import os
import time
import cv2
import mediapipe as mp
from mediapipe import Image, ImageFormat
from camera_follower_bot.serial_manager import SerialManager
from camera_follower_bot import preview


# ---------------------------
# Configuration / constants
# ---------------------------
CAMERA_ID = 0 # Default camera index for OpenCV
ROTATE_CAMERA = True # Rotate camera image by 180 degrees
FLIP_CAMERA = True # Flip camera image horizontally

HERE = os.path.dirname(__file__)
MODEL_PATH = os.path.join(HERE, "../../models/blaze_face_short_range.tflite")

MAX_STDOUT_DISPLAY_LINE_LENGTH = 80  # Maximum characters to display per stdout line
MAX_STDOUT_DISPLAY_LINE_NUMBERS = 10  # Maximum lines to display of stdout buffer

# A detected face below this confidence is drawn but never chosen as the
# tracking target. Note the MediaPipe detector itself already drops anything
# below its own `min_detection_confidence` (default 0.5), so values under 0.5
# here have no additional effect.
MIN_DETECTION_SCORE = 0.5





def make_face_detector(model_path: str):
    """Create and return a MediaPipe FaceDetector configured for IMAGE mode.

    Keeping creation in one function makes it easier to swap models or options.
    """
    BaseOptions = mp.tasks.BaseOptions
    FaceDetector = mp.tasks.vision.FaceDetector
    FaceDetectorOptions = mp.tasks.vision.FaceDetectorOptions
    VisionRunningMode = mp.tasks.vision.RunningMode

    options = FaceDetectorOptions(
        base_options=BaseOptions(model_asset_path=model_path),
        running_mode=VisionRunningMode.IMAGE,
    )
    detector = FaceDetector.create_from_options(options)
    return detector



def open_camera(camera_id: int):
    """Open camera and return capture plus frame center coordinates.

    A single warm-up frame is grabbed to size the frame: several OpenCV
    backends report 0 for CAP_PROP_FRAME_WIDTH/HEIGHT until the first frame
    has actually been captured, which would put the tracking center at (0, 0).
    That frame is only used for measurement; the main loop reads fresh frames.

    Returns: (cap, frame_width, frame_height, center_x, center_y)
    """
    cap = cv2.VideoCapture(camera_id)

    ret, frame = cap.read()
    if ret and frame is not None:
        frame_height, frame_width = frame.shape[:2]
    else:
        # Camera not ready (or not present) - fall back to the reported
        # properties; the main loop's `cap.isOpened()` / `ret` checks handle
        # a genuinely dead camera.
        frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    center_x = frame_width // 2
    center_y = frame_height // 2
    return cap, frame_width, frame_height, center_x, center_y




def _detection_center(detection):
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
        face_x, face_y = _detection_center(detection)
        dist_sq = (center_x - face_x) ** 2 + (center_y - face_y) ** 2
        if best_dist_sq is None or dist_sq < best_dist_sq:
            best = detection
            best_dist_sq = dist_sq
    return best


def process_frame(frame, detector, center_x, center_y, rotate_camera: bool = ROTATE_CAMERA, flip_camera: bool = FLIP_CAMERA):
    """Process a BGR OpenCV frame, run face detection and return (annotated_frame, error_x, error_y).

    Steps:
    - rotate / flip to match camera orientation (parametrizable)
    - convert BGR->RGB and build MediaPipe Image
    - detect faces and annotate frame with bbox + confidence
    - compute pixel error relative to frame center
    """
    # Normalize orientation to match how the camera is mounted
    if rotate_camera:
        frame = cv2.rotate(frame, cv2.ROTATE_180)
    if flip_camera:
        frame = cv2.flip(frame, 1)

    # Convert BGR to RGB for mediapipe
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    # OpenCV-Frame → MediaPipe Image
    mp_image = Image(image_format=ImageFormat.SRGB, data=rgb)

    # Run face detection (returns a DetectionResults object)
    results = detector.detect(mp_image)

    error_x = None
    error_y = None

    if results.detections:
        # Pick one face to follow: the confident-enough detection nearest the
        # current view center (smallest required gaze change).
        target = select_target(results.detections, center_x, center_y)

        for detection in results.detections:
            bbox = detection.bounding_box
            score = detection.categories[0].score if detection.categories else 0.0

            # Target box is green; other / rejected faces are drawn dimmer.
            color = (0, 255, 0) if detection is target else (0, 170, 170)
            cv2.rectangle(
                frame,
                (bbox.origin_x, bbox.origin_y),
                (bbox.origin_x + bbox.width, bbox.origin_y + bbox.height),
                color,
                2,
            )
            cv2.putText(
                frame,
                f"{score:.2f}",
                (bbox.origin_x, max(10, bbox.origin_y - 5)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                1,
            )

        if target is not None:
            face_x, face_y = _detection_center(target)
            # Pixel error: positive means target is left/up relative to center
            error_x = center_x - face_x
            error_y = center_y - face_y

    return frame, error_x, error_y


def main():
    # Serial manager handles reconnects with backoff
    serial_mgr = SerialManager()
    # Try an immediate connect
    serial_mgr.connect()
    last_send = 0

    # Create face detector
    detector = make_face_detector(MODEL_PATH)

    # Open camera and compute center
    cap, frame_width, frame_height, center_x, center_y = open_camera(CAMERA_ID)

    frames_sent_since_reconnect = 0

    try:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            annotated, error_x, error_y = process_frame(frame, detector, center_x, center_y, ROTATE_CAMERA, FLIP_CAMERA)

            # Attempt non-blocking reconnects if needed
            serial_mgr.reconnect_if_needed()
            
            if not serial_mgr.is_connected():
                # Show human-friendly error text on frame
                frames_sent_since_reconnect = 0
                cv2.putText(
                    img=annotated,
                    text=f"Not connected (Port: {serial_mgr.port}, Baud: {serial_mgr.baud}) - Press Esc to exit",
                    org=(10, 25),
                    color=(0, 0, 255),
                    fontFace=cv2.FONT_HERSHEY_SIMPLEX,
                    fontScale=0.7)
            elif not serial_mgr.is_ready():
                # Port open but the board is still resetting; sends are dropped
                frames_sent_since_reconnect = 0
                cv2.putText(
                    img=annotated,
                    text="Connecting (device resetting) - Press Esc to exit",
                    org=(10, 25),
                    color=(0, 165, 255),
                    fontFace=cv2.FONT_HERSHEY_SIMPLEX,
                    fontScale=0.7)
            else:
                cv2.putText(
                    img=annotated,
                    text=f"Connected - Frames sent: {frames_sent_since_reconnect} - Press Esc to exit",
                    org=(10, 25),
                    color=(255, 255, 255),
                    fontFace=cv2.FONT_HERSHEY_SIMPLEX,
                    fontScale=0.7)

            if error_x is not None and error_y is not None:

                # Show human-friendly error text on frame
                text = f"Error X: {error_x} px, Error Y: {error_y} px"

                # Throttle serial sending to ~100Hz
                now = time.time()
                if now - last_send >= 0.01:
                    # send via manager (silently drops if disconnected or the
                    # board is still resetting)
                    if serial_mgr.send_position(error_x, error_y):
                        frames_sent_since_reconnect += 1
                    last_send = now
            else:
               text = f"No face detected"
                 
            # Display detection results
            cv2.putText(
                img=annotated,
                text=text,
                org=(10, frame_height - 20),
                color=(255, 255, 255),
                fontFace=cv2.FONT_HERSHEY_SIMPLEX,
                fontScale=0.7,
            )

            # sends only if nothing else was sent for a second (no face)
            serial_mgr.send_heartbeat()

            # Read any available stdout from the device
            serial_mgr.read_stdout()

            # Display stdout from the device (last MAX_STDOUT_DISPLAY_LINES lines)
            stdout_lines = serial_mgr.get_stdout_buffer(max_lines=MAX_STDOUT_DISPLAY_LINE_NUMBERS)
            if stdout_lines:
                y_offset = 80  # Start below connection status
                for idx, line in enumerate(stdout_lines):
                    # Truncate long lines to fit on screen
                    display_line = line[:MAX_STDOUT_DISPLAY_LINE_LENGTH] if len(line) > MAX_STDOUT_DISPLAY_LINE_LENGTH else line
                    cv2.putText(
                        img=annotated,
                        text=display_line,
                        org=(10, y_offset + idx * 20),
                        color=(255, 255, 255) if serial_mgr.is_connected() else (100, 100, 100),
                        fontFace=cv2.FONT_HERSHEY_SIMPLEX,
                        fontScale=0.7,
                    )

            # what the robot reports about itself, top right
            status = serial_mgr.get_status()
            if status:
                preview.draw_robot(annotated, status, annotated.shape[1] - preview.ROBOT_WIDTH, 40)

            # Display the annotated frame
            cv2.imshow('Mediapipe Face Tracking', annotated)

            if cv2.waitKey(1) & 0xFF == 27:  # ESC to quit
                break
    finally:
        # Gracefully close serial connection (will relax servos)
        serial_mgr.close()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == '__main__':
    main()


# Cameraside notes:
# - X error: negative if Right, Positive if Left
# - Y error: Positive if Up, Negative if Down
# Servos:
#  - X direction: Right is 90>140, Left is 40>90
#  - Y direction: Up is 90>140, Down is 40>140

# Therefore:
# X: if negative: LR++, if positive, LR--
# Y: if negative: UD--, if positive, UD++

# Neck:
# X: 90+ is Right, 90- is Left
# Y: 90+ is UP, 90- is DOWN

# Therefore:
# X: If LR target is 40>90, Eyes looking left, Neck must turn left: BaseX--
# Y: If UD target is 90>140, Eyes looking up, Neck must look up: BaseY++

# BaseX=40 centres LR=50
# BaseX=130 centres LR=140

# BaseY=140 centres UD=140
# BaseY=40 centres UD=40