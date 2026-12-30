"""Turns time and what the camera reports into a pose."""
from . import eyes, lids, tuning
from .blink import Blink
from .neck import Neck


class Brain:
    def __init__(self, now_ms, randint):
        self.blink = Blink(randint)
        self.neck = Neck(now_ms)
        self.pose = {}  # servo -> angle; a servo appears with its first command
        self.blinking = False
        self.neck_aimed = False

    def step(self, now_ms, target):
        """One cycle; `target` is the face's pixel error (x, y) or None.

        If `blinking` is set afterwards, the pose has the lids closed: show it for BLINK_TIME_S,
        then call after_blink().
        """
        hor = self.pose.get("eyes_hor", tuning.default("eyes_hor"))
        ver = self.pose.get("eyes_ver", tuning.default("eyes_ver"))
        if target:
            hor, ver = eyes.follow(hor, ver, *target)
        self.pose["eyes_hor"], self.pose["eyes_ver"] = hor, ver
        self.neck_aimed = False
        self.blinking = self.blink.due(now_ms)
        if self.blinking:
            self.pose["lid_left"], self.pose["lid_right"] = lids.closed()
            return self.pose
        return self.after_blink(now_ms)

    def after_blink(self, now_ms):
        """The rest of the cycle: lids and neck."""
        hor, ver = self.pose["eyes_hor"], self.pose["eyes_ver"]
        self.pose["lid_left"], self.pose["lid_right"] = lids.follow(ver)
        self.neck_aimed = self.neck.watch(now_ms, hor, ver)
        if self.neck.move(now_ms):
            self.pose["neck_hor"], self.pose["neck_ver"] = self.neck.hor, self.neck.ver
        return self.pose

    def rest(self):
        """The servos have been moved to their defaults by someone else (servo sweep)."""
        for name in self.pose:
            self.pose[name] = tuning.default(name)
        self.neck.hor = tuning.default("neck_hor")
        self.neck.ver = tuning.default("neck_ver")
