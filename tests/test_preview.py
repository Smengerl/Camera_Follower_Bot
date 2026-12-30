"""Drawing works on a plain image, without a window."""
import numpy as np

from camera_follower_bot import preview


def draw(status):
    image = np.zeros((200, 300, 3), np.uint8)
    preview.draw_robot(image, status, 0, 0)
    return image


def test_every_part_of_the_status_shows():
    base = (90, 90, 170, 10, 90, 90)
    pictures = [draw(("tracking", base))]
    for index, value in [(0, 140), (1, 40), (2, 90), (3, 90), (4, 120), (5, 60)]:
        angles = list(base)
        angles[index] = value
        pictures.append(draw(("tracking", tuple(angles))))
    pictures += [draw(("sleep", base)), draw(None)]
    assert len({picture.tobytes() for picture in pictures}) == len(pictures)


def test_room_view_draws_face_and_robot():
    status = ("tracking", (90, 90, 170, 10, 90, 90))
    with_face = preview.draw_room((100, 90), status, ["I: hello"])
    assert with_face.shape == (preview.ROOM_HEIGHT, preview.ROOM_WIDTH, 3)
    assert (with_face != preview.draw_room(None, status, ["I: hello"])).any()


def test_window_and_direction_are_inverse():
    assert preview.direction_at(*preview.room_point((100, 80))) == (100, 80)
