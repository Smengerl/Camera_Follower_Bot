"""The robot keeps the direction it wants to look in; pictures arrive late (#22)."""
import pytest

from behaviour import mechanics
from behaviour.brain import Brain
from camera_follower_bot.sim import kinematics


def gaze_of(pose):
    return mechanics.gaze(mechanics.head_yaw(pose["neck_hor"]), mechanics.head_pitch(pose["neck_ver"]),
                          mechanics.eye_yaw(pose["eyes_hor"]), mechanics.eye_pitch(pose["eyes_ver"]))


def watch(face, delay_ms=150, cycle_ms=20, picture_ms=40, seconds=4):
    """Gaze per cycle while a face stands at `face` and its pictures arrive `delay_ms` late."""
    brain = Brain(0, lambda low, high: high)
    gazes = [(0, (0.0, 0.0))]
    for now in range(cycle_ms, seconds * 1000 + 1, cycle_ms):
        error = None
        if now % picture_ms == 0:
            yaw, pitch = [gaze for ms, gaze in gazes if ms <= max(0, now - delay_ms)][-1]
            error = (yaw - face[0], face[1] - pitch)
        gazes.append((now, gaze_of(brain.step(now, error, True))))
    return [gaze for _, gaze in gazes]


@pytest.mark.parametrize("delay_ms", [50, 100, 150, 200, 250])
@pytest.mark.parametrize("face", [(10, 0), (30, 0), (-20, 10)])
def test_a_late_picture_is_not_counted_twice(delay_ms, face):
    gazes = watch(face, delay_ms)
    assert gazes[-1] == pytest.approx(face, abs=2)
    for axis in (0, 1):
        assert max(g[axis] * (1 if face[axis] > 0 else -1) for g in gazes) <= abs(face[axis]) + 2


@pytest.mark.parametrize("cycle_ms, picture_ms", [(100, 100), (20, 20), (20, 100), (10, 40)])
def test_any_loop_and_frame_rate_gets_there(cycle_ms, picture_ms):
    assert watch((25, -8), cycle_ms=cycle_ms, picture_ms=picture_ms)[-1] == pytest.approx((25, -8), abs=2)


def test_the_gaze_stays_on_the_face_while_the_head_turns():
    gazes = watch((35, 0))
    arrived = next(i for i, g in enumerate(gazes) if abs(g[0] - 35) <= 3)
    assert max(abs(g[0] - 35) for g in gazes[arrived:]) <= 3


@pytest.mark.parametrize("head_yaw, head_pitch", [(0, 0), (30, 15), (-45, -15)])
@pytest.mark.parametrize("eye_yaw, eye_pitch", [(0, 0), (25, 20), (-40, -30), (50, 0)])
def test_gaze_and_eyes_are_each_other_reversed_and_match_the_simulation(head_yaw, head_pitch, eye_yaw, eye_pitch):
    yaw, pitch = mechanics.gaze(head_yaw, head_pitch, eye_yaw, eye_pitch)
    assert mechanics.eyes_for(yaw, pitch, head_yaw, head_pitch) == pytest.approx((eye_yaw, eye_pitch))
    angles = (90 + eye_yaw, 90 + eye_pitch, 170, 40,
              mechanics.neck_hor_servo(head_yaw), mechanics.neck_ver_servo(head_pitch))
    assert (yaw, pitch) == pytest.approx(kinematics.gaze(angles), abs=1.0)


def test_a_slowly_moving_face_is_followed_in_small_steps():
    brain = Brain(0, lambda low, high: high)
    gazes, lags = [(0, (0.0, 0.0))], []
    face = lambda ms: 5 * max(0, ms - 1000) / 1000  # 5 degrees per second
    for now in range(20, 5001, 20):
        error = None
        if now % 40 == 0:
            yaw = [gaze for ms, gaze in gazes if ms <= max(0, now - 150)][-1][0]
            error = (yaw - face(max(0, now - 150)), 0)
        gazes.append((now, gaze_of(brain.step(now, error, True))))
        lags.append(face(now) - gazes[-1][1][0])
    assert max(abs(b[1][0] - a[1][0]) for a, b in zip(gazes, gazes[1:])) <= 3  # no jerks
    assert max(lags) <= 4
