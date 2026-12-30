"""One pass of the robot: line from the host -> behaviour -> servos -> status.

Hardware, link, clock and random numbers are handed in, so this runs without `machine`.
"""
import protocol
from behaviour import tuning
from behaviour.brain import Brain
from remote_logger import get_remote_logger
logger = get_remote_logger(__name__)


class App:
    def __init__(self, hw, link, clock, randint):
        """`clock` offers ticks_ms(), ticks_diff() and sleep() like MicroPython's `time`."""
        self.hw = hw
        self.link = link
        self.clock = clock
        self._ticks = clock.ticks_ms()
        self._elapsed_ms = 0
        self.brain = Brain(0, randint)

    def now(self):
        """Milliseconds since the start. Unlike the tick counter it does not wrap around."""
        ticks = self.clock.ticks_ms()
        self._elapsed_ms += self.clock.ticks_diff(ticks, self._ticks)
        self._ticks = ticks
        return self._elapsed_ms

    def tick(self):
        """One pass. False once the host has sent RELAX."""
        started = self.now()
        hold = self.hw.is_hold()
        # read and report in every mode: RELAX must be answered and nothing may pile up on the host
        x_err, y_err, relax = self.link.read_latest()
        if relax:
            logger.info("RELAX command received, exiting main loop")
            return False
        if hold:
            self._report(protocol.HOLD)  # before: the sweep blocks for many seconds
            self.sweep()
        elif self.hw.is_enabled():
            target = None
            if x_err is not None and y_err is not None:
                target = (x_err, y_err)
                logger.debug(f"Received position error: {x_err},{y_err}")
                logger.info(f"Move eyes: x-error: {-x_err} / y-error: {y_err}")
            self._move(target)
            self._report(protocol.TRACKING)  # after the movement, so the host is not a cycle behind
            rest_s = tuning.CYCLE_TIME_S - (self.now() - started) / 1000.0
            if rest_s > 0:
                self.clock.sleep(rest_s)
            self.hw.led_toggle()
        else:
            logger.info("Disabled")
            self._report(protocol.OFF)
            self.clock.sleep(tuning.DISABLE_SLEEP_S)
        return True

    def _report(self, state):
        self.link.send(protocol.encode_status(state, self.hw.angles()))

    def _move(self, target):
        self.hw.write(self.brain.step(self.now(), target))
        if self.brain.blinking:
            logger.info("Blink eyes")
            self._report(protocol.TRACKING)  # else the closed lids never show on the host
            self.clock.sleep(tuning.BLINK_TIME_S)
            self.hw.write(self.brain.after_blink(self.now()))
        if self.brain.neck_aimed:
            logger.info("Move neck")

    def sweep(self):
        """Servo test: move every servo to its limits and back. Blocks for one pass."""
        logger.info("Sweep all servos")
        self.hw.write({name: tuning.default(name) for name in tuning.SERVOS})
        for name in ("neck_hor", "neck_ver", "lid_left", "lid_right"):
            logger.info(f"Sweep test: {name}")
            low, high, default = tuning.LIMITS[name]
            self._hold({name: low})
            self._hold({name: high})
            self.hw.write({name: default})

        logger.info("Sweep test: eyes")
        hor, ver = tuning.LIMITS["eyes_hor"], tuning.LIMITS["eyes_ver"]
        self._hold({"eyes_ver": ver[0], "eyes_hor": hor[0]})
        self._hold({"eyes_ver": ver[1]})
        self._hold({"eyes_hor": hor[1]})
        self._hold({"eyes_ver": ver[0]})
        self.hw.write({"eyes_ver": ver[2], "eyes_hor": hor[2]})
        # TODO (issue #17): the neck keeps its old goal and jumps there on the next cycle without speed limit,
        # because the time of the sweep counts as movement time.
        self.brain.rest()

    def _hold(self, pose):
        self.hw.write(pose)
        self.clock.sleep(tuning.SWEEP_DELAY_S)

    def stop(self):
        """De-energize the servos, then tell the host."""
        self.hw.relax()
        # Bare line without log prefix, sent only after the servos are off:
        # SerialManager.send_relax_command() waits for exactly this.
        self.link.send(protocol.ACK_RELAX)
