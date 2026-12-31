"""Looking around without a face: the eyes jump to a new direction, then the head follows."""
from . import mechanics, tuning


class Idle:
    def __init__(self, randint):
        self._randint = randint
        self.restart(0)

    def restart(self, first_look_ms):
        self._next_look_ms = first_look_ms
        self._head_turns_ms = None
        self._gaze = (0, 0)  # degrees from straight ahead

    def step(self, now_ms, neck, hor, ver):
        """New eye angles; sets the neck's goal when it is the head's turn."""
        if now_ms >= self._next_look_ms:
            self._gaze = (self._randint(-tuning.IDLE_GAZE_HOR, tuning.IDLE_GAZE_HOR),
                          self._randint(-tuning.IDLE_GAZE_VER, tuning.IDLE_GAZE_VER))
            self._next_look_ms = now_ms + self._randint(tuning.IDLE_GAZE_MIN_MS, tuning.IDLE_GAZE_MAX_MS)
            self._head_turns_ms = now_ms + tuning.NECK_DELAY_MS
            return self._eyes(neck.yaw, neck.pitch)
        if self._head_turns_ms is not None and now_ms >= self._head_turns_ms:
            self._head_turns_ms = None
            neck.look(tuning.NECK_HOR_SHARE * self._gaze[0], tuning.NECK_VER_SHARE * self._gaze[1])
            return self._eyes(neck.goal_yaw, neck.goal_pitch)  # the eyes settle for where the head will be
        return hor, ver

    def _eyes(self, head_yaw, head_pitch):
        return (mechanics.eye_hor_servo(self._gaze[0] - head_yaw),
                mechanics.eye_ver_servo(self._gaze[1] - head_pitch))
