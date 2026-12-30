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
    assert cycles == [0, 200, 300, 400, 500, 600, 700, 800, 900]  # the first one blinks for 200 ms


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


def test_relax_is_acknowledged_and_stops_the_program(monkeypatch):
    sim = SimClock(monkeypatch)
    robot = sim.manager.ser
    assert sim.manager.send_relax_command(timeout=1.0)
    assert not robot.running and robot.hw.relaxed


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
