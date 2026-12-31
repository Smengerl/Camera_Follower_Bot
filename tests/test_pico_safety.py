"""What the golden trace cannot see: relaxing, the switches, RELAX, errors and Ctrl-C."""
import pytest

from pico_harness import ENABLE_PIN, EYE_HOR, MODE_PIN, SERVO_PINS

AUTO, HOLD, OFF = (1, 1), (0, 1), (1, 0)  # (mode pin, enable pin)


def switch(bot, levels):
    bot.levels[MODE_PIN], bot.levels[ENABLE_PIN] = levels


@pytest.mark.parametrize("levels", [AUTO, HOLD, OFF], ids=["auto", "hold", "off"])
def test_relax_command_relaxes_all_servos_then_acknowledges(bot, levels):
    switch(bot, levels)
    sent = []

    def script(t):
        if t > 2 and not sent:
            sent.append(t)
            return "RELAX\n"

    bot.run(60, script)
    at, relaxed = bot.acks[0]
    assert relaxed == SERVO_PINS and at - sent[0] < 3  # the host waits three seconds


def test_nothing_is_relaxed_while_a_computer_is_there(bot):
    seen = set()
    bot.run(10, lambda t: seen.update(bot.relaxed) or "-\n")
    assert not seen


def test_no_pulse_at_all_while_switched_off(bot):
    switch(bot, OFF)
    bot.run(10, lambda t: "D-2000,2000\n")
    assert bot.writes == []


def test_switching_off_stops_moving_but_keeps_the_servos_energized(bot):
    seen = set()

    def script(t):
        if t >= 3:
            switch(bot, OFF)
        seen.update(bot.relaxed)
        return "D-200,0\n"

    bot.run(8, script)
    assert bot.history(EYE_HOR) and max(ms for ms, _, _ in bot.writes) < 3200
    assert not seen


def test_error_in_the_loop_relaxes_and_acknowledges(bot):
    def script(t):
        if t > 2:
            raise RuntimeError("boom")

    assert bot.run(60, script, expect_errors=True)
    assert bot.errors
    assert bot.relaxed_at_ack == SERVO_PINS


def test_ctrl_c_relaxes_and_is_passed_on(bot):
    def script(t):
        if t > 2:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        bot.run(60, script)
    assert bot.relaxed_at_ack == SERVO_PINS
