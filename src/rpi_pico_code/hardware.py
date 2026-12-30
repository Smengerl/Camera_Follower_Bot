"""The only module that touches `machine`: servos, switches, LED."""
from machine import Pin, PWM

from behaviour import tuning
from remote_logger import get_remote_logger
logger = get_remote_logger(__name__)

SERVO_PINS = {"eyes_hor": 10, "eyes_ver": 11, "lid_left": 12, "lid_right": 14, "neck_hor": 13, "neck_ver": 15}
ENABLE_PIN = 6
MODE_PIN = 7
BLINK_PIN = 9  # wired, not used yet
LED_PIN = 25

SERVO_FREQUENCY_HZ = 50
SERVO_MIN_US = 544.0
SERVO_MAX_US = 2400.0
SERVO_RANGE_DEG = 180.0


class Servo:
    def __init__(self, name):
        self.name = name
        self.target = tuning.default(name)  # last commanded angle
        self.pwm = None
        self._start()

    def _start(self):
        self.pwm = PWM(Pin(SERVO_PINS[self.name]))
        self.pwm.freq(SERVO_FREQUENCY_HZ)

    def write(self, angle):
        angle = tuning.clamp(self.name, angle)  # the limits protect the mechanics
        if self.pwm is None:
            self._start()  # after relax(): a fresh PWM, whatever the port does with a deinit'ed one
        pulse_us = angle / SERVO_RANGE_DEG * (SERVO_MAX_US - SERVO_MIN_US) + SERVO_MIN_US
        self.pwm.duty_ns(int(pulse_us * 1000.0))
        self.target = angle

    def relax(self):
        """Stop the PWM signal."""
        if self.pwm is not None:
            self.pwm.deinit()
            self.pwm = None


class Hardware:
    def __init__(self):
        self._enable = Pin(ENABLE_PIN, Pin.IN, Pin.PULL_UP)
        self._mode = Pin(MODE_PIN, Pin.IN, Pin.PULL_UP)
        self._blink = Pin(BLINK_PIN, Pin.IN, Pin.PULL_UP)
        self._led = Pin(LED_PIN, Pin.OUT)
        self.servos = {name: Servo(name) for name in tuning.SERVOS}

    def is_hold(self):
        return not self._mode.value()

    def is_enabled(self):
        return self._enable.value()

    def led(self, on):
        self._led.value(on)

    def led_toggle(self):
        self._led.value(not self._led.value())

    def write(self, pose):
        """Write every servo named in `pose` (servo -> angle)."""
        for name, angle in pose.items():
            self.servos[name].write(angle)

    def angles(self):
        """Commanded angles in the order of tuning.SERVOS."""
        return tuple([self.servos[name].target for name in tuning.SERVOS])

    def relax(self):
        logger.info("Relax all servos")
        for name in tuning.SERVOS:
            self.servos[name].relax()
