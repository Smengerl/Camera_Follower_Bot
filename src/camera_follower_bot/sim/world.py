"""A virtual face and the camera in the robot's eye.

Directions are (horizontal, vertical) in degrees as the servos count them: 90 is straight ahead,
more is to the right and up.
"""
from collections import deque


class World:
    def __init__(self, neck_ratio=1.0, delay_s=0.0, fov=(64, 48), mechanics=None, sees=None):
        """`neck_ratio`: degrees of gaze per degree of neck servo. `delay_s`: how far the camera
        picture lags. `fov`: degrees the picture covers (horizontal, vertical), None sees everything.
        `mechanics`: the real gaze for six servo angles (kinematics.gaze), then every servo has its own
        ratio. `sees`: whether the camera's lids leave a point free (kinematics.camera_sees)."""
        self.mechanics = mechanics
        self.sees = sees
        self.neck_ratio = neck_ratio
        self.delay_s = delay_s
        self.fov = fov
        self._seen = deque()  # (time, error)

    def gaze(self, angles):
        """Where the camera looks, from the six angles of a status line."""
        if self.mechanics:
            hor, ver = self.mechanics(angles)
            return 90 + hor, 90 + ver
        eye_hor, eye_ver, _, _, neck_hor, neck_ver = angles
        return (90 + self.neck_ratio * (neck_hor - 90) + (eye_hor - 90),
                90 + self.neck_ratio * (neck_ver - 90) + (eye_ver - 90))

    def direction(self, error_x, error_y):
        """Direction of a face that a fixed camera looking straight ahead reports at that error."""
        return 90 - error_x, 90 + error_y

    def look(self, now_s, face, angles):
        """The error in degrees the robot's camera reports now, with its signs, or None without a face."""
        error = None
        if face is not None:
            gaze_hor, gaze_ver = self.gaze(angles)
            x = round(gaze_hor - face[0], 1)  # positive: face left of the centre
            y = round(face[1] - gaze_ver, 1)  # positive: face above the centre
            if ((self.fov is None or (abs(x) <= self.fov[0] / 2 and abs(y) <= self.fov[1] / 2))
                    and (self.sees is None or self.sees(angles, face[1] - gaze_ver))):
                error = (x, y)
        self._seen.append((now_s, error))
        shown = now_s - self.delay_s + 1e-9
        while len(self._seen) > 1 and self._seen[1][0] <= shown:
            self._seen.popleft()
        time_s, error = self._seen[0]
        return error if time_s <= shown else None
