"""The robot's state and, in every state, its pose."""
from . import eyes, lids, sleep, tuning
from .blink import Blink
from .idle import Idle
from .neck import Neck

# the names are the ones of the status line, see protocol.py
TRACKING, IDLE, FALLING_ASLEEP, SLEEP, WAKING = "tracking", "idle", "falling_asleep", "sleep", "waking"
_ASLEEP = (FALLING_ASLEEP, SLEEP)


class Brain:
    def __init__(self, now_ms, randint):
        self.blink = Blink(randint)
        self.neck = Neck(now_ms)
        self.idle = Idle(randint)
        self.pose = {name: tuning.default(name) for name in tuning.SERVOS}
        self.blinked = False
        self.neck_aimed = False
        self._face_ms = 0
        self._error = (0, 0)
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

    def step(self, now_ms, target, connected):
        """One cycle. `target` is the face's pixel error (x, y) or None.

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
        return self._awake(now_ms, target)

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
        if after_sweep:  # it may have left everything anywhere: eyes jump back, the head returns at its speed
            self.pose["eyes_hor"], self.pose["eyes_ver"] = tuning.default("eyes_hor"), tuning.default("eyes_ver")
            self.neck.goal_hor, self.neck.goal_ver = tuning.default("neck_hor"), tuning.default("neck_ver")
        if self._connected:
            self.state = IDLE
            self.idle.restart(now_ms + tuning.IDLE_AFTER_MS)
        else:
            self._start(now_ms)  # switching on by hand counts like power-on

    def _enter(self, state, now_ms):
        self.state = state
        self._since_ms = now_ms
        self._from = dict(self.pose)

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
                self.idle.restart(now_ms)  # a first look around right away
        return self.pose

    def _awake(self, now_ms, target):
        hor, ver = self.pose["eyes_hor"], self.pose["eyes_ver"]
        if target:
            self._face_ms = now_ms
            self._error = target
            if self.state != TRACKING:
                self.state = TRACKING
                self.neck.forget()
        elif self.state == TRACKING and now_ms - self._face_ms >= tuning.IDLE_AFTER_MS:
            self.state = IDLE
            self.idle.restart(now_ms)

        if self.state == TRACKING:
            if now_ms - self._face_ms < tuning.ERROR_VALID_MS:
                hor, ver = eyes.follow(hor, ver, self._error[0], self._error[1], self._seconds)
            self.neck_aimed = self.neck.watch(now_ms, hor, ver)
        else:
            hor, ver = self.idle.step(now_ms, self.neck, hor, ver)
        self.neck.move(now_ms)

        self.blinked = self.blink.update(now_ms)
        left, right = lids.closed() if self.blink.closed(now_ms) else lids.follow(ver)
        self.pose = {"eyes_hor": hor, "eyes_ver": ver, "lid_left": left, "lid_right": right,
                     "neck_hor": self.neck.hor, "neck_ver": self.neck.ver}
        return self.pose
