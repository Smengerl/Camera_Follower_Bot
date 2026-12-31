"""Every value that shapes the movement, plus the servo limits."""

# Order of the angles in the status line
SERVOS = ("eyes_hor", "eyes_ver", "lid_left", "lid_right", "neck_hor", "neck_ver")

# servo -> (closed/lowest, open/highest, default), degrees. The right lid is mounted mirrored.
LIMITS = {
    "eyes_hor": (40, 140, 90),
    "eyes_ver": (75, 105, 90),   # more and a lid is in front of the camera (#23)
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

# following a face
EYE_CONTACT_MIN_MS = 2000     # looking at a face for this long, then ...
EYE_CONTACT_MAX_MS = 5000
LOOK_AWAY_DEG = 12            # ... this far aside (0: never)
LOOK_AWAY_MS = 800            # ... for this long
BETWEEN_EYES_DEG = 3.0        # the camera eye looks this far past the face, so that both eyes are about on it;
                              # negative if the camera is in the other eye (not checked on the robot)

# looking around (no face)
IDLE_AFTER_MS = 3000          # without a face for this long
IDLE_GAZE_MIN_MS = 2000       # a new direction every so often
IDLE_GAZE_MAX_MS = 6000
IDLE_GAZE_HOR = 30            # degrees to either side
IDLE_GAZE_VER = 15            # degrees up and down
IDLE_GLANCE_DEG = 4           # small glances around that direction in between (0: none)
IDLE_GLANCE_MIN_MS = 500
IDLE_GLANCE_MAX_MS = 1500

# sleeping
SLEEP_AFTER_START_MS = 300000  # switched on and no computer ever showed up
FALL_ASLEEP_MS = 1500
WAKE_MS = 1000
SLEEP_NECK_VER = 65            # the head sinks to this angle before the servos are released

# eyes
DEADZONE_EYE = 1.5        # degrees: no eye movement while the face is this close to the centre
EYE_SPEED_DEG_PER_S = 300
CAMERA_DELAY_MS = 150     # from a movement until the picture of it arrives here; not measured (issue #21)

# neck
DEADZONE_NECK = 15        # degrees the eyes would have to turn before the head helps at all
NECK_FULL_SHARE_DEG = 30  # from this turn on the head takes its full share
NECK_HOR_SHARE = 0.6      # part of a big turn the head takes over (gears and linkages: mechanics.py)
NECK_VER_SHARE = 0.4      # people move the head less up and down than to the side
EYE_VER_COMFORT = 12      # ... but takes everything the eyes would have to turn further than this
NECK_DELAY_MS = 50        # the head starts this long after the eyes
NECK_SPEED_DEG_PER_S = 45      # degrees of the head
NECK_ACCEL_DEG_PER_S2 = 250    # how quickly it gets to that speed and stops again

# lids and blinking
LID_OPENING = 42.6        # degrees the upper lids are open; more the linkage cannot do
MIN_BLINK_WAIT_MS = 1000
MAX_BLINK_WAIT_MS = 5000
BLINK_TIME_MS = 200       # lids stay closed this long
BLINK_SHIFT_DEG = 30      # a turn of the gaze this big comes with a blink


def default(name):
    return LIMITS[name][2]


def clamp(name, angle):
    """`angle` within the limits of the servo."""
    low, high = LIMITS[name][0], LIMITS[name][1]
    if low > high:
        low, high = high, low
    return min(max(low, angle), high)
