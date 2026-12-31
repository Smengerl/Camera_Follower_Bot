"""The tick counter wraps around on MicroPython; the app must hide that from the behaviour."""
import pytest

from pico_harness import EYE_HOR, LID_LEFT, NECK_HOR


def test_loop_survives_tick_counter_wraparound(bot):
    bot.wrap_ticks(2 ** 14)  # wraps every 16 s instead of days
    cycles = []
    bot.run(120, cycles.append)
    blinks = [t for t, angle in bot.history(LID_LEFT) if angle == 90]  # only a blink closes the lid
    assert cycles[-1] > 119 and max(b - a for a, b in zip(cycles, cycles[1:])) < 1, "loop stalled"
    assert blinks[-1] > 114 and max(b - a for a, b in zip(blinks, blinks[1:])) < 6, "blinking stopped"


@pytest.mark.parametrize("start", [14.0, 15.0, 15.5, 16.0])  # around the wrap at 16.384 s
def test_neck_delay_across_tick_counter_wraparound(bot, start):
    bot.wrap_ticks(2 ** 14)
    moved = []

    def script(t):
        if bot.angle(NECK_HOR) != 90:
            moved.append(t)
        if t >= start and bot.angle(EYE_HOR) < 119:
            return "D-1026,0\n"  # turns the eyes by 30 degrees within a tenth of a second
        return "D0,0\n"  # a face in the centre, so it does not look around

    bot.run(start + 4, script)
    assert start + 1.2 <= moved[0] <= start + 1.8


def test_tick_wraparound_during_a_cycle_does_not_stall_the_loop(bot):
    bot.wrap_ticks(2 ** 14)
    bot.now = 2 ** 14 - 600  # the counter wraps while the first cycle is blinking
    cycles = []
    bot.run(30, cycles.append)
    assert cycles[-1] > 29 and max(b - a for a, b in zip(cycles, cycles[1:])) < 1
