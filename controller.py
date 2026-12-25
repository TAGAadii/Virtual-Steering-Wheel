"""
Core input-mapping logic: steering, pedals (pinch), gear shifting (fist),
and horn (open palm). Kept free of OpenCV/drawing code so it can be
unit-tested without a camera (see tests/test_controller.py).
"""

import math
import time
import numpy as np


def _dist(p1, p2):
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


class SteeringController:
    """Maps the angle between two wrists to left/right key presses via an
    injected `output` backend (see output_backend.py) instead of talking to
    pynput directly, so it can be swapped for keyboard or joystick output.
    """

    def __init__(self, output, bindings, dead_zone_deg=12, release_zone_deg=6, soft_zone_deg=25):
        self.output = output
        self.bindings = bindings
        self.dead_zone_deg = dead_zone_deg
        self.release_zone_deg = release_zone_deg
        self.soft_zone_deg = soft_zone_deg

        self.keys_held = {bindings["left"]: False, bindings["right"]: False}
        self.pedal_keys_held = {}  # tracked separately so gear shifts can remap
        self.angle_history = []
        self.HISTORY_LEN = 1

    def _press(self, key):
        if not self.keys_held.get(key, False):
            self.output.press(key)
            self.keys_held[key] = True

    def _release(self, key):
        if self.keys_held.get(key, False):
            self.output.release(key)
            self.keys_held[key] = False

    def press_key(self, key):
        self.keys_held.setdefault(key, False)
        self._press(key)

    def release_key(self, key):
        self.keys_held.setdefault(key, False)
        self._release(key)

    def release_all(self):
        for key in list(self.keys_held.keys()):
            try:
                self.output.release(key)
            except Exception:
                pass
            self.keys_held[key] = False
        self.angle_history.clear()

    def release_steering(self):
        self._release(self.bindings["left"])
        self._release(self.bindings["right"])
        self.angle_history.clear()

    def smooth_angle(self, raw_angle: float) -> float:
        self.angle_history.append(raw_angle)
        if len(self.angle_history) > self.HISTORY_LEN:
            self.angle_history.pop(0)
        return float(np.mean(self.angle_history))

    def update(self, left_wrist, right_wrist):
        dx = right_wrist[0] - left_wrist[0]
        dy = right_wrist[1] - left_wrist[1]

        raw_angle_deg = math.degrees(math.atan2(dy, dx))
        angle = self.smooth_angle(raw_angle_deg)

        left_key, right_key = self.bindings["left"], self.bindings["right"]

        direction = "STRAIGHT"
        if angle < -self.dead_zone_deg:
            direction = "LEFT"
        elif angle > self.dead_zone_deg:
            direction = "RIGHT"
        elif self.keys_held.get(left_key) and angle > -self.release_zone_deg:
            direction = "STRAIGHT"
        elif self.keys_held.get(right_key) and angle < self.release_zone_deg:
            direction = "STRAIGHT"

        strength = 0.0
        if direction == "LEFT":
            strength = min(1.0, (abs(angle) - self.dead_zone_deg) / (self.soft_zone_deg - self.dead_zone_deg))
            self._press(left_key)
            self._release(right_key)
        elif direction == "RIGHT":
            strength = min(1.0, (abs(angle) - self.dead_zone_deg) / (self.soft_zone_deg - self.dead_zone_deg))
            self._press(right_key)
            self._release(left_key)
        else:
            self._release(left_key)
            self._release(right_key)

        return angle, direction, strength


