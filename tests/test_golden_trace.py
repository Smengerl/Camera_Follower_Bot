"""Recorded pulse changes of the program: a restructuring must reproduce them exactly.

After an intended change of behaviour: UPDATE_GOLDEN=1 ./scripts/test.sh, then review the diff.
"""
import os
from pathlib import Path

import pytest

from pico_harness import EYE_HOR, EYE_VER, LID_LEFT, MODE_PIN, NECK_HOR, NECK_VER

GOLDEN = Path(__file__).parent / "golden"

AUTO_EVENTS = (  # (second, line from the host)
    [(2.0 + i / 10, "-120,90") for i in range(10)]        # small steps right and up
    + [(6.0 + i / 10, "300,-200") for i in range(10)]     # fast to the other side
    + [(9.0, "20,-20"), (9.5, "30,-30")]                  # inside and just beyond the dead zone
    + [(14.0 + i / 10, "-2000,2000") for i in range(10)]  # into the limits
    + [(20.0 + i / 10, "2000,-2000") for i in range(10)]  # into the opposite limits
    + [(26.0, "-1692,1692")]                              # back to the middle in one jump
    + [(32.0, "-1026,0"), (32.6, "1026,0")]               # shorter than the neck delay
    + [(34.0, "-1026,-1026")]                             # held: the neck follows in several moves
    + [(45.0, "1026,1026"), (47.0, "-"), (48.0, "abc")]   # back, heartbeat, garbage, then silence
)


def once(events):
    """A script that sends each event in the first cycle at or after its time."""
    queue = sorted(events)

    def script(t):
        lines = ""
        while queue and queue[0][0] <= t:
            lines += queue.pop(0)[1] + "\n"
        return lines

    return script


def check(bot, name):
    path = GOLDEN / f"{name}.txt"
    if os.environ.get("UPDATE_GOLDEN"):
        path.parent.mkdir(exist_ok=True)
        path.write_text("\n".join(bot.changes()) + "\n")
    assert bot.changes() == path.read_text().splitlines()


def test_golden_trace_auto(bot):
    bot.run(60, once(AUTO_EVENTS))
    # the script is only worth something if it gets everywhere
    for pin in (EYE_HOR, EYE_VER):
        assert {40, 140} <= {angle for _, angle in bot.history(pin)}
    for pin in (NECK_HOR, NECK_VER):
        assert len({angle for _, angle in bot.history(pin)}) > 10
    assert len([t for t, angle in bot.history(LID_LEFT) if angle == 90]) > 10  # blinks
    check(bot, "auto")


def test_golden_trace_hold(bot):
    bot.levels[MODE_PIN] = 0
    bot.run(13)  # one servo sweep and the start of the next
    check(bot, "hold")
