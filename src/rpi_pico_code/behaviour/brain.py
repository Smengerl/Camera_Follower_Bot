"""The robot's state and, in every state, its pose."""
from . import eyes, lids, mechanics, sleep, tuning
from .blink import Blink
from .contact import Contact
from .idle import Idle
from .neck import Neck

# the names are the ones of the status line, see protocol.py
TRACKING, IDLE, FALLING_ASLEEP, SLEEP, WAKING = "tracking", "idle", "falling_asleep", "sleep", "waking"
_ASLEEP = (FALLING_ASLEEP, SLEEP)
_AROUND_MS = 150  # the delay of a picture is only known this well


class Brain:
    def __init__(self, now_ms, randint):
        self.blink = Blink(randint)
        self.neck = Neck(now_ms)
        self.idle = Idle(randint)
        self.contact = Contact(randint)
        self.pose = {name: tuning.default(name) for name in tuning.SERVOS}
        self.blinked = False
        self.neck_aimed = False
        self._face_ms = 0
        self.target = (0.0, 0.0)  # (yaw, pitch) the robot wants to look at, degrees from straight ahead
        self._gazes = []          # (ms, where it looked then), for pictures that arrive late
        self._step_ms = now_ms
        self._since_ms = 0
        self._from = self.pose
        self._start(now_ms)

    def _start(self, now_ms):
        """As after switching on: look around, sleep later if no computer shows up."""
        self.state = IDLE
        self._started_ms = now_ms
        self._connected = False
        self._had_computer = False
        self.idle.restart(now_ms + tuning.IDLE_AFTER_MS)

    def goodbye(self):
        """The computer signs off; the next cycle treats this like a lost connection, but at once."""
        self._connected = True
        self._had_computer = True

    def _connection_ended(self, connected):
        ended = self._connected and not connected
        self._connected = connected
        self._had_computer = self._had_computer or connected
        return ended

    def step(self, now_ms, error, connected):
        """One cycle. `error` is where a new picture shows the face, (left, up) in degrees from its middle, or None.

        Returns the pose to show, or None while asleep: then the servos are to be released.
        """
        self.blinked = self.neck_aimed = False
        # after a pause (switched off, servo sweep) do not make up for the whole time at once
        self._seconds = min(now_ms - self._step_ms, 100) / 1000.0
        self._step_ms = now_ms
        ended = self._connection_ended(connected)
        asleep = self.state in _ASLEEP
        nobody = not self._had_computer and now_ms - self._started_ms >= tuning.SLEEP_AFTER_START_MS
        if connected and asleep:
            self._enter(WAKING, now_ms)
        elif not asleep and (ended or nobody):
            self._enter(FALLING_ASLEEP, now_ms)

        if self.state == SLEEP:
            return None
        if self.state in (FALLING_ASLEEP, WAKING):
            return self._transition(now_ms)
        return self._awake(now_ms, error)

    def hold_still(self, connected):
        """A switch forbids movement (off, servo sweep): only notice the computer coming and going."""
        if self._connection_ended(connected):
            self.state = SLEEP
        elif connected and self.state in _ASLEEP:
            self.state = IDLE

    def resume(self, now_ms, angles, after_sweep):
        """Back from off or the servo sweep; `angles` is where the servos are, in tuning.SERVOS order."""
        self.pose = dict(zip(tuning.SERVOS, angles))
        self.neck.place(now_ms, self.pose["neck_hor"], self.pose["neck_ver"])
        self._gazes = []
        self.target = self._gaze()
        if after_sweep:  # it may have left everything anywhere: look ahead again, the head returns at its speed
            self.target = (0.0, 0.0)
            self.neck.look(0, 0)
        if self._connected:
            self.state = IDLE
            self.idle.restart(now_ms + tuning.IDLE_AFTER_MS)
        else:
            self._start(now_ms)  # switching on by hand counts like power-on

    def _enter(self, state, now_ms):
        self.state = state
        self._since_ms = now_ms
        self._from = dict(self.pose)
        self._gazes = []

    def _transition(self, now_ms):
        falling = self.state == FALLING_ASLEEP
        duration = tuning.FALL_ASLEEP_MS if falling else tuning.WAKE_MS
        progress = min(1.0, (now_ms - self._since_ms) / duration)
        self.pose = (sleep.falling if falling else sleep.waking)(self._from, progress)
        self.neck.place(now_ms, self.pose["neck_hor"], self.pose["neck_ver"])
        if progress >= 1.0:
            if falling:
                self.state = SLEEP
            else:
                self.state = IDLE
                self.target = self._gaze()
                self.idle.restart(now_ms)  # a first look around right away
        return self.pose

    def _gaze(self):
        return mechanics.gaze(self.neck.yaw, self.neck.pitch,
                              mechanics.eye_yaw(self.pose["eyes_hor"]), mechanics.eye_pitch(self.pose["eyes_ver"]))

    def _seen(self, now_ms, error):
        """A picture: the face is `error` away from where the robot looked when it was taken.

        When exactly that was is not known, so the face is somewhere in a range; the target moves only
        as far as needed to be in it. That way a movement is never counted twice."""
        taken = now_ms - tuning.CAMERA_DELAY_MS
        gazes = [gaze for ms, gaze in self._gazes if abs(ms - taken) <= _AROUND_MS] or [self._gaze()]
        yaws, pitches = [yaw for yaw, _ in gazes], [pitch for _, pitch in gazes]
        yaw, pitch = self.target
        if abs(error[0]) > tuning.DEADZONE_EYE:
            yaw = min(max(yaw, min(yaws) - error[0]), max(yaws) - error[0])
        if abs(error[1]) > tuning.DEADZONE_EYE:
            pitch = min(max(pitch, min(pitches) + error[1]), max(pitches) + error[1])
        self.target = (yaw, pitch)

    def _awake(self, now_ms, error):
        before = self.target
        if error:
            self._face_ms = now_ms
            if self.state != TRACKING:
                self.state = TRACKING
                self.neck.forget()
                self.contact.restart(now_ms)
            self._seen(now_ms, error)
        elif self.state == TRACKING and now_ms - self._face_ms >= tuning.IDLE_AFTER_MS:
            self.state = IDLE
            self.idle.restart(now_ms)
        if self.state == IDLE:
            self.target = self.idle.step(now_ms) or self.target

        self.neck_aimed = self.neck.watch(now_ms, self.target[0] - self.neck.goal_yaw,
                                          self.target[1] - self.neck.goal_pitch)
        self.neck.move(now_ms)
        look = self.target
        if self.state == TRACKING:  # the eyes look past the face at times; the target and the head stay on it
            yaw, pitch = self.contact.aside(now_ms)
            look = (look[0] + yaw - tuning.BETWEEN_EYES_DEG, look[1] + pitch)
        hor, ver = eyes.follow(self.pose["eyes_hor"], self.pose["eyes_ver"], look,
                               self.neck.yaw, self.neck.pitch, self._seconds)

        self.blinked = self.blink.update(now_ms)
        turn = max(abs(self.target[0] - before[0]), abs(self.target[1] - before[1]))
        if turn >= tuning.BLINK_SHIFT_DEG and not self.blink.closed(now_ms):  # as people do with big ones
            self.blink.start(now_ms)
            self.blinked = True
        left, right = lids.closed() if self.blink.closed(now_ms) else lids.follow(ver)
        self.pose = {"eyes_hor": hor, "eyes_ver": ver, "lid_left": left, "lid_right": right,
                     "neck_hor": self.neck.hor, "neck_ver": self.neck.ver}
        self._gazes.append((now_ms, self._gaze()))
        while self._gazes[0][0] < now_ms - tuning.CAMERA_DELAY_MS - 2 * _AROUND_MS:
            self._gazes.pop(0)
        return self.pose
