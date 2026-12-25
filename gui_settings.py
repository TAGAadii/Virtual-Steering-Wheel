"""
Optional live-settings panel (Tkinter), run in a background thread so it
doesn't block the OpenCV camera loop. Slider changes mutate the shared
`cfg` dict in place; the main loop reads updated values on each frame.

Launch with `--gui`. Requires a Tk-capable environment (most desktop Python
installs include this; on some minimal Linux setups you may need to
`apt install python3-tk`).
"""

import threading


def launch_settings_panel(cfg: dict):
    """Starts the Tk settings window in a daemon thread and returns immediately."""
    thread = threading.Thread(target=_run, args=(cfg,), daemon=True)
    thread.start()
    return thread


def _run(cfg: dict):
    try:
        import tkinter as tk
    except ImportError:
        print("[WARN] Tkinter not available — skipping GUI settings panel "
              "(install python3-tk to enable it).")
        return

    root = tk.Tk()
    root.title("Virtual Steering Wheel — Live Settings")
    root.geometry("360x420")

    sliders = [
        ("dead_zone_deg", "Dead zone (deg)", 1, 45),
        ("release_zone_deg", "Release zone (deg)", 1, 30),
        ("soft_zone_deg", "Soft zone (deg)", 10, 60),
        ("pinch_close_ratio", "Pinch close ratio", 0.05, 0.9),
        ("pinch_open_ratio", "Pinch open ratio", 0.05, 0.95),
        ("fist_ratio_threshold", "Fist ratio threshold", 0.05, 0.6),
        ("horn_open_palm_ratio", "Horn open-palm ratio", 0.3, 1.5),
    ]

    def make_callback(key):
        def _cb(val):
            cfg[key] = float(val)
        return _cb

    for key, label, lo, hi in sliders:
        frame = tk.Frame(root)
        frame.pack(fill="x", padx=10, pady=6)
        tk.Label(frame, text=label).pack(anchor="w")
        is_float_range = (hi - lo) < 2
        scale = tk.Scale(
            frame, from_=lo, to=hi,
            orient="horizontal",
            resolution=0.01 if is_float_range else 0.5,
            command=make_callback(key),
        )
        scale.set(cfg.get(key, lo))
        scale.pack(fill="x")

    tk.Label(root, text="Changes apply live to the running session.",
              fg="#555").pack(pady=10)

    root.mainloop()
