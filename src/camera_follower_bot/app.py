"""The host loop: camera -> vision -> link -> preview. Everything it works with is handed in."""
import time

from camera_follower_bot import preview, vision

MIN_SEND_INTERVAL_S = 0.01  # at most ~100 positions per second


def run(link, detector, capture, rotate=True, flip=True, fov_deg=vision.FIELD_OF_VIEW_DEG):
    """Follow faces until Esc or the camera ends; then the robot is told goodbye."""
    link.connect()
    frames_sent, last_send = 0, 0.0
    try:
        while capture.isOpened():
            ok, frame = capture.read()
            if not ok:
                break
            sight = vision.look(frame, detector, rotate, flip, fov_deg)

            link.reconnect_if_needed()  # does not block
            if not link.is_ready():
                frames_sent = 0
            shown = frames_sent

            if sight.error and time.time() - last_send >= MIN_SEND_INTERVAL_S:
                # silently dropped if disconnected or not ready yet
                if link.send_position(*sight.error):
                    frames_sent += 1
                last_send = time.time()
            link.send_heartbeat()  # sends only if nothing else was sent for a second (no face)
            link.read_stdout()

            preview.draw_camera(sight, link, shown)
            if preview.show(sight.image) == preview.ESC:
                break
    finally:
        link.close()  # relaxes the servos
        capture.release()
        preview.close()
