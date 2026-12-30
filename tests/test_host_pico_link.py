"""Milestone M1: the host's SerialManager against the Pico's main loop, over an in-memory wire."""
import types

import pytest

from camera_follower_bot import serial_manager as sm
from pico_harness import ENABLE_PIN, MODE_PIN


@pytest.mark.parametrize("mode_level, enable_level, state", [
    (1, 1, "idle"),
    (1, 0, "off"),
    (0, 1, "hold"),
])
def test_heartbeat_status_and_relax_end_to_end(bot, monkeypatch, mode_level, enable_level, state):
    bot.levels[MODE_PIN], bot.levels[ENABLE_PIN] = mode_level, enable_level
    sent = []

    class Port:
        is_open = True

        def __init__(self, *args, **kwargs):
            pass

        def write(self, data):
            sent.append(data)
            bot.stdin += data

        @property
        def in_waiting(self):
            return len(bot.stdout)

        def read(self, size):
            data = bytes(bot.stdout[:size])
            del bot.stdout[:size]
            return data

        def close(self):
            pass

    monkeypatch.setattr(sm, "serial", types.SimpleNamespace(Serial=Port))
    monkeypatch.setattr(sm, "time", types.SimpleNamespace(time=lambda: 1000 + bot.now / 1000))
    host = sm.SerialManager(device_reset_seconds=0)
    host.connect()
    states, relax_sent = set(), []

    def host_works_while_the_pico_sleeps():
        if bot.now > 15000 and not relax_sent:
            relax_sent.append(host.write(b"RELAX\n"))
        elif not relax_sent:
            host.send_heartbeat()
        host.read_stdout()
        if host.get_status():
            states.add(host.get_status()[0])

    bot.on_sleep = host_works_while_the_pico_sleeps
    before_the_end = []
    bot.run(25, lambda t: before_the_end.extend(host.get_stdout_buffer()))
    assert sent.count(b"-\n") >= 10  # about one per second
    assert state in states
    assert "ACK_RELAX" in before_the_end  # acknowledged while the program keeps running
    assert not bot.stdin
