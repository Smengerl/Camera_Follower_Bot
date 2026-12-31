"""Where every printed part is for given servo angles.

All numbers are millimetres in the coordinates of Will Cogley's print files "Person Tracking Eye
Mechanism and Bot", measured from the meshes: z is up, the robot looks towards -y, +x is on the right
of someone facing it. In the files the head leans back 20 degrees; that pose is neck_ver = 90.
"""
import math

SERVO_NAMES = ("eyes_hor", "eyes_ver", "lid_left", "lid_right", "neck_hor", "neck_ver")

X = (1.0, 0.0, 0.0)
UP = (0.0, 0.342, 0.940)      # of the tilted head
BACK = (0.0, 0.940, -0.342)

# Output shaft of every servo: a point on it (the horn) and the direction it points to.
# A larger angle turns the horn counter-clockwise seen from there, as an MG90S does.
SHAFTS = {
    "eyes_hor": ((0.0, 20.95, 32.33), UP),
    "eyes_ver": ((-14.7, 59.45, 5.65), (-1.0, 0.0, 0.0)),
    "lid_left": ((-56.8, 60.82, 9.41), (-1.0, 0.0, 0.0)),   # left as the viewer sees it
    "lid_right": ((56.8, 60.82, 9.41), X),
    "neck_hor": ((4.6, 60.0, -81.1), (0.0, 0.0, -1.0)),
    "neck_ver": ((-35.4, 41.23, -60.10), (-1.0, 0.0, 0.0)),
}
# Servo case: from the shaft towards the middle of the case (direction, mm), and the group carrying it.
# The neck servos are screwed (28 mm hole spacing); the others snap in, the lid cases +- a few mm.
CASES = {
    "eyes_hor": (BACK, 5.25, "eyes_pitch"),
    "eyes_ver": (tuple(-v for v in UP), 4.75, "head"),
    "lid_left": (tuple(-v for v in UP), 8.75, "head"),
    "lid_right": (tuple(-v for v in UP), 8.75, "head"),
    "neck_hor": ((0.0, -1.0, 0.0), 5.25, "platform"),
    "neck_ver": ((0.0, 1.0, 0.0), 5.25, "platform"),
}

PINION_TEETH, RING_TEETH = 28, 38      # neck turns by a gear, the ring is part of the fixed base
NECK_AXIS = (0.0, 60.0, 0.0)           # vertical
EYE_R, EYE_L = (-37.5, 16.88, 21.15), (37.5, 16.88, 21.15)  # eyeball centres, camera in the -x one

# Planar four-bar linkages in the (y, z) plane: servo shaft, crank pin, pin on the driven part, its hinge.
# The pins are fitted to the ball joints: their surface normals all pass through the centre.
EYES_VER = ((59.45, 5.65), (65.28, 21.68), (22.69, 37.12), (16.88, 21.15))  # a parallelogram
LID = ((60.82, 9.41), (65.28, 21.68), (25.17, 36.26), (16.88, 21.15))
NECK_VER = ((41.23, -60.10), (23.17, -60.10), (34.50, -20.59), (68.41, -37.29))
EYE_CRANK = 15.0     # mm, arm of each eyeball to the tie rod
EYE_HORN = 15.0      # mm, arm of the servo to the tie rod
EYE_PIN = (0.0, 16.45, 1.34)  # tie rod pin, seen from the eyeball centre
# The lower lids have no linkage. In the files they sit too low to meet the closed upper lid; where they
# are really mounted is not in the files, so they are placed where the eye closes.
LOWER_LID_RAISE = 18.0   # degrees

