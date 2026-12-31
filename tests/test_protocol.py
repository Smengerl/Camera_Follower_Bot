import random

import pytest

from camera_follower_bot.link import SerialManager
from rpi_pico_code import protocol


def test_position_round_trip():
    assert protocol.encode_position(12.3, -7) == "D123,-70\n"  # tenths of a degree on the wire
    assert protocol.decode_line(protocol.encode_position(12.3, -7)) == (12.3, -7, False)


def test_heartbeat_is_valid_and_carries_no_target():
    assert protocol.decode_line(protocol.HEARTBEAT + "\n") == (None, None, False)


def test_relax_and_garbage():
    assert protocol.decode_line("RELAX\r\n") == (None, None, True)
    # "12,5" is what a host sends that still counts in pixels
    for line in ("", "D12,", "Da,b", "--", "D1,2,3", "12,5", "D"):
        assert protocol.decode_line(line) == (None, None, None)


def test_status_round_trip():
    line = protocol.encode_status(protocol.TRACKING, (90, 100, 140, 80.0, 90, 72))
    assert line == "S:tracking,90,100,140,80,90,72"
    assert protocol.decode_status(line) == ("tracking", (90, 100, 140, 80, 90, 72))


@pytest.mark.parametrize("line", ["S:tracking,1,2", "S:nonsense,1,2,3,4,5,6", "S:off,a,2,3,4,5,6", "I: log", ""])
def test_broken_status_is_rejected(line):
    assert protocol.decode_status(line) is None


@pytest.mark.parametrize("line,expected", [
    ((12, -7), "D120,-70\n"),
    ((0, 0), "D0,0\n"),
    ((-0.5, 10.04), "D-5,100\n"),
    ((-5, None), None),
    ((None, 10), None),
    ((None, None), None),
])
def test_host_encoding(line, expected):
    encoded = SerialManager.encode_line(line[0], line[1]) 
    assert encoded == expected


@pytest.mark.parametrize("line,expected", [
    ("D123,-7\n", (12.3, -0.7, False)),
    ("D0,0\n", (0, 0, False)),
    ("-5,10\n", (None, None, None)),
    ("badline\n", (None, None, None)),
    ("D-5,10", (-0.5, 1, False)),
    ("D3,", (None, None, None)),
    ("D2", (None, None, None)),
    ("", (None, None, None)),
    ("RELAX\n", (None, None, True)),
    ("-\n", (None, None, False)),
    ("RELAX", (None, None, True)),
    ("  RELAX  \n", (None, None, True)),
])
def test_decode(line, expected):
    decoded = protocol.decode_line(line)
    assert decoded == expected


@pytest.mark.parametrize("line", [
    (random.randint(-1000, 1000), random.randint(-1000, 1000), False)
    for _ in range(100)
])
def test_encode_decode_round_trip(line):
    encoded = SerialManager.encode_line(line[0], line[1])
    decoded = protocol.decode_line(encoded)
    assert decoded == line


def test_status_angles_are_rounded_not_cut_off():
    assert protocol.encode_status("idle", (89.6, 90.4, 90, 90, 90, 90)) == "S:idle,90,90,90,90,90,90"
