"""The Pico reads byte by byte and never waits for a newline."""
from input_reader import InputReader


class Stdin:
    def __init__(self):
        self.data = bytearray()

    def feed(self, text):
        self.data += text.encode()

    def ready(self):
        return bool(self.data)

    def read(self, size):
        assert self.data, "read() on an empty stream would block on the Pico"
        chunk, self.data = bytes(self.data[:size]), self.data[size:]
        return chunk


def make():
    stdin = Stdin()
    return stdin, InputReader(stream=stdin, ready=stdin.ready)


def test_incomplete_line_is_buffered_until_the_newline_arrives():
    stdin, reader = make()
    stdin.feed("12,")
    assert reader.read_latest() == (None, None, None)
    stdin.feed("5\n")
    assert reader.read_latest() == (12, 5, False)


def test_latest_complete_line_wins():
    stdin, reader = make()
    stdin.feed("1,1\n2,2\n3,")
    assert reader.read_latest() == (2, 2, False)


def test_relax_is_not_lost_when_more_lines_follow():
    stdin, reader = make()
    stdin.feed("RELAX\n1,1\n-\n")
    assert reader.read_latest() == (None, None, True)
    assert reader.read_latest() == (None, None, None)


def test_overlong_line_is_dropped_as_a_whole():
    stdin, reader = make()
    stdin.feed("9" * 100 + ",1\n4,4\n")
    assert reader.read_latest() == (4, 4, False)
    stdin.feed("9" * 100 + ",1\n")
    assert reader.read_latest() == (None, None, None)
