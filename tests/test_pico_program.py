"""Behaviour of the Pico program, run on the host through pico_harness."""
import pytest

from pico_harness import ENABLE_PIN, EYE_HOR, EYE_VER, MODE_PIN
from rpi_pico_code import protocol


def test_eye_servos_get_a_signal_with_a_centered_face(bot):
    bot.run(3)
    assert bot.history(EYE_HOR) and bot.history(EYE_VER)


def test_eye_servos_stay_off_while_disabled_and_start_once_enabled(bot):
    bot.levels[ENABLE_PIN] = 0
    bot.run(3)
    assert not bot.history(EYE_HOR) and not bot.history(EYE_VER)

    bot.levels[ENABLE_PIN] = 1
    bot.now = 0
    bot.run(3)
    assert bot.history(EYE_HOR) and bot.history(EYE_VER)


def status_lines(bot):
    return [protocol.decode_status(line) for line in bot.lines() if line.startswith("S:")]


@pytest.mark.parametrize("mode_level, enable_level, state", [
    (1, 1, "tracking"),
    (1, 0, "off"),
    (0, 1, "hold"),
])
def test_status_is_reported_in_every_mode(bot, mode_level, enable_level, state):
    bot.levels[MODE_PIN], bot.levels[ENABLE_PIN] = mode_level, enable_level
    bot.run(30, lambda t: "D0,0\n")
    lines = status_lines(bot)
    assert len(lines) >= 2 and all(line[0] == state for line in lines)
    assert lines[-1][1][0] == 90  # eyes horizontal


def test_an_unfinished_line_does_not_stall_the_loop(bot):
    cycles = []
    bot.stdin += b"D12,"
    bot.run(3, cycles.append)
    assert cycles[-1] > 2.5


def test_after_the_servo_sweep_the_eyes_start_from_the_middle(bot):
    # a face in the centre keeps the eyes where they are
    stages = []  # eyes deflected -> HOLD for one sweep -> AUTO again

    def script(t):
        if not stages:
            if bot.angle(EYE_HOR) != 90:
                stages.append(bot.angle(EYE_HOR))
                bot.levels[MODE_PIN] = 0
                return None
            return "D-1026,0\n"
        bot.levels[MODE_PIN] = 1
        return "D0,0\n"

    bot.run(20, script)
    assert stages == [120] and bot.angle(EYE_HOR) == 90
