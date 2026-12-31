"""Line protocol between host and Pico. Both sides load this file, so it imports nothing."""

# host -> Pico: "Dx,y" (where the face is from the middle of the picture, in tenths of a degree,
# positive left and up), HEARTBEAT (connected, no face), RELAX. The "D" tells degrees from the pixels
# sent earlier: an old program on either side warns about every line instead of moving wrongly.
HEARTBEAT = "-"
RELAX = "RELAX"

# Pico -> host: status lines and the RELAX acknowledgment (log lines come from remote_logger)
ACK_RELAX = "ACK_RELAX"
STATUS_PREFIX = "S:"

TRACKING = "tracking"
IDLE = "idle"
FALLING_ASLEEP = "falling_asleep"
SLEEP = "sleep"
WAKING = "waking"
HOLD = "hold"
OFF = "off"
STATES = (TRACKING, IDLE, FALLING_ASLEEP, SLEEP, WAKING, HOLD, OFF)


def encode_position(x, y):
    """`x`, `y` in degrees."""
    return "D%d,%d\n" % (round(x * 10), round(y * 10))


def decode_line(line):
    """(x, y, False) position in degrees, (None, None, False) heartbeat, (None, None, True) relax,
    (None, None, None) anything else."""
    line = line.strip()
    if line == RELAX:
        return None, None, True
    if line == HEARTBEAT:
        return None, None, False
    try:
        if not line.startswith("D"):
            raise ValueError
        x, y = line[1:].split(",")
        return int(x) / 10, int(y) / 10, False
    except ValueError:
        return None, None, None


def encode_status(state, angles):
    """`angles`: eyes hor, eyes ver, lid left, lid right, neck hor, neck ver (commanded degrees)."""
    return STATUS_PREFIX + state + "," + ",".join([str(int(round(angle))) for angle in angles])


def decode_status(line):
    """(state, six angles) or None."""
    if not line.startswith(STATUS_PREFIX):
        return None
    fields = line[len(STATUS_PREFIX):].strip().split(",")
    if len(fields) != 7 or fields[0] not in STATES:
        return None
    try:
        return fields[0], tuple([int(field) for field in fields[1:]])
    except ValueError:
        return None
