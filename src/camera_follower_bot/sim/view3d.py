"""The simulated robot in 3D, in the browser, with sliders for the behaviour values.

The meshes are Will Cogley's print files (CC BY-NC-SA, not part of this repository), read straight from
the downloaded zip. kinematics.py says where they go; the page only draws.
"""
import array
import io
import json
import math
import re
import struct
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from camera_follower_bot.sim import kinematics
from camera_follower_bot.sim.mock_robot import tuning  # the module the simulated robot reads

PAGE = Path(__file__).with_name("view3d.html")

# name -> (lowest, highest) of the sliders
SLIDERS = {
    "NECK_DELAY_MS": (0, 4000), "NECK_SPEED_DEG_PER_S": (5, 300), "NECK_HOR_SHARE": (0.0, 1.5),
    "NECK_VER_SHARE": (0.0, 1.5), "DEADZONE_NECK": (0, 45), "NECK_FULL_SHARE_DEG": (0, 60), "NECK_ACCEL_DEG_PER_S2": (30, 2000),
    "EYE_VER_COMFORT": (5, 15), "DEADZONE_EYE": (0.0, 10.0), "EYE_SPEED_DEG_PER_S": (30, 600), "CAMERA_DELAY_MS": (0, 500),
    "LID_OPENING": (0.0, 42.6), "MIN_BLINK_WAIT_MS": (200, 10000), "MAX_BLINK_WAIT_MS": (200, 15000),
    "BLINK_TIME_MS": (50, 800), "BLINK_SHIFT_DEG": (10, 100), "IDLE_AFTER_MS": (500, 10000), "IDLE_GAZE_MIN_MS": (200, 10000),
    "IDLE_GAZE_MAX_MS": (200, 15000), "IDLE_GLANCE_DEG": (0, 10), "IDLE_GLANCE_MIN_MS": (200, 5000),
    "IDLE_GLANCE_MAX_MS": (200, 5000), "EYE_CONTACT_MIN_MS": (500, 15000), "EYE_CONTACT_MAX_MS": (500, 15000),
    "LOOK_AWAY_DEG": (0, 30), "LOOK_AWAY_MS": (200, 3000), "BETWEEN_EYES_DEG": (-8.0, 8.0),
    "IDLE_GAZE_HOR": (0, 60), "IDLE_GAZE_VER": (0, 40),
    "FALL_ASLEEP_MS": (100, 5000), "WAKE_MS": (100, 5000), "SLEEP_NECK_VER": (40, 90),
}
ORDERED = [("MIN_BLINK_WAIT_MS", "MAX_BLINK_WAIT_MS"), ("DEADZONE_NECK", "NECK_FULL_SHARE_DEG"),
           ("IDLE_GAZE_MIN_MS", "IDLE_GAZE_MAX_MS"),
           ("IDLE_GLANCE_MIN_MS", "IDLE_GLANCE_MAX_MS"), ("EYE_CONTACT_MIN_MS", "EYE_CONTACT_MAX_MS")]


def set_value(name, value):
    """Change a behaviour value while the robot runs. Raises ValueError on anything odd."""
    low, high = SLIDERS.get(name, (None, None))
    if low is None or isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError(f"not a value for a slider: {name}={value!r}")
    value = int(round(value)) if isinstance(getattr(tuning, name), int) else float(value)
    for smaller, larger in ORDERED:  # random.randint needs them in order
        if (name == smaller and value > getattr(tuning, larger)) or (name == larger and value < getattr(tuning, smaller)):
            raise ValueError(f"{smaller} must not exceed {larger}")
    setattr(tuning, name, value)


def save_values(path=Path(tuning.__file__)):
    """Write the current values into tuning.py, keeping its comments. Returns the changed names."""
    text = path.read_text(encoding="utf-8")
    changed = []
    for name in SLIDERS:
        pattern = re.compile(rf"^({name} = )(-?[\d.]+)", re.M)
        found = pattern.search(text)
        value = getattr(tuning, name)
        if found and float(found.group(2)) != value:
            text = pattern.sub(rf"\g<1>{round(value, 4)}", text)
            changed.append(name)
    if changed:
        path.write_text(text, encoding="utf-8")
    return changed


# --- meshes ---

def _file_key(name):
    return name.rsplit("/", 1)[-1][:-4].replace("EyeMech ε3.1 - ", "E_").replace(" ", "_")


def _triangles(stl):
    """Nine floats per triangle from a binary STL."""
    count = struct.unpack_from("<I", stl, 80)[0]
    if len(stl) != 84 + 50 * count:
        raise ValueError("not a binary STL")
    data = bytearray()
    for offset in range(84 + 12, 84 + 50 * count, 50):  # skip the normal of each record
        data += stl[offset:offset + 36]
    return bytes(data)


def _bodies(mesh):
    """Split into connected bodies: triangles that share a corner."""
    parent = {}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    corners = [(mesh[i:i + 12], mesh[i + 12:i + 24], mesh[i + 24:i + 36]) for i in range(0, len(mesh), 36)]
    for triangle in corners:
        for corner in triangle:
            parent.setdefault(corner, corner)
        root = find(triangle[0])
        for corner in triangle[1:]:
            parent[find(corner)] = root
    bodies = {}
    for triangle in corners:
        bodies.setdefault(find(triangle[0]), []).append(b"".join(triangle))
    return [b"".join(body) for body in bodies.values()]


def _centre(mesh):
    values = array.array("f", mesh)
    return tuple((min(values[i::3]) + max(values[i::3])) / 2 for i in range(3))


