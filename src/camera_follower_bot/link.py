import serial
import time
from collections import deque
import logging
from serial import SerialTimeoutException
from rpi_pico_code import protocol
from rpi_pico_code.remote_logger import CustomFormatter

## Logger will be passed from main script, not set up here.
logger = None

# ---------------------------
# Configuration / constants
# ---------------------------
SERIAL_PORT = '/dev/cu.usbmodem101'
SERIAL_BAUD = 115200
DEFAULT_STDOUT_BUFFER_SIZE = 100  # Number of lines to keep in stdout buffer

# The robot falls asleep before it releases the servos and acknowledges; that takes up to 2 s.
SERVO_RELAX_TIMEOUT_SECONDS = 3.0

# Short pause after opening the port. A Pico does not reboot then; raise this for
# boards with an auto-reset circuit, which ignore input while they start.
DEVICE_RESET_SECONDS = 0.2

# A board that does not read must not block the camera loop.
WRITE_TIMEOUT_SECONDS = 0.1
# Sent when nothing else was, so the Pico can tell "no face" from "no computer".
HEARTBEAT_INTERVAL_SECONDS = 1.0
# An older status line no longer describes the robot.
STATUS_MAX_AGE_SECONDS = 2.0

class SerialManager:
    """Manage a serial connection with non-blocking exponential backoff reconnects.

    Usage: create an instance, call `reconnect_if_needed()` each main loop
    iteration and use `send_position(error_x,error_y)` to send payloads.
    The manager will silently drop sends when disconnected and attempt
    reconnects in the background (timed checks), avoiding blocking the
    main camera loop.

    Right after a (re)connect outgoing writes are silently dropped for
    `device_reset_seconds`; `is_ready()` reports when it is safe to send. Reads
    keep working during that window.

    Stdout tunneling: call `read_stdout()` to read available output from the
    device. The output is buffered internally and can be retrieved via
    `get_stdout_buffer()`.
    """

    def __init__(self, port: str = SERIAL_PORT, baud: int = SERIAL_BAUD, timeout: float = 1.0,
                 min_backoff: float = 0.5, max_backoff: float = 30.0,
                 stdout_buffer_size: int = DEFAULT_STDOUT_BUFFER_SIZE,
                 device_reset_seconds: float = DEVICE_RESET_SECONDS,
                 logger_instance=None, port_factory=None):
        global logger
        logger = logger_instance
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.port_factory = port_factory  # replaces serial.Serial, for the simulated robot
        self.ser = None
        # backoff parameters
        self.min_backoff = min_backoff
        self.max_backoff = max_backoff
        self.attempt_count = 0
        self.next_attempt_time = 0.0
        self.last_error = None
        # post-open settling: time.time() before which the board is still
        # resetting and writes would be lost
        self.device_reset_seconds = device_reset_seconds
        self._ready_at = 0.0

        self._last_write = 0.0
        self._status = None
        self._status_time = 0.0

        # stdout buffering
        self.stdout_buffer_size = stdout_buffer_size
        self.stdout_buffer = deque(maxlen=stdout_buffer_size)
        self._partial_line = ""


    def connect(self):
        """Try to open the serial port once. Returns True if successful."""
        try:
            open_port = self.port_factory or serial.Serial
            self.ser = open_port(self.port, self.baud, timeout=self.timeout,
                                 write_timeout=WRITE_TIMEOUT_SECONDS)
            # Don't block the caller (connect() runs in the camera main loop via
            # reconnect_if_needed()). Record when the board should be done
            # resetting; write() drops outgoing bytes until then.
            self._ready_at = time.time() + self.device_reset_seconds
            self.attempt_count = 0
            self.next_attempt_time = 0.0
            self.last_error = None
            return True
        except Exception as exc:
            # schedule next attempt using exponential backoff
            self.ser = None
            self.last_error = exc
            self.attempt_count += 1
            backoff = min(self.min_backoff * (2 ** (self.attempt_count - 1)), self.max_backoff)
            self.next_attempt_time = time.time() + backoff
            return False

    def reconnect_if_needed(self):
        """If disconnected and backoff time passed, attempt reconnect."""
        if self.ser is None and time.time() >= self.next_attempt_time:
            self.connect()

    def is_connected(self) -> bool:
        return self.ser is not None and getattr(self.ser, 'is_open', True)

    def is_ready(self) -> bool:
        """True once connected *and* past the post-open device-reset window."""
        return self.is_connected() and time.time() >= self._ready_at

    def write(self, data: bytes):
        """Write bytes to serial port if connected. On failure, close and schedule reconnect."""
        if not data:
            return False
        if not self.is_connected():
            return False
        if self.ser is None:
            return False
        if time.time() < self._ready_at:
            # Board still resetting after the port opened; bytes would be lost.
            return False
        try:
            self.ser.write(data)
            self._last_write = time.time()
            if logger:
                logger.debug(f"Serial write: {data.decode().strip()}")
            return True
        except SerialTimeoutException:
            # shortcut: a partly written line is not resent, the Pico drops it or gets one wrong position
            if logger:
                logger.debug("Serial write timed out, line dropped")
            return False
        except Exception as exc:
            # mark disconnected and schedule reconnect
            try:
                self.ser.close()
            except Exception:
                pass
            self.ser = None
            self.last_error = exc
            self.attempt_count += 1
            backoff = min(self.min_backoff * (2 ** (self.attempt_count - 1)), self.max_backoff)
            self.next_attempt_time = time.time() + backoff
            return False


    
    @staticmethod
    def encode_line(error_x, error_y):
        """Format positional data as bytes."""
        try:
            return protocol.encode_position(error_x, error_y)
        except Exception:
            return None

    def send_position(self, error_x, error_y):
        """Format and send positional data if connected; otherwise do nothing."""
        data = SerialManager.encode_line(error_x, error_y)
        if data is None:
            return False
        return self.write(data.encode('utf-8'))
    
    def send_heartbeat(self):
        """Tell the Pico we are still there, but only after a second without other writes."""
        if time.time() - self._last_write < HEARTBEAT_INTERVAL_SECONDS:
            return False
        return self.write(f"{protocol.HEARTBEAT}\n".encode())

    def get_status(self):
        """(state, six commanded angles) as last reported by the Pico, or None if unknown or stale."""
        if time.time() - self._status_time > STATUS_MAX_AGE_SECONDS:
            return None
        return self._status

    def read_stdout(self):
        """Read available stdout from the serial device and buffer it.
        Treat lines with known remote_logger prefixes as log output and forward to logger.
        Returns True if data was read successfully, False otherwise.
        """
        if not self.is_connected():
            return False
        if self.ser is None:
            return False

        try:
            # Read all available bytes without blocking
            if self.ser.in_waiting > 0:
                data = self.ser.read(self.ser.in_waiting)
                decoded = data.decode('utf-8', errors='replace')

                # Combine with any partial line from previous read
                decoded = self._partial_line + decoded

                # Split into lines
                lines = decoded.split('\n')

                # Last element might be incomplete line
                self._partial_line = lines[-1]

                # Add complete lines to buffer
                for line in lines[:-1]:
                    line_stripped = line.rstrip('\r')
                    status = protocol.decode_status(line_stripped)
                    if status:
                        # 10 per second: kept apart so they flood neither the log nor the preview
                        self._status, self._status_time = status, time.time()
                        continue
                    if line_stripped.strip():
                        self.stdout_buffer.append(line_stripped)

                        # Check for remote_logger prefix and forward to own logger
                        for prefix in CustomFormatter.LEVEL_PREFIX.values():
                            if line_stripped.startswith(prefix):
                                if logger:
                                    # Remove prefix and whitespace
                                    msg = line_stripped[len(prefix):].strip()
                                    if prefix == CustomFormatter.LEVEL_PREFIX.get(logging.DEBUG):
                                        logger.debug(f"Remote log: {msg}")
                                    elif prefix == CustomFormatter.LEVEL_PREFIX.get(logging.INFO):
                                        logger.info(f"Remote log: {msg}")
                                    elif prefix == CustomFormatter.LEVEL_PREFIX.get(logging.WARNING):
                                        logger.warning(f"Remote log: {msg}")
                                    elif prefix == CustomFormatter.LEVEL_PREFIX.get(logging.ERROR):
                                        logger.error(f"Remote log: {msg}")
                                    elif prefix == CustomFormatter.LEVEL_PREFIX.get(logging.CRITICAL):
                                        logger.critical(f"Remote log: {msg}")
                                    else: # default case
                                        logger.info(f"Remote log: {msg}")
                                break
                        else:
                            # No known prefix, fallback to info
                            if logger:
                                logger.info(f"Serial read: {line_stripped}")

                return True
            return False
        except Exception as exc:
            # On read error, mark disconnected and schedule reconnect
            try:
                self.ser.close()
            except Exception:
                pass
            self.ser = None
            self.last_error = exc
            self.attempt_count += 1
            backoff = min(self.min_backoff * (2 ** (self.attempt_count - 1)), self.max_backoff)
            self.next_attempt_time = time.time() + backoff
            return False
    
    def get_stdout_buffer(self, max_lines=None):
        """Get the current stdout buffer contents.
        
        Args:
            max_lines: Maximum number of recent lines to return. If None, returns all.
            
        Returns:
            List of stdout lines (strings), most recent last.
        """
        if max_lines is None:
            return list(self.stdout_buffer)
        else:
            # Return the most recent max_lines
            return list(self.stdout_buffer)[-max_lines:]
    
    def clear_stdout_buffer(self):
        """Clear the stdout buffer."""
        self.stdout_buffer.clear()
        self._partial_line = ""
    
    def send_relax_command(self, timeout: float = SERVO_RELAX_TIMEOUT_SECONDS):
        """Send RELAX command to microcontroller and wait for acknowledgment.
        
        Args:
            timeout: Maximum time to wait for acknowledgment in seconds.
            
        Returns:
            True if acknowledgment received, False otherwise.
        """
        if not self.is_connected():
            return False

        # Drop buffered device output before sending so we only scan lines that
        # arrive after the command. Slicing by a saved index was unreliable: the
        # buffer is a bounded deque, so once it is full its length stops growing
        # and the "new lines" slice is always empty.
        self.stdout_buffer.clear()

        # Send RELAX command
        if not self.write(f"{protocol.RELAX}\n".encode()):
            return False

        # Wait for acknowledgment (bare "ACK_RELAX" line from the device)
        start_time = time.time()
        while (time.time() - start_time) < timeout:
            if self.read_stdout():
                for line in self.get_stdout_buffer():
                    if line.strip() == protocol.ACK_RELAX:
                        if logger:
                            logger.info(f"Servo relaxation confirmed: {line}")
                        return True

            # Small sleep to avoid busy-waiting
            time.sleep(0.01)
        
        # Timeout reached without acknowledgment
        if logger:
            logger.warning("Servo relaxation acknowledgment not received within timeout")
        return False
    
    def close(self):
        """Close the serial connection gracefully.
        
        Attempts to send RELAX command before closing.
        """
        if self.is_connected() and self.ser is not None:
            # Try to relax servos before closing
            self.send_relax_command()
            
            # Close the connection
            try:
                self.ser.close()
            except Exception:
                pass
            
            self.ser = None
