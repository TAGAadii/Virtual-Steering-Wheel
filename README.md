# 🚗 Virtual Steering Wheel

A computer vision project that uses **MediaPipe** and **OpenCV** to simulate a virtual steering wheel using hand tracking through a webcam — no physical wheel needed.

## ✨ Features

- 🖐️ Real-time two-hand tracking
- 🎮 Steering via the angle between both wrists
- 👌 Accelerator / brake via pinch gestures (thumb + index)
- ✊ **Gear shifting** — hold a fist with either hand to toggle Drive/Reverse
- 🖐️ **Horn** — flash an open palm to honk
- ⚙️ **Configurable key bindings** (arrows, WASD, or anything else) via JSON/YAML
- 🎯 **Calibration mode** — set your own neutral position and dead zone interactively
- 📷 **Multi-camera support** — auto-detect or pick a camera interactively
- 🕹️ **Joystick output backend** — analog steering for real racing sims (vJoy/uinput), in addition to keyboard emulation
- 📼 **Session recording & replay** — log a drive to CSV and play it back later
- 🖥️ **Live settings panel** (Tkinter) — tune thresholds while the app runs
- 🪶 **Headless mode** — run without the preview window on low-end machines
- ✅ Unit tests for the gesture/steering logic (no camera required)

## 🛠️ Tech Stack

- Python
- MediaPipe
- OpenCV
- NumPy
- pynput (keyboard emulation)
- optional: PyYAML, pytest, pyvjoy / python-uinput



Create a virtual environment:

```bash
python -m venv .venv
```

### Windows
```bash
.venv\Scripts\activate
```

Install the required packages:

```bash
pip install -r requirements.txt
```

Optional extras:

```bash
pip install pyyaml     # to use .yaml config files instead of .json
pip install pytest     # to run the unit tests
pip install pyvjoy     # Windows-only, for analog joystick output (also needs the vJoy driver)
pip install python-uinput  # Linux-only, for analog joystick output
```

## ▶️ Run

Basic run (same as before, defaults to arrow-key output):

```bash
python app.py
```

With the new options:

```bash
# Use a custom key-binding / threshold config (see config.wasd.json for an example)
python app.py --config config.wasd.json

# Calibrate your own neutral position and dead zone before starting
python app.py --calibrate

# Choose a camera interactively (useful if you have more than one)
python app.py --camera-select
# ...or pick one directly
python app.py --camera 1

# Run without the preview window (lighter on low-end machines)
python app.py --headless

# Open the live Tkinter settings panel alongside the camera window
python app.py --gui

# Record a session to CSV
python app.py --record

# Replay a previously recorded session
python app.py --replay session_log.csv

# Use the analog joystick output backend instead of keyboard emulation
python app.py --output joystick
```

Flags can be combined, e.g. `python app.py --config config.wasd.json --calibrate --gui --record`.

## 🕹️ Gestures

| Gesture | Action |
|---|---|
| Move both wrists like a wheel | Steer left/right |
| Pinch (thumb + index) — right hand | Accelerate |
| Pinch (thumb + index) — left hand | Brake |
| Hold a fist (either hand) | Toggle Drive ⇄ Reverse |
| Open palm, briefly | Horn |


## 🚀 Future Improvements

- Voice-command pause/resume
- Turn-signal gestures (distinct from horn)
- Auto-detect and suggest a personalized dead zone continuously, not just at startup
- Package a standalone executable (PyInstaller) for non-technical users