def load_parts(source):
    """[(group, nine floats per triangle)] from the downloaded zip (a path or its bytes)."""
    with zipfile.ZipFile(io.BytesIO(source) if isinstance(source, bytes) else source) as archive:
        files = {_file_key(n): n for n in archive.namelist() if n.lower().endswith(".stl")}
        wanted = {name for name, _, _ in kinematics.PARTS}
        if wanted - set(files):
            raise ValueError(f"these parts are missing in the zip: {sorted(wanted - set(files))}")
        meshes = {name: _triangles(archive.read(files[name])) for name in wanted}
    bodies = {name: [(_centre(b), b) for b in _bodies(meshes[name])]
              for name, centre, _ in kinematics.PARTS if centre}
    parts = []
    for name, centre, group in kinematics.PARTS:
        if centre is None:
            parts.append((group, meshes[name]))
            continue
        nearest = min(bodies[name], key=lambda body: math.dist(body[0], centre))
        if math.dist(nearest[0], centre) > 1.0:
            raise ValueError(f"{name} is not the version that was measured (no body at {centre})")
        parts.append((group, nearest[1]))
    return parts


def _box(origin, u, v, w, size_u, size_v, size_w):
    """A box from `origin` (its centre in u and v, its start in w) as triangles."""
    def corner(a, b, c):
        return tuple(origin[i] + (a - 0.5) * size_u * u[i] + (b - 0.5) * size_v * v[i] + c * size_w * w[i]
                     for i in range(3))

    faces = [((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)), ((0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1)),
             ((0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0)), ((0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)),
             ((0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)), ((1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0))]
    out = array.array("f")
    for a, b, c, d in faces:
        for point in (a, b, c, a, c, d):
            out.extend(corner(*point))
    return out.tobytes()


def servo_parts():
    """The cases of the six MG90S at their measured places: they are bought, so not in the files."""
    parts = []
    for name, (towards, offset, group) in kinematics.CASES.items():
        shaft, out = kinematics.SHAFTS[name]
        back = tuple(-v for v in out)
        across = (back[1] * towards[2] - back[2] * towards[1], back[2] * towards[0] - back[0] * towards[2],
                  back[0] * towards[1] - back[1] * towards[0])
        middle = tuple(shaft[i] + offset * towards[i] for i in range(3))

        def along(depth):
            return tuple(middle[i] + depth * back[i] for i in range(3))

        mesh = _box(along(8.5), towards, across, back, 22.8, 12.2, 22.0)  # case
        mesh += _box(along(13.0), towards, across, back, 32.5, 12.0, 2.5)  # mounting flange
        mesh += _box(tuple(shaft[i] + 1.5 * back[i] for i in range(3)), towards, across, back, 5.0, 5.0, 7.0)
        parts.append((group, mesh))
    return parts


# --- server ---

class View3D:
    def __init__(self, source, port=0):
        """`source`: the zip with the print files. Serves on this computer only."""
        printed = [(group, mesh, "shell" if group in ("shell", "chest") else "part") for group, mesh in load_parts(source)]
        self.parts = printed + [(group, mesh, "servo") for group, mesh in servo_parts()]
        self.state = {}
        self.server = ThreadingHTTPServer(("127.0.0.1", port), self._handler())
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def show(self, manager, face=None):
        """Take over what the robot does now; `face` is the direction of the face (World's degrees)."""
        status = manager.get_status()
        actual = getattr(manager.ser, "actual_angles", None)
        if not status or not actual:
            return
        angles = actual()
        hor, ver = kinematics.gaze(angles)
        self.state = {
            "matrices": kinematics.pose(angles),
            "state": status[0],
            "commanded": status[1],
            "actual": [round(a, 1) for a in angles],
            "gaze": [round(hor, 1), round(ver, 1)],
            "face": None if face is None else [face[0] - 90, face[1] - 90],
        }

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def _handler(self):
        view = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _local(self):
                """Refuse other host names: a website must not reach this server through DNS tricks."""
                port = self.server.server_address[1]
                return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

            def _send(self, body, kind="application/json", code=200):
                if not isinstance(body, bytes):
                    body = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if not self._local():
                    return self._send({"error": "local only"}, code=403)
                if self.path == "/":
                    return self._send(PAGE.read_bytes(), "text/html; charset=utf-8")
                if self.path == "/scene":
                    return self._send([{"group": group, "kind": kind} for group, _, kind in view.parts])
                if self.path == "/state":
                    return self._send(view.state)
                if self.path == "/values":
                    return self._send([{"name": n, "value": getattr(tuning, n), "min": low, "max": high,
                                        "step": 1 if isinstance(getattr(tuning, n), int) else 0.005}
                                       for n, (low, high) in SLIDERS.items()])
                found = re.fullmatch(r"/mesh/(\d+)", self.path)
                if found and int(found.group(1)) < len(view.parts):
                    return self._send(view.parts[int(found.group(1))][1], "application/octet-stream")
                self._send({"error": "not found"}, code=404)

            def do_POST(self):
                # a JSON content type cannot be sent by another website without permission (CORS)
                if not self._local() or self.headers.get("Content-Type") != "application/json":
                    return self._send({"error": "local only"}, code=403)
                try:
                    length = int(self.headers.get("Content-Length", 0))
                    data = json.loads(self.rfile.read(min(length, 1000)) or b"{}")
                    if self.path == "/values":
                        set_value(data["name"], data["value"])
                        return self._send({"ok": True})
                    if self.path == "/save":
                        return self._send({"saved": save_values()})
                except (ValueError, KeyError, TypeError) as error:
                    return self._send({"error": str(error)}, code=400)
                self._send({"error": "not found"}, code=404)

        return Handler
