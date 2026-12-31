"""How the MG90S servos follow their commands: not at once, and only while powered.

Data sheet: 0.1 s per 60 degrees without load at 4.8 V, dead band 5 us (about 0.5 degrees), 50 Hz PWM.
The speeds and accelerations under load below are estimates, not measured on the robot.
"""
import math

FRAME_MS = 20          # a new command takes effect with the next PWM pulse
DEAD_BAND = 0.5        # degrees
# servo -> (degrees per second, degrees per second squared); the neck carries the head
LOADED = {"eyes_hor": (500, 8000), "eyes_ver": (500, 8000), "lid_left": (500, 8000), "lid_right": (500, 8000),
          "neck_hor": (350, 2500), "neck_ver": (300, 2000)}


class Servo:
    def __init__(self, angle, speed, acceleration):
        self.angle = self.target = float(angle)  # where it is, where it should be
        self.speed, self.acceleration = speed, acceleration
        self.velocity = 0.0
        self.powered = True

    def step(self, seconds):
        if not self.powered:  # the gears hold it; sagging under the weight of the head is not modelled
            self.velocity = 0.0
            return
        error = self.target - self.angle
        most = self.acceleration * seconds
        if abs(error) <= DEAD_BAND and abs(self.velocity) <= most:
            self.velocity = 0.0
            return
        # as fast as it can while still being able to stop at the target
        wanted = math.copysign(min(self.speed, math.sqrt(2 * self.acceleration * abs(error))), error)
        self.velocity += max(-most, min(most, wanted - self.velocity))
        move = self.velocity * seconds
        if abs(move) >= abs(error) and move * error > 0:
            self.angle, self.velocity = self.target, 0.0
        else:
            self.angle += move


class Servos:
    """The six of them, fed with time-stamped commands."""

    def __init__(self, defaults):
        self.servos = {name: Servo(angle, *LOADED[name]) for name, angle in defaults.items()}
        self._commands = []  # (ms, name, angle or None to switch off), in order
        self._ms = 0

    def command(self, ms, name, angle):
        self._commands.append((ms, name, angle))

    def advance(self, ms):
        while self._ms + FRAME_MS <= ms:
            done = 0
            for at, name, angle in self._commands:
                if at > self._ms:
                    break
                servo = self.servos[name]
                servo.powered = angle is not None
                if servo.powered:
                    servo.target = float(angle)
                done += 1
            del self._commands[:done]
            for servo in self.servos.values():
                servo.step(FRAME_MS / 1000)
            self._ms += FRAME_MS

    def angles(self):
        return tuple(servo.angle for servo in self.servos.values())