# (part, centre of the body within the file or None for the whole file, group)
PARTS = [
    ("E_BearingBottom", None, "base"), ("E_Bearing_Roller_(x12)", None, "base"), ("ChestShell", None, "chest"),
    ("E_BearingServoBase", None, "platform"), ("E_Bearing_Retaining_Ring", None, "platform"),
    ("E_Race_Part_1", None, "platform"), ("E_Race_Part_2", None, "platform"),
    ("NeckPivot", (-3.7, 67.0, -46.7), "platform"),
    ("E_Spur_gear_(28_teeth)", None, "pinion"),
    ("YNeckLever", (-35.9, 31.9, -60.1), "neck_crank"),
    ("YNeckLever", (-38.2, 28.8, -40.3), "neck_link"),
    ("NeckPivot", (0.0, 66.9, -27.3), "head"),
    ("E_SnapEyemech_v20_(2)", None, "head"), ("E_SnapEyemech_v20_(1)", None, "head"),
    ("E_SnapEyemech_v20_(3)", None, "head"), ("E_SnapEyemech_v20", None, "head"),
    ("E_Base", None, "head"), ("E_Base_(1)", None, "head"), ("E_Base_(2)", None, "head"),
    ("E_Base_(3)", None, "head"), ("E_Part_47", None, "head"), ("E_Part_48", None, "head"),
    ("PCBHOlder", None, "head"), ("E_LidTR", None, "lid_lower"), ("E_LidTR_(1)", None, "lid_lower"),
    ("YAxisEye", (0.0, 21.7, 22.8), "eyes_pitch"),
    ("XAxisBase", (0.0, 21.8, 17.2), "eyes_pitch"),
    ("XAxisEye", (-0.0, 28.4, 30.4), "eyes_hor_horn"),
    ("XAxisEye", (0.0, 37.7, 23.4), "tie_rod"),
    ("XAxisEye", (37.5, 24.5, 24.3), "eye_l"), ("XAxisBase", (37.5, 16.4, 15.5), "eye_l"), ("DecoyEye", None, "eye_l"),
    ("XAxisEye", (-37.5, 24.5, 24.3), "eye_r"), ("XAxisBase", (-37.5, 16.4, 15.5), "eye_r"), ("CameraEye", None, "eye_r"),
    ("YAxisEye", (-15.2, 62.6, 13.9), "eyes_ver_horn"),
    ("YAxisEye", (-13.3, 43.3, 33.7), "eyes_ver_link"),
    ("LeftLid", (37.5, 15.9, 28.4), "lid_right"), ("LeftLid", (57.3, 63.3, 15.8), "lid_right_horn"),
    ("LeftLid", (55.4, 44.9, 29.4), "lid_right_link"),
    ("RightLid", (-37.5, 15.9, 28.4), "lid_left"), ("RightLid", (-57.3, 63.3, 15.8), "lid_left_horn"),
    ("RightLid", (-55.4, 44.9, 29.4), "lid_left_link"),
    ("FaceShell", None, "shell"), ("RearFace", None, "shell"), ("EarMeshes", None, "shell"),
]

# --- 4x4 matrices, row by row ---

IDENTITY = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)


def mul(a, b):
    return tuple(sum(a[4 * r + k] * b[4 * k + c] for k in range(4)) for r in range(4) for c in range(4))


def translation(v):
    return (1.0, 0.0, 0.0, v[0], 0.0, 1.0, 0.0, v[1], 0.0, 0.0, 1.0, v[2], 0.0, 0.0, 0.0, 1.0)


def rotation(point, axis, degrees):
    """Turn about the line through `point` along `axis`."""
    n = math.sqrt(sum(a * a for a in axis))
    x, y, z = (a / n for a in axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    r = (c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s,
         y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s,
         z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c))
    t = [point[i] - sum(r[3 * i + k] * point[k] for k in range(3)) for i in range(3)]
    return (r[0], r[1], r[2], t[0], r[3], r[4], r[5], t[1], r[6], r[7], r[8], t[2], 0.0, 0.0, 0.0, 1.0)


def apply(m, p):
    return tuple(m[4 * r] * p[0] + m[4 * r + 1] * p[1] + m[4 * r + 2] * p[2] + m[4 * r + 3] for r in range(3))


# --- linkages ---

