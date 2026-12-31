"""One pass of the robot: line from the host -> behaviour -> servos -> status.

Hardware, link, clock and random numbers are handed in, so this runs without `machine`.
"""
import protocol
from behaviour import tuning
from behaviour.brain import Brain, SLEEP
from behaviour.sweep import Sweep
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
        self.sweep = Sweep()
        self._heard_ms = None  # last line from the host that counts as connection
        self._goodbye = False  # RELAX received, ACK_RELAX still owed
        self._relaxed = False
        self._switched = None  # protocol.HOLD or protocol.OFF while a switch holds the behaviour
        self._state = None
        self._reported_ms = None
        self._blink_led_ms = 0

    def now(self):
        """Milliseconds since the start. Unlike the tick counter it does not wrap around."""
        ticks = self.clock.ticks_ms()
        self._elapsed_ms += self.clock.ticks_diff(ticks, self._ticks)
        self._ticks = ticks
        return self._elapsed_ms

    def tick(self):
        """One pass of the loop, in every mode."""
        started = self.now()
        hold = self.hw.is_hold()
        target, connected = self._listen(started)
        enabled = self.hw.is_enabled()

        if hold or not enabled:
            state = self._switched_off(started, connected, protocol.HOLD if hold else protocol.OFF)
        else:
            state = self._behave(started, target, connected)

        self._report(started, state)
        if self._goodbye and self._relaxed:
            # Bare line without log prefix, sent only after the servos are off:
            # SerialManager.send_relax_command() waits for exactly this.
            self.link.send(protocol.ACK_RELAX)
            self._goodbye = False

        pause_s = tuning.CYCLE_TIME_S if enabled or hold else tuning.DISABLE_SLEEP_S
        rest_s = pause_s - (self.now() - started) / 1000.0
        if rest_s > 0:
            self.clock.sleep(rest_s)
        if (enabled or hold) and started - self._blink_led_ms >= tuning.STATUS_INTERVAL_MS:
            self._blink_led_ms = started
            self.hw.led_toggle()

    def _listen(self, now_ms):
        """(face error or None, whether a computer is there)."""
        x, y, relax = self.link.read_latest()
        target = None
        if relax:
            logger.info("RELAX command received")
            self._heard_ms = None
            self._goodbye = True
            self.brain.goodbye()
        elif relax is False:  # a position or a heartbeat
            self._heard_ms = now_ms
            if x is not None:
                target = (x, y)
                logger.debug(f"Received position error: {x},{y}")
        connected = self._heard_ms is not None and now_ms - self._heard_ms < tuning.CONNECTION_TIMEOUT_MS
        if connected:
            self._goodbye = False  # someone is back before we were done
        return target, connected

    def _behave(self, now_ms, target, connected):
        if self._switched:
            self.brain.resume(now_ms, self.hw.angles(), after_sweep=self._switched == protocol.HOLD)
            self._switched = None
        if target:
            logger.debug(f"Move eyes: x-error: {-target[0]} / y-error: {target[1]}")
        pose = self.brain.step(now_ms, target, connected)
        if pose is None:
            self._relax()
        else:
            self.hw.write(pose)
            self._relaxed = False
        if self.brain.blinked:
            logger.info("Blink eyes")
        if self.brain.neck_aimed:
            logger.info("Move neck")
        return self.brain.state

    def _switched_off(self, now_ms, connected, mode):
        """Off: no movement. HOLD: the servo sweep, until a connection ends."""
        if self._switched != mode:
            self._switched = mode
            self.sweep.restart()
        self.brain.hold_still(connected)
        if self.brain.state == SLEEP:
            self._relax()
            self.sweep.restart()
        elif mode == protocol.HOLD:
            pose = self.sweep.step(now_ms)
            if pose:
                self.hw.write(pose)
                self._relaxed = False
        return mode

    def _relax(self):
        if not self._relaxed:
            self.hw.relax()
            self._relaxed = True

    def _report(self, now_ms, state):
        changed = state != self._state
        if changed:
            logger.info(f"State: {state}")
            self._state = state
        if changed or self._goodbye or now_ms - self._reported_ms >= tuning.STATUS_INTERVAL_MS:
            self._reported_ms = now_ms
            self.link.send(protocol.encode_status(state, self.hw.angles()))

    def stop(self):
        """De-energize the servos, then tell the host. For the end of the program."""
        self.hw.relax()
        self.link.send(protocol.ACK_RELAX)
