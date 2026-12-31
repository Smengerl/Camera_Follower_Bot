#!/usr/bin/env python3
"""How human the movement is, in numbers: fixed scenes against the simulated robot, on a virtual clock.

    ./scripts/motion_report.py

Camera delay 0.15 s (assumed). Servo speeds are estimates. Nothing here is measured on the robot.
"""
import contextlib
import random
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from camera_follower_bot import link  # noqa: E402
from camera_follower_bot.sim import kinematics, loop  # noqa: E402
from camera_follower_bot.sim.mock_robot import tuning  # noqa: E402
from camera_follower_bot.sim.world import World  # noqa: E402

DELAY_S, FPS = 0.15, 30
SETTLED_DEG = 3.0  # the eyes rest anywhere within their dead zone of 2.5 degrees


@contextlib.contextmanager
def robot(randint=None):
    """(clock, manager, world) of a fresh simulated robot; time only passes when the clock is set."""
    clock = [0.0]
    real_time = link.time
    habits = {name: getattr(tuning, name) for name in ("LOOK_AWAY_DEG", "IDLE_GLANCE_DEG", "BETWEEN_EYES_DEG")}
    for name in habits:  # they would blur the numbers about following
        setattr(tuning, name, 0)
    link.time = types.SimpleNamespace(time=lambda: 1000 + clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
    try:
        manager = loop.simulated_manager(clock=lambda: clock[0], randint=randint or random.Random(1).randint)
        manager.connect()
        yield clock, manager, World(delay_s=DELAY_S, mechanics=kinematics.gaze, sees=kinematics.camera_sees)
    finally:
        link.time = real_time
        for name, value in habits.items():
            setattr(tuning, name, value)


def play(face_at, seconds, randint=None):
    """One row per frame: (time, face, gaze, servo angles, status) while the robot watches `face_at(t)`."""
    rows = []
    with robot(randint) as (clock, manager, world):
        for frame in range(int(seconds * FPS)):
            clock[0] = frame / FPS
            face = face_at(clock[0])
            loop.step(clock[0], face, world, manager)
            status = manager.get_status()
            if status:
                angles = manager.ser.actual_angles()
                rows.append((clock[0], face, world.gaze(angles), angles, status))
    return rows


def jump(face, start=3.0, seconds=9.0):
    """The face jumps from straight ahead to `face`."""
    rows = [r for r in play(lambda t: face if t >= start else (90, 90), seconds) if r[0] >= start]
    axis = 0 if face[0] != 90 else 1
    size = face[axis] - 90
    errors = [(r[0] - start, (face[axis] - r[2][axis]) * (1 if size > 0 else -1)) for r in rows]
    settled = next((t for i, (t, _) in enumerate(errors) if all(abs(e) <= SETTLED_DEG for _, e in errors[i:])), None)
    servo = 4 + axis
    head_start = next((r[0] - start for r in rows if abs(r[3][servo] - rows[0][3][servo]) > 0.5), None)
    arrived = next((i for i, (_, e) in enumerate(errors) if e <= 4), None)
    turning = [abs(errors[i][1]) for i in range(arrived or len(rows), len(rows))
               if i and abs(rows[i][3][servo] - rows[i - 1][3][servo]) > 0.05]
    head = kinematics.joints(rows[-1][3])["neck_yaw" if axis == 0 else "neck_pitch"]
    return {"overshoot": max(0.0, -min(e for _, e in errors)), "settled_s": settled, "head_start_s": head_start,
            "error_while_head_turns": max(turning, default=0.0), "head_share": head / (rows[-1][2][axis] - 90)}


def rising_face():
    """A face moving up slowly to 35 degrees: how long is it lost outside blinks, where does the gaze end?"""
    rows = play(lambda t: (90, 90 + min(35.0, max(0.0, t - 3) * 5)), 16)
    open_lids = [r for r in rows if r[0] >= 3 and abs(r[3][2] - r[4][1][2]) < 5]  # not in the middle of a blink
    hidden = sum(not kinematics.camera_sees(r[3], r[1][1] - r[2][1]) for r in open_lids)
    return {"face_hidden_s": hidden / FPS, "final_error": rows[-1][1][1] - rows[-1][2][1]}


def walking_face():
    """Someone walking past at 20 degrees per second: how far behind is the gaze on average?"""
    rows = play(lambda t: (90 - 30 + min(60.0, max(0.0, t - 2) * 20), 90), 5)
    lags = [abs(r[1][0] - r[2][0]) for r in rows if r[0] >= 3]
    return {"lag": sum(lags) / len(lags), "worst": max(lags)}


def idle_look():
    """One look around to 30 degrees: how far the gaze falls back after first getting there."""
    gaze = [r[2][0] - 90 for r in play(lambda t: None, 6, randint=lambda low, high: high)]
    peak = fallback = 0.0
    for value in gaze:
        peak = max(peak, value)
        fallback = max(fallback, peak - value)
    return {"fallback": fallback, "final": gaze[-1]}


def report():
    scenes = {"10 deg right": jump((100, 90)), "20 deg right": jump((110, 90)), "30 deg right": jump((120, 90)),
              "15 deg up": jump((90, 105)), "face moving up": rising_face(), "walking past": walking_face(),
              "looking around": idle_look()}
    lines = []
    for scene, numbers in scenes.items():
        shown = ", ".join(f"{name} {'never' if value is None else f'{value:.2f}'}" for name, value in numbers.items())
        lines.append(f"{scene:16} {shown}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