def _angle(v):
    return math.degrees(math.atan2(v[1], v[0]))


def _wrap(degrees):
    return (degrees + 180.0) % 360.0 - 180.0


def four_bar(linkage, horn_degrees):
    """Turn the crank by `horn_degrees`. Returns (crank pin, driven pin, turn of the driven part)."""
    o1, a0, b0, o2 = linkage
    c, s = math.cos(math.radians(horn_degrees)), math.sin(math.radians(horn_degrees))
    ry, rz = a0[0] - o1[0], a0[1] - o1[1]
    a = (o1[0] + c * ry - s * rz, o1[1] + s * ry + c * rz)
    rod, lever = math.dist(a0, b0), math.dist(b0, o2)
    d = math.dist(a, o2)
    d = min(max(d, abs(rod - lever) + 1e-9), rod + lever - 1e-9)  # past a dead point: stay stretched
    u = ((o2[0] - a[0]) / math.dist(a, o2), (o2[1] - a[1]) / math.dist(a, o2))
    along = (rod * rod - lever * lever + d * d) / (2 * d)
    across = math.sqrt(max(rod * rod - along * along, 0.0))
    # the same elbow side as in the files
    side = math.copysign(1.0, (o2[0] - a0[0]) * (b0[1] - a0[1]) - (o2[1] - a0[1]) * (b0[0] - a0[0]))
    b = (a[0] + along * u[0] - side * across * u[1], a[1] + along * u[1] + side * across * u[0])
    turn = _wrap(_angle((b[0] - o2[0], b[1] - o2[1])) - _angle((b0[0] - o2[0], b0[1] - o2[1])))
    return a, b, turn


def _rod(linkage, a, b):
    """Move the push rod so that its pins are at `a` and `b`."""
    _, a0, b0, _ = linkage
    turn = _angle((b[0] - a[0], b[1] - a[1])) - _angle((b0[0] - a0[0], b0[1] - a0[1]))
    return mul(translation((0.0, a[0] - a0[0], a[1] - a0[1])), rotation((0.0,) + a0, X, turn))


def _horn(name, angle):
    """Turn of a horn about +x for a servo whose shaft lies along x."""
    return (angle - 90.0) * SHAFTS[name][1][0]


# The horn angle of a closed lid: the dead point of the linkage, where the lid is furthest down.
_LID_HORN_CLOSED = max((h / 10 for h in range(0, 1100)), key=lambda h: four_bar(LID, h)[2])
_LID_DOWN = four_bar(LID, _LID_HORN_CLOSED)[2]


def _lid(name, angle):
    """Both lids are shut at 90; they open in opposite servo directions."""
    horn = _LID_HORN_CLOSED + _horn(name, angle)
    return four_bar(LID, horn), horn


def joints(angles):
    """The angles of the driven parts in degrees, for servo angles in SERVO_NAMES order."""
    eyes_hor, eyes_ver, lid_left, lid_right, neck_hor, neck_ver = angles
    eye_side = math.sin(math.radians(eyes_hor - 90.0)) * EYE_HORN / EYE_CRANK
    return {
        "neck_yaw": (neck_hor - 90.0) * PINION_TEETH / RING_TEETH,  # + towards the viewer's right
        "neck_pitch": -four_bar(NECK_VER, _horn("neck_ver", neck_ver))[2],    # + up
        "eye_yaw": math.degrees(math.asin(max(-1.0, min(1.0, eye_side)))),
        "eye_pitch": -four_bar(EYES_VER, _horn("eyes_ver", eyes_ver))[2],
        "lid_left": _LID_DOWN - _lid("lid_left", lid_left)[0][2],             # 0 shut, + open
        "lid_right": _LID_DOWN - _lid("lid_right", lid_right)[0][2],
    }


CAD_TILT = 20.0  # degrees the eyes look above level with all servos at 90


