"""Acceptance of M4: host, protocol and Pico program in a closed loop with a virtual face."""
import pytest

from behaviour import mechanics
from camera_follower_bot.sim import loop
from camera_follower_bot.sim.world import World
from sim_clock import SimClock

STEPS = [(2, 90), (22, 125), (42, 150), (62, 100), (82, 90)]  # (until second, face direction)
COMBINATIONS = [(ratio, gain, delay) for ratio in (0.6, 1.0, 1.6) for gain in (0.8, 1.0, 1.25) for delay in (0.05, 0.15, 0.25)]


def face_at(t):
    hor = next((direction for until, direction in STEPS if t < until), 90)
    return hor, 90 + (hor - 90) * 0.6


@pytest.mark.parametrize("ratio, gain, delay", COMBINATIONS)
def test_neck_settles_without_swinging(monkeypatch, ratio, gain, delay):
    sim = SimClock(monkeypatch)
    look = World.look  # gain: as with a wrongly assumed field of view
    monkeypatch.setattr(World, "look", lambda *a: (e := look(*a)) and (e[0] * gain, e[1] * gain))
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
