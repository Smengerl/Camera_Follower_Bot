"""Servo limits and pulses, against the fake PWM of the harness."""
import importlib


def test_servos_stay_within_their_limits(bot):
    hw = importlib.import_module("hardware").Hardware()
    hw.write({"neck_hor": 500, "lid_right": -5, "eyes_ver": 0})
    assert hw.angles() == (90, 75, 90, 10, 170, 90)
    assert bot.angle(13) == 170 and bot.angle(14) == 10 and bot.angle(11) == 75


def test_pulse_width(bot):
    hw = importlib.import_module("hardware").Hardware()
    hw.write({"eyes_hor": 90})
    assert bot.pulse[10] == 1472000  # ns: middle of 544..2400 us


def test_relax_stops_all_six_signals(bot):
    importlib.import_module("hardware").Hardware().relax()
    assert bot.relaxed == {10, 11, 12, 13, 14, 15}
