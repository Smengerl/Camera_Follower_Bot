"""Line protocol between host and Pico. Both sides load this file, so it imports nothing."""

# host -> Pico: "x,y" (position error), HEARTBEAT (connected, no face), RELAX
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
    return "%d,%d\n" % (int(x), int(y))


def decode_line(line):
    """(x, y, False) position, (None, None, False) heartbeat, (None, None, True) relax,
    (None, None, None) anything else."""
    line = line.strip()
    if line == RELAX:
        return None, None, True
    if line == HEARTBEAT:
        return None, None, False
    try:
        x, y = line.split(",")
        return int(x), int(y), False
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
