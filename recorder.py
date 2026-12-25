"""
Session recording and replay.

Recording: logs one row per frame with timestamp, steering angle/direction/
strength, and pedal + gear state, to a CSV file for later analysis.

Replay: reads a previously recorded CSV and drives the on-screen HUD (and,
optionally, real key/joystick output) from the logged values instead of live
camera input — useful for demos or regression-checking gesture logic changes.
"""

import csv
import time

FIELDNAMES = [
    "t", "angle", "direction", "strength",
    "accel_active", "brake_active", "gear",
]


class SessionRecorder:
    def __init__(self, path):
        self.path = path
        self._file = open(path, "w", newline="")
        self._writer = csv.DictWriter(self._file, fieldnames=FIELDNAMES)
        self._writer.writeheader()
        self._start = time.time()

    def log(self, angle, direction, strength, accel_active, brake_active, gear):
        self._writer.writerow({
            "t": round(time.time() - self._start, 3),
            "angle": round(angle, 2),
            "direction": direction,
            "strength": round(strength, 3),
            "accel_active": int(accel_active),
            "brake_active": int(brake_active),
            "gear": gear,
        })

    def close(self):
        self._file.close()


def load_session(path):
    """Load a recorded CSV into a list of dict rows (typed)."""
    rows = []
    with open(path, "r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append({
                "t": float(row["t"]),
                "angle": float(row["angle"]),
                "direction": row["direction"],
                "strength": float(row["strength"]),
                "accel_active": bool(int(row["accel_active"])),
                "brake_active": bool(int(row["brake_active"])),
                "gear": row["gear"],
            })
    return rows


def replay_session(rows, on_frame, realtime=True):
    """Call on_frame(row) for each recorded row, sleeping to match original
    timing if realtime=True."""
    prev_t = 0.0
    for row in rows:
        if realtime:
            time.sleep(max(0.0, row["t"] - prev_t))
            prev_t = row["t"]
        on_frame(row)
