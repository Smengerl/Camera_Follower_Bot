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

CYCLE_TIME_S = 0.02       # one pass of the loop takes at least this long: one servo PWM frame
STATUS_INTERVAL_MS = 100  # the status line goes out this often, and at once when the state changes
DISABLE_SLEEP_S = 0.5     # pause per pass while switched off
SWEEP_DELAY_MS = 1000     # pause between the positions of the servo sweep

# computer
CONNECTION_TIMEOUT_MS = 3000  # without "x,y" or "-" for this long the computer is gone

# looking around (no face)
IDLE_AFTER_MS = 3000          # without a face for this long
IDLE_GAZE_MIN_MS = 2000       # a new direction every so often
IDLE_GAZE_MAX_MS = 6000
IDLE_GAZE_HOR = 30            # degrees to either side
IDLE_GAZE_VER = 15            # degrees up and down

# sleeping
SLEEP_AFTER_START_MS = 300000  # switched on and no computer ever showed up
FALL_ASLEEP_MS = 1500
WAKE_MS = 1000
SLEEP_NECK_VER = 65            # the head sinks to this angle before the servos are released

# eyes
DEADZONE_EYE = 2.5        # degrees: no eye movement while the face is this close to the centre
KP = 3.0                  # share of the distance beyond the dead zone the eyes cover per second
ERROR_VALID_MS = 100      # the eyes keep moving on the last picture's error at most this long

# neck
DEADZONE_NECK = 15        # degrees the eyes must be off centre before the head follows
NECK_DELAY_MS = 1200      # ... and for how long
NECK_HOR_SHARE = 0.6      # part of the gaze direction the head takes over; the eyes cover the rest
                          # (gears and linkages: mechanics.py)
NECK_VER_SHARE = 0.6
NECK_SPEED_DEG_PER_S = 45   # degrees of the head

# lids and blinking
LID_SYNC_OFFSET = -30     # degrees added to the lid position, see TODO in lids.py
MIN_BLINK_WAIT_MS = 1000
MAX_BLINK_WAIT_MS = 5000
BLINK_TIME_MS = 200       # lids stay closed this long


def default(name):
    return LIMITS[name][2]


def clamp(name, angle):
    """`angle` within the limits of the servo."""
    low, high = LIMITS[name][0], LIMITS[name][1]
    if low > high:
        low, high = high, low
    return min(max(low, angle), high)
