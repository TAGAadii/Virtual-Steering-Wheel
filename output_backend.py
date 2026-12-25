"""
Output backends. The rest of the app only calls press(key)/release(key)/tap(key)
on whatever backend is selected, so keyboard and joystick output are interchangeable.

- KeyboardOutput: emulates key presses via pynput (works everywhere, digital
  left/right steering — the original behaviour of this project).
- JoystickOutput: drives a virtual joystick axis for analog steering, which
  feels much better in real racing games. Requires a platform-specific virtual
  joystick driver:
    * Windows: vJoy + pyvjoy  (`pip install pyvjoy`, install vJoy driver separately)
    * Linux:   uinput          (`pip install python-uinput`, run with permissions
                                 to access /dev/uinput, or add a udev rule)
  JoystickOutput degrades gracefully (prints a warning and no-ops) if the
  required library isn't installed, so the app still runs for development/testing.
"""

import platform
import time


class KeyboardOutput:
    """Emulates keyboard key presses/releases via pynput."""

    def __init__(self):
        from pynput.keyboard import Controller
        self._kb = Controller()

    def press(self, key):
        self._kb.press(key)

    def release(self, key):
        self._kb.release(key)

    def tap(self, key, hold_s=0.05):
        self._kb.press(key)
        time.sleep(hold_s)
        self._kb.release(key)


class JoystickOutput:
    """Virtual joystick output for analog steering + pedals.

    NOTE: press()/release() are kept for API compatibility with keyboard-style
    calls (accelerator/brake/horn), mapped to a digital 0/1 axis or button.
    For true analog steering, call `set_steering_axis(value)` directly
    (value in [-1.0, 1.0]) instead of press()/release() with left/right keys.
    """

    AXIS_LEFT_FULL = -1.0
    AXIS_RIGHT_FULL = 1.0

    def __init__(self, left_key=None, right_key=None):
        self.left_key = left_key
        self.right_key = right_key
        self._backend = None
        self._axis_value = 0.0

        system = platform.system()
        try:
            if system == "Windows":
                import pyvjoy
                self._backend = pyvjoy.VJoyDevice(1)
                self._mode = "vjoy"
            else:
                import uinput
                self._events = (uinput.ABS_X + (-32768, 32767, 0, 0),
                                 uinput.BTN_0, uinput.BTN_1, uinput.BTN_2)
                self._backend = uinput.Device(self._events)
                self._mode = "uinput"
        except ImportError:
            print("[WARN] Joystick backend library not found — "
                  "falling back to no-op joystick output. "
                  "Install pyvjoy (Windows) or python-uinput (Linux) for real output.")
            self._mode = "noop"

    def set_steering_axis(self, value: float):
        """value in [-1.0 (full left), 1.0 (full right)]"""
        value = max(-1.0, min(1.0, value))
        self._axis_value = value
        if self._mode == "vjoy":
            # vJoy X axis range is 0x1..0x8000
            scaled = int((value + 1.0) / 2.0 * 0x7FFE) + 1
            self._backend.set_axis(0x30, scaled)  # HID_USAGE_X
        elif self._mode == "uinput":
            scaled = int(value * 32767)
            self._backend.emit(uinput.ABS_X, scaled, syn=True)  # noqa: F821
        # noop mode: nothing to do

    def press(self, key):
        # Digital fallback: interpret left/right key presses as full-deflection axis
        if key == self.left_key:
            self.set_steering_axis(self.AXIS_LEFT_FULL)
        elif key == self.right_key:
            self.set_steering_axis(self.AXIS_RIGHT_FULL)
        # Accelerator/brake/horn -> buttons, best-effort only in noop-safe way
        elif self._mode == "vjoy":
            self._backend.set_button(1, 1)
        elif self._mode == "uinput":
            self._backend.emit(uinput.BTN_0, 1, syn=True)  # noqa: F821

    def release(self, key):
        if key in (self.left_key, self.right_key):
            self.set_steering_axis(0.0)
        elif self._mode == "vjoy":
            self._backend.set_button(1, 0)
        elif self._mode == "uinput":
            self._backend.emit(uinput.BTN_0, 0, syn=True)  # noqa: F821

    def tap(self, key, hold_s=0.05):
        self.press(key)
        time.sleep(hold_s)
        self.release(key)


def build_output(backend_name: str, bindings: dict):
    if backend_name == "joystick":
        return JoystickOutput(left_key=bindings.get("left"), right_key=bindings.get("right"))
    return KeyboardOutput()
