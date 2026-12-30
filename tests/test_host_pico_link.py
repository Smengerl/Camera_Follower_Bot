"""Milestone M1: the host's SerialManager against the Pico's main loop, over an in-memory wire."""
import types

import pytest

from camera_follower_bot import serial_manager as sm
from test_follower_bot import ENABLE_PIN, MODE_PIN, Bot


@pytest.mark.parametrize("mode_level, enable_level, state", [
    (1, 1, "tracking"),
    (1, 0, "off"),
    (0, 1, "hold"),
])
def test_heartbeat_status_and_relax_end_to_end(monkeypatch, mode_level, enable_level, state):
    bot = Bot(monkeypatch)
    bot.levels[MODE_PIN], bot.levels[ENABLE_PIN] = mode_level, enable_level
    to_pico, to_host = bytearray(), bytearray()
    sent = []

    def take(buffer, size):
        data = bytes(buffer[:size])
        del buffer[:size]
        return data

    class Port:
        is_open = True

        def __init__(self, *args, **kwargs):
            pass

        def write(self, data):
            sent.append(data)
            to_pico.extend(data)

        @property
        def in_waiting(self):
            return len(to_host)

        def read(self, size):
            return take(to_host, size)

        def close(self):
            pass

    stdin = types.SimpleNamespace(read=lambda size: take(to_pico, size))
    reader = bot.fb.InputReader
    monkeypatch.setattr(bot.fb, "InputReader", lambda: reader(stream=stdin, ready=lambda: bool(to_pico)))
    monkeypatch.setattr(bot.fb, "print", lambda line: to_host.extend((line + "\r\n").encode()), raising=False)
    monkeypatch.setattr(sm, "serial", types.SimpleNamespace(Serial=Port))
    monkeypatch.setattr(sm, "time", types.SimpleNamespace(time=lambda: 1000 + bot.now / 1000))
    host = sm.SerialManager(device_reset_seconds=0)
    host.connect()
    states, relax_sent = set(), []

    def pico_sleeps_while_the_host_works(seconds):
        if bot.now > 15000 and not relax_sent:
            relax_sent.append(host.write(b"RELAX\n"))
        elif not relax_sent:
            host.send_heartbeat()
        host.read_stdout()
        if host.get_status():
            states.add(host.get_status()[0])
        bot._sleep(seconds)

    monkeypatch.setattr(bot.fb, "time", types.SimpleNamespace(sleep=pico_sleeps_while_the_host_works))
    bot.stop_ms = 40000
    bot.fb.main()  # returns because RELAX ends the loop
    host.read_stdout()

    assert sent.count(b"-\n") >= 10  # about one per second
    assert states == {state}
    assert "ACK_RELAX" in host.get_stdout_buffer()
    assert not to_pico and not bot.errors
