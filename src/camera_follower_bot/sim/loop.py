"""The host loop for a simulated robot, with the face from the mouse or a script."""
import time
from functools import partial

import cv2

from camera_follower_bot import preview
from camera_follower_bot.link import SerialManager
from camera_follower_bot.sim.mock_robot import MockRobot

WINDOW = "Camera Follower Bot - simulation"

# (second, direction) of the scripted face, repeated
SCRIPT = [(0, (90, 90)), (4, (70, 90)), (9, (65, 80)), (14, (90, 90)), (19, (115, 100)), (24, (90, 90))]
SCRIPT_LENGTH_S = 28


def script_face(now_s):
    return next(face for start, face in reversed(SCRIPT) if now_s % SCRIPT_LENGTH_S >= start)


def simulated_manager(logger=None, webcam_world=None, **robot):
    """A SerialManager whose port is a MockRobot; `robot` is passed on to it.

    With `webcam_world` it takes the errors of a fixed webcam, see WebcamSimulation."""
    make = partial(WebcamSimulation, webcam_world) if webcam_world else SerialManager
    return make(port="simulation", port_factory=lambda *args, **kwargs: MockRobot(**robot),
               device_reset_seconds=0, logger_instance=logger)


class WebcamSimulation(SerialManager):
    """The webcam stands in for the world: the face it sees is placed in the robot's world."""

    def __init__(self, world, **kwargs):
        super().__init__(**kwargs)
        self.world = world
        self.view = None  # a View3D to keep up to date
        self._face = None

    def read_stdout(self):
        super().read_stdout()
        if self.view:
            self.view.show(self, self._face)

    def send_position(self, error_x, error_y):
        status = self.get_status()
        if not status:
            return False
        # shortcut: assumes World.px_per_degree for the webcam, use its field of view when that matters
        self._face = self.world.direction(error_x, error_y)
        seen = self.world.look(time.monotonic(), self._face, seeing(self, status))
        return seen is not None and super().send_position(*seen)


def seeing(manager, status):
    """The angles the camera's view depends on: where the servos are, not what was commanded."""
    actual = getattr(manager.ser, "actual_angles", None)
    return actual() if actual else status[1]


def step(now_s, face, world, manager, plugged_in=True):
    """One frame: what the robot's camera sees goes to the robot, unless the cable is pulled."""
    manager.read_stdout()  # still read then, so that the robot can be watched
    if not plugged_in:
        return
    status = manager.get_status()
    error = world.look(now_s, face, seeing(manager, status)) if status else None
    if error:
        manager.send_position(*error)
    manager.send_heartbeat()


def run(source, world, manager, view=None):
    """Show the room with face and robot until Esc. `source` is "mouse" or "script".

    Space pulls and plugs the cable."""
    mouse = [None]
    plugged_in = True
    cv2.namedWindow(WINDOW)
    if source == "mouse":
        cv2.setMouseCallback(WINDOW, lambda event, x, y, *_: mouse.__setitem__(0, preview.direction_at(x, y)))
    manager.connect()
    started = time.monotonic()
    try:
        while True:
            now = time.monotonic() - started
            face = script_face(now) if source == "script" else mouse[0]
            step(now, face, world, manager, plugged_in)
            if view:
                view.show(manager, face)
            cv2.imshow(WINDOW, preview.draw_room(face, manager.get_status(),
                                                 manager.get_stdout_buffer(max_lines=5), world, plugged_in))
            key = cv2.waitKey(30) & 0xFF
            if key == 27:
                break
            if key == ord(" "):
                plugged_in = not plugged_in
    finally:
        manager.close()
        cv2.destroyAllWindows()
