"""
Configuration handling for Virtual Steering Wheel.

Supports JSON config out of the box (stdlib only). If PyYAML is installed,
.yaml/.yml config files are also accepted.
"""

import json
import os
from pynput.keyboard import Key

# --- Default configuration -------------------------------------------------

DEFAULT_CONFIG = {
    "camera_index": 0,
    "flip_camera": True,
    "show_angle": True,

    "min_detection_confidence": 0.7,
    "min_tracking_confidence": 0.5,

    "dead_zone_deg": 12,
    "release_zone_deg": 6,
    "soft_zone_deg": 25,
    "grace_frames": 8,

    "pinch_close_ratio": 0.35,
    "pinch_open_ratio": 0.55,
    "pinch_debounce": 2,
    "pinch_grace_frames": 6,

    # Gear shifting (fist gesture toggles Drive/Reverse)
    "gear_shift_enabled": True,
    "fist_ratio_threshold": 0.22,   # avg fingertip-to-wrist / palm size below => fist
    "fist_hold_frames": 10,         # frames fist must be held to trigger a shift

    # Horn / turn signals
    "horn_enabled": True,
    "horn_open_palm_ratio": 0.9,    # avg fingertip distance / palm size above => open palm

    # Output backend: "keyboard" or "joystick"
    "output_backend": "keyboard",

    # Key bindings (string names, mapped to pynput Key / chars at load time)
    "key_bindings": {
        "left": "left",
        "right": "right",
        "accelerate": "up",
        "brake": "down",
        "reverse": "down",   # used instead of "brake" while in Reverse gear
        "horn": "h",
    },

    # Recording
    "record_session": False,
    "record_path": "session_log.csv",
}

# String -> pynput Key special keys
_SPECIAL_KEYS = {
    "left": Key.left, "right": Key.right, "up": Key.up, "down": Key.down,
    "space": Key.space, "enter": Key.enter, "esc": Key.esc, "tab": Key.tab,
    "shift": Key.shift, "ctrl": Key.ctrl, "alt": Key.alt,
}


def resolve_key(name: str):
    """Convert a string key name from config into a pynput Key or char."""
    name = str(name).lower()
    if name in _SPECIAL_KEYS:
        return _SPECIAL_KEYS[name]
    if len(name) == 1:
        return name  # plain character key, pynput accepts raw chars
    raise ValueError(f"Unknown key name in config: {name!r}")


def _deep_merge(base: dict, override: dict) -> dict:
    result = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def load_config(path: str | None) -> dict:
    """Load config from a JSON or YAML file and merge over defaults.
    Returns the default config unchanged if path is None or missing.
    """
    cfg = dict(DEFAULT_CONFIG)
    if not path:
        return cfg
    if not os.path.exists(path):
        print(f"[WARN] Config file not found: {path} — using defaults.")
        return cfg

    ext = os.path.splitext(path)[1].lower()
    with open(path, "r") as f:
        if ext in (".yaml", ".yml"):
            try:
                import yaml  # optional dependency
            except ImportError as e:
                raise RuntimeError(
                    "PyYAML is required to load .yaml config files. "
                    "Install it with `pip install pyyaml`."
                ) from e
            user_cfg = yaml.safe_load(f) or {}
        else:
            user_cfg = json.load(f)

    return _deep_merge(cfg, user_cfg)


def save_config(cfg: dict, path: str) -> None:
    """Save config as JSON (YAML output not required for round-tripping)."""
    with open(path, "w") as f:
        json.dump(cfg, f, indent=2)


def resolved_bindings(cfg: dict) -> dict:
    """Return key_bindings with names converted to pynput-ready key objects."""
    return {action: resolve_key(name) for action, name in cfg["key_bindings"].items()}
