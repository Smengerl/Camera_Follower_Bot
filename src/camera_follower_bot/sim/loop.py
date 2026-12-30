"""The host loop for a simulated robot, with the face from the mouse or a script."""
import time

import cv2

from camera_follower_bot import preview
from camera_follower_bot.serial_manager import SerialManager
from camera_follower_bot.sim.mock_robot import MockRobot

WINDOW = "Camera Follower Bot - simulation"

# (second, direction) of the scripted face, repeated
SCRIPT = [(0, (90, 90)), (4, (70, 90)), (9, (65, 80)), (14, (90, 90)), (19, (115, 100)), (24, (90, 90))]
SCRIPT_LENGTH_S = 28


def script_face(now_s):
    return next(face for start, face in reversed(SCRIPT) if now_s % SCRIPT_LENGTH_S >= start)


def simulated_manager(cls=SerialManager, logger=None, **robot):
    """A SerialManager (or subclass) whose port is a MockRobot; `robot` is passed on to it."""
    return cls(port="simulation", port_factory=lambda *args, **kwargs: MockRobot(**robot),
               device_reset_seconds=0, logger_instance=logger)


class WebcamSimulation(SerialManager):
    """The webcam stands in for the world: the face it sees is placed in the robot's world."""
    world = None  # set by run_camera

    def send_position(self, error_x, error_y):
        status = self.get_status()
        if not status:
            return False
        # shortcut: assumes World.px_per_degree for the webcam, use its field of view when that matters
        seen = self.world.look(time.monotonic(), self.world.direction(error_x, error_y), status[1])
        return seen is not None and super().send_position(*seen)


def step(now_s, face, world, manager):
    """One frame: what the robot's camera sees goes to the robot."""
    manager.read_stdout()
    status = manager.get_status()
    error = world.look(now_s, face, status[1]) if status else None
    if error:
        manager.send_position(*error)
    manager.send_heartbeat()


def run(source, world, manager):
    """Show the room with face and robot until Esc. `source` is "mouse" or "script"."""
    mouse = [None]
    cv2.namedWindow(WINDOW)
    if source == "mouse":
        cv2.setMouseCallback(WINDOW, lambda event, x, y, *_: mouse.__setitem__(0, preview.direction_at(x, y)))
    manager.connect()
    started = time.monotonic()
    try:
        while True:
            now = time.monotonic() - started
            face = script_face(now) if source == "script" else mouse[0]
            step(now, face, world, manager)
            cv2.imshow(WINDOW, preview.draw_room(face, manager.get_status(),
                                                 manager.get_stdout_buffer(max_lines=5), world))
            if cv2.waitKey(30) & 0xFF == 27:
                break
    finally:
        manager.close()
        cv2.destroyAllWindows()
