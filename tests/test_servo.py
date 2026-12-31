"""The servos behind the simulated robot."""
from camera_follower_bot.sim.servo import DEAD_BAND, Servo, Servos


def travel(servo, target, seconds):
    servo.target = target
    path = []
    for _ in range(int(seconds / 0.02)):
        servo.step(0.02)
        path.append(servo.angle)
    return path


def test_a_move_takes_time_speeds_up_and_slows_down():
    path = travel(Servo(90, speed=300, acceleration=2000), 150, 0.6)
    steps = [b - a for a, b in zip([90] + path, path)]
    assert path[2] < 100 and abs(path[-1] - 150) <= DEAD_BAND
    assert max(steps) <= 300 * 0.02 + 1e-9 and steps[0] < steps[3]
    assert max(path) <= 150 + 1e-9  # no overshoot


def test_tiny_changes_are_ignored():
    assert travel(Servo(90, 500, 8000), 90.3, 0.2)[-1] == 90


def test_commands_apply_at_their_time_and_without_power_it_stays():
    servos = Servos({"eyes_hor": 90})
    servos.command(100, "eyes_hor", 130)
    servos.advance(100)
    assert servos.angles() == (90,)
    servos.advance(1000)
    assert servos.angles() == (130,)
    servos.command(1000, "eyes_hor", None)
    servos.servos["eyes_hor"].target = 40
    servos.advance(2000)
    assert servos.angles() == (130,)
