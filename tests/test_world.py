from camera_follower_bot.sim.world import World

AHEAD = (90, 90, 170, 40, 90, 90)


def test_error_has_the_camera_signs():
    world = World(px_per_degree=10)
    assert world.look(0, (90, 90), AHEAD) == (0, 0)
    assert world.look(0, (100, 90), AHEAD) == (-100, 0)  # face to the right: negative, like the camera
    assert world.look(0, (90, 100), AHEAD) == (0, 100)   # face above: positive


def test_neck_and_eyes_add_up_to_the_gaze():
    angles = (100, 80, 170, 40, 110, 90)
    assert World(neck_ratio=0.5).gaze(angles) == (110, 80)
    assert World(px_per_degree=10, neck_ratio=0.5).look(0, (110, 80), angles) == (0, 0)


def test_face_outside_the_picture_is_not_seen():
    world = World(px_per_degree=10, width=640, height=480)
    assert world.look(0, (120, 90), AHEAD) == (-300, 0)
    assert world.look(0, (130, 90), AHEAD) is None
    assert world.look(0, None, AHEAD) is None


def test_camera_delay():
    world = World(delay_s=0.2)
    assert world.look(0.0, (100, 90), AHEAD) is None
    assert world.look(0.1, (90, 90), AHEAD) is None
    assert world.look(0.2, (90, 90), AHEAD) == (-100, 0)
    assert world.look(0.3, (90, 90), AHEAD) == (0, 0)


def test_direction_of_a_face_seen_by_a_fixed_webcam():
    assert World(px_per_degree=10).direction(-100, 50) == (100, 95)


def test_a_face_behind_the_lid_is_not_seen():
    world = World(mechanics=lambda angles: (0, 0), sees=lambda angles, up: up < 10)
    assert world.look(0, (90, 95), (90,) * 6) == (0, 50)
    assert world.look(1, (90, 105), (90,) * 6) is None
