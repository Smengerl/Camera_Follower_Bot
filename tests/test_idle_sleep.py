"""The robot's own life: looking around, falling asleep, waking up. Whole Pico program, host scripted."""
import pytest

from pico_harness import (ENABLE_PIN, EYE_HOR, EYE_VER, LID_LEFT, LID_RIGHT, MODE_PIN, NECK_HOR, NECK_VER,
                          SERVO_PINS)

HEARTBEAT, FACE, NOTHING = "-\n", "D0,0\n", None


def host(*phases):
    """host((5, HEARTBEAT), (20, NOTHING)): heartbeats until 5 s, silence until 20 s, then silence."""
    def script(t):
        return next((line for until, line in phases if t < until), None)
    return script


def then(line_at, script):
    """`script`, plus one line sent in the first cycle at or after `line_at[0]`."""
    at, line = line_at
    sent = []

    def combined(t):
        text = script(t) or ""
        if t >= at and not sent:
            sent.append(t)
            text += line
        return text

    return combined


def pulses_between(bot, start, end):
    return [(ms, pin) for ms, pin, _ in bot.writes if start * 1000 <= ms < end * 1000]


def test_without_a_computer_it_looks_around_and_sleeps_after_five_minutes(bot):
    bot.run(310)
    assert bot.state_at(60) == "idle"
    assert len({angle for t, angle in bot.history(EYE_HOR) if t < 60}) > 5  # it looks around
    assert len({angle for t, angle in bot.history(NECK_HOR) if t < 60}) > 5  # and the head follows
    assert 300 <= bot.first("falling_asleep") <= 301
    assert bot.first("sleep") <= 303
    assert not pulses_between(bot, 303, 310)
    assert len(bot.acks) == 1 and bot.acks[0][0] >= 310  # only the one at the end of the run


def test_no_face_for_three_seconds_means_looking_around(bot):
    bot.run(30, host((5, FACE), (30, HEARTBEAT)))
    assert bot.state_at(7) == "tracking"
    assert 7.8 <= bot.first("idle", after=5) <= 8.4
    assert len({angle for t, angle in bot.history(EYE_HOR) if t > 9}) > 3


def test_connected_without_a_face_it_stays_awake(bot):
    bot.run(400, host((400, HEARTBEAT)))
    assert bot.first("falling_asleep") is None and bot.state_at(399) == "idle"


def test_a_lost_connection_puts_it_to_sleep_and_relaxes(bot):
    seen = {}
    bot.run(20, lambda t: seen.update({int(t): set(bot.relaxed)}) or (HEARTBEAT if t < 5 else None))
    assert 7.8 <= bot.first("falling_asleep") <= 8.4
    assert bot.first("sleep") - bot.first("falling_asleep") <= 2
    assert seen[4] == set() and seen[12] == SERVO_PINS


def test_falling_asleep_closes_the_lids_and_lowers_the_head_gradually(bot):
    bot.run(20, host((5, HEARTBEAT)))
    start, end = bot.first("falling_asleep"), bot.first("sleep")
    lids = [angle for t, angle in bot.history(LID_LEFT) if start <= t <= end]
    head = [angle for t, angle in bot.history(NECK_VER) if start <= t <= end]
    assert lids == sorted(lids, reverse=True) and len(set(lids)) > 5 and lids[-1] == 90
    assert head == sorted(head, reverse=True) and len(set(head)) > 5 and head[-1] < 80


def test_goodbye_puts_it_to_sleep_and_is_acknowledged_once_relaxed(bot):
    bot.run(20, then((5, "RELAX\n"), host((5, HEARTBEAT))))
    assert 5 <= bot.first("falling_asleep") <= 5.3  # at once, not after the timeout
    assert bot.acks[0][0] <= 7.5 and bot.acks[0][1] == SERVO_PINS
    assert bot.states[-1][0] > 19  # the program keeps running


def test_goodbye_while_asleep_is_acknowledged_at_once(bot):
    script = then((15, "RELAX\n"), then((5, "RELAX\n"), host((5, HEARTBEAT))))
    bot.run(20, script)
    assert 15 <= bot.acks[1][0] <= 15.7
    assert bot.first("waking", after=10) is None