class PinchGesture:
    """Thumb-index pinch -> held key, with hysteresis + debounce + grace frames."""

    def __init__(self, key, close_ratio=0.35, open_ratio=0.55,
                 debounce_frames=2, grace_frames=6):
        self.key = key
        self.close_ratio = close_ratio
        self.open_ratio = open_ratio
        self.debounce_frames = debounce_frames
        self.grace_frames = grace_frames

        self.active = False
        self.pending_frames = 0
        self.missing_frames = 0
        self.ratio = None

    def update(self, ratio, controller):
        if ratio is None:
            self.missing_frames += 1
            self.pending_frames = 0
            if self.missing_frames >= self.grace_frames and self.active:
                self.active = False
                controller.release_key(self.key)
            return self.active, self.ratio

        self.missing_frames = 0
        self.ratio = ratio

        desired = self.active
        if not self.active and ratio <= self.close_ratio:
            desired = True
        elif self.active and ratio >= self.open_ratio:
            desired = False

        if desired != self.active:
            self.pending_frames += 1
            if self.pending_frames >= self.debounce_frames:
                self.active = desired
                self.pending_frames = 0
                if self.active:
                    controller.press_key(self.key)
                else:
                    controller.release_key(self.key)
        else:
            self.pending_frames = 0

        return self.active, self.ratio

    def fill(self):
        if self.ratio is None:
            return 1.0 if self.active else 0.0
        span = self.open_ratio - self.close_ratio
        if span <= 0:
            return 1.0 if self.active else 0.0
        val = (self.open_ratio - self.ratio) / span
        return float(np.clip(val, 0.0, 1.0))

    def rebind(self, new_key):
        """Swap which key this gesture drives (used for gear shifting)."""
        self.key = new_key

    def reset(self, controller):
        if self.active:
            controller.release_key(self.key)
        self.active = False
        self.pending_frames = 0
        self.missing_frames = 0
        self.ratio = None


class GearShiftDetector:
    """Detects a held fist on either hand to toggle Drive <-> Reverse.

    A fist is approximated as: average distance from each fingertip
    (thumb/index/middle/ring/pinky) to the wrist, normalized by palm size,
    dropping below `ratio_threshold`. Must be held for `hold_frames`
    consecutive frames to avoid accidental shifts while braking/accelerating.
    """

    def __init__(self, ratio_threshold=0.22, hold_frames=10):
        self.ratio_threshold = ratio_threshold
        self.hold_frames = hold_frames
        self.gear = "D"  # "D" or "R"
        self._hold_counter = 0
        self._armed = True  # prevents re-triggering while fist is still held

    def fist_ratio(self, wrist, fingertips, palm_size):
        if palm_size <= 1e-6:
            return 999.0
        avg_dist = sum(_dist(wrist, tip) for tip in fingertips) / len(fingertips)
        return avg_dist / palm_size

    def update(self, ratio_or_none) -> bool:
        """Feed the current fist ratio (or None if no hand visible).
        Returns True if a gear shift just occurred this frame."""
        if ratio_or_none is None:
            self._hold_counter = 0
            self._armed = True
            return False

        is_fist = ratio_or_none <= self.ratio_threshold

        if is_fist:
            self._hold_counter += 1
        else:
            self._hold_counter = 0
            self._armed = True

        if is_fist and self._hold_counter >= self.hold_frames and self._armed:
            self.gear = "R" if self.gear == "D" else "D"
            self._armed = False  # require an open hand before shifting again
            return True

        return False


class HornDetector:
    """Open-palm gesture -> brief horn key tap (not held), debounced so one
    open-palm gesture produces one honk rather than a stream of them."""

    def __init__(self, output, key, open_ratio_threshold=0.9, cooldown_s=0.6):
        self.output = output
        self.key = key
        self.open_ratio_threshold = open_ratio_threshold
        self.cooldown_s = cooldown_s
        self._last_honk = 0.0
        self._was_open = False

    def open_ratio(self, wrist, fingertips, palm_size):
        if palm_size <= 1e-6:
            return 0.0
        avg_dist = sum(_dist(wrist, tip) for tip in fingertips) / len(fingertips)
        return avg_dist / palm_size

    def update(self, ratio_or_none):
        if ratio_or_none is None:
            self._was_open = False
            return False

        is_open = ratio_or_none >= self.open_ratio_threshold
        honked = False
        now = time.time()
        if is_open and not self._was_open and (now - self._last_honk) >= self.cooldown_s:
            self.output.tap(self.key)
            self._last_honk = now
            honked = True
        self._was_open = is_open
        return honked
