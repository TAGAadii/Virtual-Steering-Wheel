"""
Unit tests for the pure-logic pieces of the app (no camera/OpenCV needed).
Run with: pytest tests/
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from controller import SteeringController, PinchGesture, GearShiftDetector, HornDetector


class FakeOutput:
    """Records press/release/tap calls instead of touching real keyboard/joystick."""

    def __init__(self):
        self.pressed = set()
        self.events = []

    def press(self, key):
        self.pressed.add(key)
        self.events.append(("press", key))

    def release(self, key):
        self.pressed.discard(key)
        self.events.append(("release", key))

    def tap(self, key):
        self.events.append(("tap", key))


def make_controller(**overrides):
    out = FakeOutput()
    bindings = {"left": "LEFT", "right": "RIGHT"}
    kwargs = dict(dead_zone_deg=12, release_zone_deg=6, soft_zone_deg=25)
    kwargs.update(overrides)
    return SteeringController(out, bindings, **kwargs), out


def test_straight_when_within_dead_zone():
    ctrl, out = make_controller()
    # near-zero angle: left/right wrists roughly level
    angle, direction, strength = ctrl.update((0.0, 0.5), (1.0, 0.5))
    assert direction == "STRAIGHT"
    assert "LEFT" not in out.pressed and "RIGHT" not in out.pressed


def test_hard_left_presses_left_key():
    ctrl, out = make_controller()
    # right wrist above left wrist -> negative angle -> LEFT (matches original steeringwheel.py convention)
    angle, direction, strength = ctrl.update((0.0, 1.0), (1.0, 0.0))
    assert direction == "LEFT"
    assert "LEFT" in out.pressed
    assert "RIGHT" not in out.pressed
    assert strength > 0


def test_hard_right_presses_right_key():
    ctrl, out = make_controller()
    angle, direction, strength = ctrl.update((0.0, 0.0), (1.0, 1.0))
    assert direction == "RIGHT"
    assert "RIGHT" in out.pressed
    assert "LEFT" not in out.pressed


def test_release_all_clears_state():
    ctrl, out = make_controller()
    ctrl.update((0.0, 1.0), (1.0, 0.0))
    assert len(out.pressed) > 0
    ctrl.release_all()
    assert len(out.pressed) == 0


def test_pinch_gesture_hysteresis_and_debounce():
    out = FakeOutput()
    bindings = {"left": "LEFT", "right": "RIGHT"}
    ctrl = SteeringController(out, bindings)
    gesture = PinchGesture("UP", close_ratio=0.35, open_ratio=0.55, debounce_frames=2, grace_frames=6)

    # Not yet closed enough
    active, _ = gesture.update(0.5, ctrl)
    assert active is False

    # Closed, but needs debounce_frames consecutive frames
    active, _ = gesture.update(0.2, ctrl)
    assert active is False  # 1st frame below threshold
    active, _ = gesture.update(0.2, ctrl)
    assert active is True  # 2nd consecutive frame -> triggers
    assert "UP" in out.pressed

    # Ratio in the hysteresis gap should NOT release
    active, _ = gesture.update(0.45, ctrl)
    assert active is True

    # Fully open -> releases after debounce
    gesture.update(0.6, ctrl)
    active, _ = gesture.update(0.6, ctrl)
    assert active is False
    assert "UP" not in out.pressed


def test_pinch_gesture_grace_frames_release_on_missing_hand():
    out = FakeOutput()
    bindings = {"left": "LEFT", "right": "RIGHT"}
    ctrl = SteeringController(out, bindings)
    gesture = PinchGesture("DOWN", grace_frames=3, debounce_frames=1)

    gesture.update(0.1, ctrl)  # closes immediately (debounce=1)
    assert gesture.active is True

    gesture.update(None, ctrl)
    gesture.update(None, ctrl)
    assert gesture.active is True  # not yet past grace_frames
    gesture.update(None, ctrl)
    assert gesture.active is False
    assert "DOWN" not in out.pressed


def test_gear_shift_toggles_after_hold_and_requires_reopen():
    detector = GearShiftDetector(ratio_threshold=0.22, hold_frames=3)
    assert detector.gear == "D"

    # Fist ratio below threshold for hold_frames -> shifts to R
    shifted = False
    for _ in range(3):
        shifted = detector.update(0.1) or shifted
    assert shifted is True
    assert detector.gear == "R"

    # Still holding fist: should not shift again (armed=False)
    shifted_again = detector.update(0.1)
    assert shifted_again is False
    assert detector.gear == "R"

    # Open the hand, then fist again -> should shift back to D
    detector.update(0.9)  # open hand resets arming
    shifted_back = False
    for _ in range(3):
        shifted_back = detector.update(0.1) or shifted_back
    assert shifted_back is True
    assert detector.gear == "D"


def test_horn_detector_taps_once_per_open_palm_with_cooldown():
    out = FakeOutput()
    detector = HornDetector(out, "H", open_ratio_threshold=0.9, cooldown_s=100)  # huge cooldown for test control

    honked = detector.update(0.5)
    assert honked is False

    honked = detector.update(0.95)  # transitions closed -> open
    assert honked is True
    assert ("tap", "H") in out.events

    # Still open on next frame -> should not honk again
    honked_again = detector.update(0.95)
    assert honked_again is False
