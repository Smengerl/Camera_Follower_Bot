"""Acceptance of M4: host, protocol and Pico program in a closed loop with a virtual face."""
import pytest

from behaviour import mechanics, tuning
from camera_follower_bot.sim import loop
from camera_follower_bot.sim.world import World
from sim_clock import SimClock

STEPS = [(2, 90), (22, 125), (42, 150), (62, 100), (82, 90)]  # (until second, face direction)
COMBINATIONS = [(ratio, gain, delay) for ratio in (0.6, 1.0, 1.6) for gain in (1.5, 3.0, 6.0) for delay in (0, 0.2, 0.4)
                if not (gain == 6.0 and delay == 0.4)]  # there the eyes swing on their own


def face_at(t):
    hor = next((direction for until, direction in STEPS if t < until), 90)
    return hor, 90 + (hor - 90) * 0.6


@pytest.mark.parametrize("ratio, gain, delay", COMBINATIONS)
def test_neck_settles_without_swinging(monkeypatch, ratio, gain, delay):
    sim = SimClock(monkeypatch)
    monkeypatch.setattr(tuning, "KP", gain)  # also stands for a wrongly assumed field of view
    world = World(delay_s=delay, fov=None, mechanics=lambda a: (  # the head turns `ratio` times as far as assumed
        a[0] - 90 + ratio * mechanics.head_yaw(a[4]), a[1] - 90 + ratio * mechanics.head_pitch(a[5])))
    necks = []
    for frame in range(82 * 30):
        sim.now = frame / 30
        loop.step(sim.now, face_at(sim.now), world, sim.manager)
        status = sim.manager.get_status()
        if status:
            necks.append((sim.now, status[1][4], status[1][5]))
    assert any(neck != 90 for _, neck, _ in necks), "the head never moved"
    for end in (22, 42, 62, 82):
        for axis in (1, 2):
            last = [row[axis] for row in necks if end - 6 <= row[0] < end]
            assert max(last) - min(last) <= 5, f"swinging before {end} s: {sorted(set(last))}"
