import os
import subprocess
import sys
from pathlib import Path

from camera_follower_bot.sim import loop
from camera_follower_bot.sim.world import World
from sim_clock import SimClock

SRC = str(Path(__file__).parent.parent / "src")


def status_after(sim, seconds):
    sim.now = seconds
    sim.manager.read_stdout()
    return sim.manager.get_status()


def test_robot_catches_up_on_the_cycles_that_are_due(monkeypatch):
    sim = SimClock(monkeypatch)
    robot = sim.manager.ser
    cycles = []
    tick = robot.app.tick
    robot.app.tick = lambda: cycles.append(robot.clock.ms) or tick()
    status_after(sim, 0.999)
    assert cycles == list(range(0, 1000, 100))


def test_output_does_not_arrive_before_its_time(monkeypatch):
    sim = SimClock(monkeypatch)
    assert status_after(sim, 0.05)[1][2:4] == (90, 90)   # lids closed: the blink is visible
    assert status_after(sim, 0.25)[1][2:4] == (170, 40)  # and open again


def test_eyes_move_and_logs_arrive(monkeypatch):
    sim = SimClock(monkeypatch)
    status_after(sim, 0.5)
    sim.manager.send_position(-1026, 0)
    assert status_after(sim, 1.0)[1][0] == 120
    assert any(line.startswith("I: Move eyes") for line in sim.manager.get_stdout_buffer())


def test_relax_puts_the_robot_to_sleep_and_is_acknowledged(monkeypatch):
    sim = SimClock(monkeypatch)
    robot = sim.manager.ser
    assert sim.manager.send_relax_command()
    assert robot.hw.relaxed and status_after(sim, sim.now + 1)[0] == "sleep"


def test_mock_starts_with_only_src_on_the_path():
    """run_camera.sh sets PYTHONPATH=src; the Pico modules import each other by bare name."""
    code = "from camera_follower_bot.sim.mock_robot import MockRobot; MockRobot().in_waiting"
    subprocess.run([sys.executable, "-c", code], check=True, env={**os.environ, "PYTHONPATH": SRC})


def test_webcam_face_is_turned_into_what_the_robot_sees(monkeypatch):
    sim = SimClock(monkeypatch)
    manager = loop.simulated_manager(loop.WebcamSimulation, clock=lambda: sim.now, randint=lambda low, high: 3000)
    manager.world = World()
    manager.connect()
    sent = []
    monkeypatch.setattr(manager, "write", sent.append)
    manager.send_position(-100, 0)  # no status yet: nothing to compare with
    sim.now = 0.5
    manager.read_stdout()
    manager.send_position(-100, 0)  # face 10 degrees to the right, robot looks straight ahead
    assert sent == [b"-100,0\n"]


def test_pulling_the_cable_puts_the_robot_to_sleep_and_plugging_wakes_it(monkeypatch):
    sim = SimClock(monkeypatch)
    states = []
    for frame in range(20 * 30):
        sim.now = frame / 30
        loop.step(sim.now, (90, 90), World(), sim.manager, plugged_in=not 3 <= sim.now < 12)
        status = sim.manager.get_status()
        if status and status[0] not in states[-1:]:
            states.append(status[0])
    assert states == ["idle", "tracking", "falling_asleep", "sleep", "waking", "idle", "tracking"]


def test_window_loop_pulls_the_cable_with_the_space_bar(monkeypatch):
    sim = SimClock(monkeypatch)
    frames, pictures = iter(range(10 ** 6)), []

    def wait_key(ms):
        frame = next(frames)
        sim.now = frame / 30
        return {90: ord(" "), 300: 27}.get(frame, -1)  # space after 3 s, Esc after 10 s

    monkeypatch.setattr(loop.time, "monotonic", lambda: sim.now)
    for name, stub in [("namedWindow", lambda *a: None), ("setMouseCallback", lambda *a: None),
                       ("imshow", lambda name, image: pictures.append(image)), ("waitKey", wait_key),
                       ("destroyAllWindows", lambda: None)]:
        monkeypatch.setattr(loop.cv2, name, stub)
    loop.run("script", World(), sim.manager)
    assert len(pictures) == 301
    assert sim.manager.ser is None  # closed
