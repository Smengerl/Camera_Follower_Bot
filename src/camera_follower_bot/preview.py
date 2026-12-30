"""Draws the robot from its status line, for the real robot and the simulation alike."""
import cv2
import numpy as np

from rpi_pico_code.behaviour import tuning

ROOM_WIDTH, ROOM_HEIGHT = 640, 480
ROOM_PX_PER_DEGREE = 10
ROBOT_WIDTH, ROBOT_HEIGHT = 160, 120

WHITE, GREY, BLACK = (255, 255, 255), (110, 110, 110), (0, 0, 0)
SKIN, HEAD, ROOM = (140, 180, 230), (80, 80, 80), (40, 40, 40)


def _opening(name, angle):
    """0 = closed, 1 = open."""
    closed, opened = tuning.LIMITS[name][0], tuning.LIMITS[name][1]
    return min(max((angle - closed) / (opened - closed), 0), 1)


def _text(image, text, x, y, color=WHITE):
    cv2.putText(image, text, (int(x), int(y)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)


def draw_robot(image, status, left, top):
    """Head and eyes in a box of ROBOT_WIDTH x ROBOT_HEIGHT; `status` as from SerialManager.get_status()."""
    cv2.rectangle(image, (left, top), (left + ROBOT_WIDTH, top + ROBOT_HEIGHT), BLACK, -1)
    if status is None:
        _text(image, "robot: no status", left + 8, top + 20, GREY)
        return
    state, (eye_hor, eye_ver, lid_left, lid_right, neck_hor, neck_ver) = status
    # the head shifts with the neck, the pupils with the eyes; up on the servos is up in the picture
    x = left + ROBOT_WIDTH // 2 + int((neck_hor - 90) * 0.4)
    y = top + ROBOT_HEIGHT // 2 - int((neck_ver - 90) * 0.4)
    cv2.rectangle(image, (x - 55, y - 32), (x + 55, y + 32), HEAD, -1)
    radius = 20
    for side, name, lid in ((-1, "lid_left", lid_left), (1, "lid_right", lid_right)):
        eye_x = x + side * 27
        cv2.circle(image, (eye_x, y), radius, WHITE, -1)
        pupil = (eye_x + int((eye_hor - 90) * 0.24), y - int((eye_ver - 90) * 0.24))
        cv2.circle(image, pupil, 6, BLACK, -1)
        covered = int(round((1 - _opening(name, lid)) * 2 * radius))
        if covered:
            cv2.rectangle(image, (eye_x - radius, y - radius), (eye_x + radius, y - radius + covered), SKIN, -1)
    _text(image, state, left + 8, top + ROBOT_HEIGHT - 8)


def room_point(direction):
    """Window position of a direction (degrees) in the room view."""
    return (int(round(ROOM_WIDTH / 2 + (direction[0] - 90) * ROOM_PX_PER_DEGREE)),
            int(round(ROOM_HEIGHT / 2 - (direction[1] - 90) * ROOM_PX_PER_DEGREE)))


def direction_at(x, y):
    return (90 + (x - ROOM_WIDTH / 2) / ROOM_PX_PER_DEGREE,
            90 - (y - ROOM_HEIGHT / 2) / ROOM_PX_PER_DEGREE)


def draw_room(face, status, lines, world=None, plugged_in=True):
    """The room as seen from the robot: the face, what the robot's camera covers, and the robot."""
    image = np.full((ROOM_HEIGHT, ROOM_WIDTH, 3), ROOM, np.uint8)
    if status and world and world.width:
        x, y = room_point(world.gaze(status[1]))
        half_w = int(world.width / 2 / world.px_per_degree * ROOM_PX_PER_DEGREE)
        half_h = int(world.height / 2 / world.px_per_degree * ROOM_PX_PER_DEGREE)
        cv2.rectangle(image, (x - half_w, y - half_h), (x + half_w, y + half_h), GREY, 1)
        cv2.drawMarker(image, (x, y), GREY, cv2.MARKER_CROSS, 12, 1)
    if face:
        x, y = room_point(face)
        cv2.circle(image, (x, y), 18, SKIN, -1)
        for dx in (-7, 7):
            cv2.circle(image, (x + dx, y - 4), 2, BLACK, -1)
        cv2.ellipse(image, (x, y + 5), (8, 4), 0, 0, 180, BLACK, 1)
    draw_robot(image, status, 0, 0)
    for index, line in enumerate(lines):
        _text(image, line[:80], 8, ROOM_HEIGHT - 16 * (len(lines) - index), GREY)
    _text(image, "frame: what the robot sees", ROOM_WIDTH - 320, 16, GREY)
    _text(image, "space: pull/plug cable - Esc quits", ROOM_WIDTH - 320, 34, GREY)
    if not plugged_in:
        _text(image, "CABLE PULLED", ROOM_WIDTH - 320, 56)
    return image
