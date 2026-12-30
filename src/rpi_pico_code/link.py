"""The serial connection to the host: stdin and stdout."""
import sys
import select

import protocol
from remote_logger import get_remote_logger
logger = get_remote_logger(__name__)

MAX_LINE_LENGTH = 32


class Link:
    """Non-blocking reader that returns the latest complete line, and writer for status lines.

    Reads byte by byte: readline() would wait for the newline without a time limit and
    stop the robot when the connection drops in the middle of a line.
    """

    def __init__(self, stream=None, ready=None):
        self.stream = stream or sys.stdin.buffer
        self._ready = ready or (lambda: self.stream in select.select([self.stream], [], [], 0)[0])
        self._line = bytearray()
        self._overlong = False

    def send(self, line):
        print(line)

    @staticmethod
    def decode_line(line):
        """protocol.decode_line() plus logging."""
        decoded = protocol.decode_line(line)
        if decoded == (None, None, None):
            logger.warning(f"Invalid input data: '{line.strip()}'")
        elif decoded[2]:
            logger.info("Received RELAX command from input.")
        return decoded

    def _complete_lines(self):
        """All lines that are complete by now; a partial one stays buffered."""
        lines = []
        while self._ready():
            byte = self.stream.read(1)
            if not byte:
                break
            if byte == b"\n":
                if not self._overlong:
                    lines.append("".join([chr(c) for c in self._line]))
                self._line = bytearray()
                self._overlong = False
            elif len(self._line) < MAX_LINE_LENGTH:
                self._line += byte
            else:
                self._overlong = True
        return lines

    def read_latest(self):
        """(x, y, relax) of the latest complete line without blocking. A RELAX anywhere in the batch wins."""
        lines = self._complete_lines()
        if not lines:
            return None, None, None
        for line in lines:
            if line.strip() == protocol.RELAX:
                return self.decode_line(line)
        return self.decode_line(lines[-1])