def test_an_invalid_line_does_not_wake(bot):
    bot.run(20, then((12, "abc\n"), host((5, HEARTBEAT))))
    assert bot.first("waking") is None and bot.state_at(19) == "sleep"


@pytest.mark.parametrize("line", [HEARTBEAT, FACE])
@pytest.mark.parametrize("at", [8.6, 14.0], ids=["while falling asleep", "asleep"])
def test_a_line_wakes_it_with_all_servos_in_the_same_cycle(bot, line, at):
    bot.run(20, host((5, HEARTBEAT), (at, NOTHING), (20, line)))
    woke = bot.first("waking")
    assert at <= woke <= at + 0.7
    assert {pin for ms, pin in pulses_between(bot, woke, woke + 0.01)} == SERVO_PINS
    assert len(bot.acks) == 1  # nothing acknowledged but the end of the run
    assert bot.state_at(19) == ("tracking" if line == FACE else "idle")


def test_waking_opens_the_lids_gradually(bot):
    bot.run(20, host((5, HEARTBEAT), (14, NOTHING), (20, HEARTBEAT)))
    woke = bot.first("waking")
    lids = [angle for t, angle in bot.history(LID_LEFT) if woke <= t < woke + 0.9]
    assert lids[0] == 90 and lids == sorted(lids) and len(set(lids)) > 5


def test_switched_off_a_lost_connection_relaxes_without_moving(bot):
    def script(t):
        bot.levels[ENABLE_PIN] = 0 if t >= 3 else 1
        return HEARTBEAT if t < 5 else None

    seen = {}
    bot.on_sleep = lambda: seen.update({bot.now // 1000: set(bot.relaxed)})
    bot.run(20, script)
    assert not pulses_between(bot, 3.2, 20)
    assert seen[4] == set() and seen[12] == SERVO_PINS


def test_switching_on_without_a_computer_starts_over(bot):
    def script(t):
        bot.levels[ENABLE_PIN] = 0 if 3 <= t < 15 else 1
        return HEARTBEAT if t < 5 else None

    bot.run(30, script)
    assert bot.state_at(20) == "idle" and pulses_between(bot, 16, 20)


def test_in_hold_a_lost_connection_stops_the_sweep_until_it_returns(bot):
    bot.levels[MODE_PIN] = 0
    bot.run(40, host((5, HEARTBEAT), (25, NOTHING), (40, HEARTBEAT)))
    assert not pulses_between(bot, 9, 25)
    assert pulses_between(bot, 26, 40)


def test_in_hold_without_a_computer_the_sweep_runs_on(bot):
    bot.levels[MODE_PIN] = 0
    bot.run(330)  # longer than the time after which it would fall asleep
    for pin, low, high in [(EYE_HOR, 40, 140), (EYE_VER, 40, 140), (LID_LEFT, 90, 170), (LID_RIGHT, 10, 90),
                           (NECK_HOR, 10, 170), (NECK_VER, 40, 140)]:
        assert {low, high} <= {angle for t, angle in bot.history(pin) if t > 310}, pin


def test_after_the_servo_sweep_the_neck_returns_at_its_speed(bot):
    def script(t):
        bot.levels[MODE_PIN] = 0 if t < 1.5 else 1  # stops while the neck is at its upper limit
        return FACE

    bot.run(8, script)
    necks = [angle for t, angle in bot.history(NECK_HOR)]
    back = necks[len(necks) - 1 - necks[::-1].index(170):]  # from the last sweep position on
    assert back[-1] == 90
    assert max(abs(b - a) for a, b in zip(back, back[1:])) <= 7  # 60 degrees per second, no jump


def test_a_goodbye_that_is_overtaken_by_a_new_connection_is_not_acknowledged_later(bot):
    bot.run(20, then((5, "RELAX\n"), host((5, HEARTBEAT), (5.4, NOTHING), (10, HEARTBEAT))))
    assert bot.first("waking") is not None and bot.first("sleep", after=12) is not None
    assert len(bot.acks) == 1 and bot.acks[0][0] >= 20
