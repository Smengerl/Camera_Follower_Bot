"""Behaviour of the Pico program, run on the host through pico_harness."""
import pytest

from pico_harness import ENABLE_PIN, EYE_HOR, EYE_VER, LID_LEFT, MODE_PIN, NECK_HOR, NECK_VER, SERVO_PINS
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


def neck_angles(bot, seconds, eye_hor_at):
    """Jump the horizontal eye between 90 and 120 degrees and record the neck angle each cycle."""
    seen = []

    def script(t):
        eye = bot.angle(EYE_HOR)
        seen.append((t, bot.angle(NECK_HOR)))
        if eye == eye_hor_at(t):
            return "0,0\n"
        return "-1026,0\n" if eye_hor_at(t) > eye else "1026,0\n"  # 30 degrees in one step

    bot.run(seconds, script)
    return seen


def moved_at(seen):
    return next(t for t, angle in seen if angle != 90)


def test_neck_starts_after_the_delay(bot):
    seen = neck_angles(bot, 4, lambda t: 120 if t >= 1.0 else 90)
    assert 2.2 <= moved_at(seen) <= 2.8


def test_neck_delay_restarts_after_a_short_deflection(bot):
    # deflected 1.0-1.5 s (too short), centered, deflected again from 3.0 s
    seen = neck_angles(bot, 6, lambda t: 120 if 1.0 <= t < 1.5 or t >= 3.0 else 90)
    assert 4.2 <= moved_at(seen) <= 4.8


@pytest.mark.parametrize("neck, eye, target", [
    (90, 90, 90),     # centered
    (90, 120, 108),   # head takes 60 % of the gaze direction
    (108, 102, 108),  # same gaze after the head has moved: same target
    (90, 60, 72),     # other side
])
@pytest.mark.parametrize("axis", ["hor", "ver"])
def test_neck_target_is_a_share_of_the_gaze_direction(bot, axis, neck, eye, target):
    controller = bot.program.ServoController()
    getattr(controller, f"servo_neck_{axis}").write(neck)
    getattr(controller, f"servo_eyes_{axis}").write(eye)
    controller.neck_target()
    assert getattr(controller, f"neck_{axis}_target") == target


def follow_face(bot, axis, ratio):
    """Closed loop with the camera in the eyeball: view = neck * ratio + eye. 10 px per degree."""
    steps = [(2, 90), (22, 125), (42, 150), (62, 100), (82, 90)]  # (until second, face direction)
    neck_pin, eye_pin = (NECK_HOR, EYE_HOR) if axis == "hor" else (NECK_VER, EYE_VER)
    seen = []

    def script(t):
        neck, eye = bot.angle(neck_pin), bot.angle(eye_pin)
        face = next((f for until, f in steps if t < until), 90)
        if axis == "ver":
            face = 90 + (face - 90) * 0.6
        offset = int((90 + ratio * (neck - 90) + (eye - 90) - face) * 10)
        seen.append((t, neck))
        return f"{offset},0\n" if axis == "hor" else f"0,{-offset}\n"

    bot.run(82, script)
    return {end: [neck for t, neck in seen if end - 6 <= t < end] for end in (22, 42, 62, 82)}


@pytest.mark.parametrize("ratio", [0.6, 1.0, 1.6])
@pytest.mark.parametrize("axis", ["hor", "ver"])
def test_neck_settles_without_swinging(bot, axis, ratio):
    for end, necks in follow_face(bot, axis, ratio).items():
        assert max(necks) - min(necks) <= 5, f"swinging before {end} s: {necks}"


def test_head_follows_the_face_partially(bot):
    final = {end: necks[-1] for end, necks in follow_face(bot, "hor", 1.0).items()}
    assert 100 <= final[22] <= 120   # face at 125
    assert 117 <= final[42] <= 137   # face at 150
    assert 88 <= final[62] <= 108    # face at 100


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
    seen = neck_angles(bot, start + 4, lambda t: 120 if t >= start else 90)
    assert start + 1.2 <= moved_at(seen) <= start + 1.8


def test_tick_wraparound_during_a_cycle_does_not_stall_the_loop(bot):
    bot.wrap_ticks(2 ** 14)
    bot.now = 2 ** 14 - 600  # the counter wraps while the first cycle is blinking
    cycles = []
    bot.run(30, cycles.append)
    assert cycles[-1] > 29 and max(b - a for a, b in zip(cycles, cycles[1:])) < 1


def status_lines(bot):
    return [protocol.decode_status(line) for line in bot.lines() if line.startswith("S:")]


@pytest.mark.parametrize("mode_level, enable_level, state", [
    (1, 1, "tracking"),
    (1, 0, "off"),
    (0, 1, "hold"),
])
def test_status_is_reported_in_every_mode(bot, mode_level, enable_level, state):
    bot.levels[MODE_PIN], bot.levels[ENABLE_PIN] = mode_level, enable_level
    bot.run(30)
    lines = status_lines(bot)
    assert len(lines) >= 2 and all(line[0] == state for line in lines)
    assert lines[-1][1][0] == 90  # eyes horizontal


def test_an_unfinished_line_does_not_stall_the_loop(bot):
    cycles = []
    bot.stdin += b"12,"
    bot.run(3, cycles.append)
    assert cycles[-1] > 2.5
