import pytest

from rpi_pico_code import protocol


def test_position_round_trip():
    assert protocol.encode_position(12, -7) == "12,-7\n"
    assert protocol.decode_line(protocol.encode_position(12, -7)) == (12, -7, False)


def test_heartbeat_is_valid_and_carries_no_target():
    assert protocol.decode_line(protocol.HEARTBEAT + "\n") == (None, None, False)


def test_relax_and_garbage():
    assert protocol.decode_line("RELAX\r\n") == (None, None, True)
    for line in ("", "12,", "a,b", "--", "1,2,3"):
        assert protocol.decode_line(line) == (None, None, None)


def test_status_round_trip():
    line = protocol.encode_status(protocol.TRACKING, (90, 100, 140, 80.0, 90, 72))
    assert line == "S:tracking,90,100,140,80,90,72"
    assert protocol.decode_status(line) == ("tracking", (90, 100, 140, 80, 90, 72))


@pytest.mark.parametrize("line", ["S:tracking,1,2", "S:nonsense,1,2,3,4,5,6", "S:off,a,2,3,4,5,6", "I: log", ""])
def test_broken_status_is_rejected(line):
    assert protocol.decode_status(line) is None