def gaze(angles):
    """(azimuth, elevation) in degrees of where the camera looks, 0 = as with all servos at 90."""
    j = joints(angles)
    turns = (rotation((0, 0, 0), (0.0, 0.0, 1.0), j["neck_yaw"]),
             rotation((0, 0, 0), X, -j["neck_pitch"] - j["eye_pitch"]),
             rotation((0, 0, 0), UP, j["eye_yaw"]))
    x, y, z = apply(mul(mul(turns[0], turns[1]), turns[2]), (0.0, -0.940, 0.342))
    return (math.degrees(math.atan2(x, -y)),
            math.degrees(math.asin(z / math.sqrt(x * x + y * y + z * z))) - CAD_TILT)


# The lid edges seen from the lens, in degrees above the gaze of the eyes' resting position: the upper
# one moves with the lid and stands here when it is as open as in the files, the lower one is fixed.
UPPER_EDGE_AS_IN_FILES, LOWER_EDGE = 20.0, -22.0


def camera_sees(angles, up):
    """Whether something `up` degrees above the middle of the picture is between the camera's lids.

    The camera is in the -x eye, under lid_left. shortcut: only the lids, the face shell starts to
    cover just beyond the servo limits."""
    j = joints(angles)
    upper = UPPER_EDGE_AS_IN_FILES + j["lid_left"] - _LID_DOWN
    return LOWER_EDGE - j["eye_pitch"] < up < upper - j["eye_pitch"]


def pose(angles):
    """Group of parts -> matrix that moves it from its place in the files."""
    eyes_hor, eyes_ver, lid_left, lid_right, neck_hor, neck_ver = angles
    j = joints(angles)
    result = {"base": IDENTITY, "chest": IDENTITY}
    platform = result["platform"] = rotation(NECK_AXIS, (0.0, 0.0, 1.0), j["neck_yaw"])
    result["pinion"] = mul(platform, rotation(*SHAFTS["neck_hor"], neck_hor - 90.0))

    horn = _horn("neck_ver", neck_ver)
    a, b, _ = four_bar(NECK_VER, horn)
    result["neck_crank"] = mul(platform, rotation((0.0,) + NECK_VER[0], X, horn))
    result["neck_link"] = mul(platform, _rod(NECK_VER, a, b))
    head = result["head"] = result["shell"] = mul(platform, rotation((0.0,) + NECK_VER[3], X, -j["neck_pitch"]))

    horn = _horn("eyes_ver", eyes_ver)
    a, b, _ = four_bar(EYES_VER, horn)
    result["eyes_ver_horn"] = mul(head, rotation((0.0,) + EYES_VER[0], X, horn))
    result["eyes_ver_link"] = mul(head, _rod(EYES_VER, a, b))
    pitch = result["eyes_pitch"] = mul(head, rotation((0.0,) + EYES_VER[3], X, -j["eye_pitch"]))

    result["eyes_hor_horn"] = mul(pitch, rotation(*SHAFTS["eyes_hor"], eyes_hor - 90.0))
    for group, centre in (("eye_l", EYE_L), ("eye_r", EYE_R)):
        result[group] = mul(pitch, rotation(centre, UP, j["eye_yaw"]))
    moved = apply(rotation((0.0, 0.0, 0.0), UP, j["eye_yaw"]), EYE_PIN)
    result["tie_rod"] = mul(pitch, translation(tuple(m - p for m, p in zip(moved, EYE_PIN))))

    result["lid_lower"] = mul(head, rotation((0.0,) + LID[3], X, -LOWER_LID_RAISE))
    for name, angle, sign in (("lid_left", lid_left, -1), ("lid_right", lid_right, 1)):
        (a, b, turn), horn = _lid(name, angle)
        x = sign * abs(SHAFTS[name][0][0])
        result[name] = mul(head, rotation((x,) + LID[3], X, turn))
        result[name + "_horn"] = mul(head, rotation((x,) + LID[0], X, horn))
        result[name + "_link"] = mul(head, _rod(LID, a, b))
    return result
