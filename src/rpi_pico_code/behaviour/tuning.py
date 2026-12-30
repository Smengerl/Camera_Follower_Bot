"""Every value that shapes the movement, plus the servo limits."""

# Order of the angles in the status line
SERVOS = ("eyes_hor", "eyes_ver", "lid_left", "lid_right", "neck_hor", "neck_ver")

# servo -> (closed/lowest, open/highest, default), degrees. The right lid is mounted mirrored.
LIMITS = {
    "eyes_hor": (40, 140, 90),
    "eyes_ver": (40, 140, 90),
    "lid_left": (90, 170, 90),
    "lid_right": (90, 10, 90),
    "neck_hor": (10, 170, 90),
    "neck_ver": (40, 140, 90),
}

CYCLE_TIME_S = 0.1        # one pass of the loop takes at least this long
DISABLE_SLEEP_S = 0.5     # pause per pass while switched off
SWEEP_DELAY_S = 1.0       # pause between the positions of the servo sweep

# eyes
DEADZONE_EYE = 25         # px: no eye movement while the face is this close to the centre
KP = 0.03                 # degrees per cycle and px beyond the dead zone

# neck
DEADZONE_NECK = 20        # degrees the eyes must be off centre before the head follows
NECK_DELAY_MS = 1200      # ... and for how long
NECK_HOR_SHARE = 0.6      # part of the gaze direction the head takes over; the eyes cover the rest
NECK_VER_SHARE = 0.6
NECK_SPEED_DEG_PER_S = 60

# lids and blinking
LID_SYNC_OFFSET = -30     # degrees added to the lid position, see TODO in lids.py
MIN_BLINK_WAIT_MS = 1000
MAX_BLINK_WAIT_MS = 5000
BLINK_TIME_S = 0.2        # lids stay closed this long


def default(name):
    return LIMITS[name][2]


def clamp(name, angle):
    """`angle` within the limits of the servo."""
    low, high = LIMITS[name][0], LIMITS[name][1]
    if low > high:
        low, high = high, low
    return min(max(low, angle), high)
