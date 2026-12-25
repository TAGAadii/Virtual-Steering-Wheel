"""
Calibration mode.

Lets the user hold the "steering wheel" in their own comfortable neutral
position, press SPACE, and derive a personalized dead zone from a short
sample of wrist-angle jitter — instead of relying on fixed constants.

Usage: run_calibration(cap, hands) -> dict with keys
    "dead_zone_deg", "release_zone_deg", "soft_zone_deg"
or None if the user cancelled (pressed ESC/Q) or a valid sample wasn't collected.
"""

import math
import time
import cv2
import numpy as np


def _angle(left_wrist, right_wrist):
    dx = right_wrist[0] - left_wrist[0]
    dy = right_wrist[1] - left_wrist[1]
    return math.degrees(math.atan2(dy, dx))


def run_calibration(cap, hands, mp_hands, sample_seconds=2.0):
    print("=" * 50)
    print("  CALIBRATION MODE")
    print("  Hold both hands in your comfortable 'straight ahead' position.")
    print("  Press SPACE to sample your neutral angle, ESC/Q to cancel.")
    print("=" * 50)

    samples = []
    sampling_until = None

    while True:
        ret, frame = cap.read()
        if not ret or frame is None:
            continue
        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb)

        hand_data = {}
        if results.multi_hand_landmarks and results.multi_handedness:
            for lm_set, handedness in zip(results.multi_hand_landmarks, results.multi_handedness):
                label = handedness.classification[0].label
                wrist = lm_set.landmark[0]
                hand_data[label] = (wrist.x, wrist.y)

        both = "Left" in hand_data and "Right" in hand_data
        msg = "BOTH HANDS DETECTED - press SPACE" if both else "Show both wrists to the camera"
        color = (60, 220, 60) if both else (0, 80, 255)
        cv2.putText(frame, msg, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        if sampling_until is not None:
            remaining = sampling_until - time.time()
            cv2.putText(frame, f"Sampling... {max(0, remaining):.1f}s", (10, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 180, 255), 2)
            if both:
                samples.append(_angle(hand_data["Left"], hand_data["Right"]))
            if remaining <= 0:
                break

        cv2.imshow("Calibration", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord(' ') and both and sampling_until is None:
            sampling_until = time.time() + sample_seconds
        elif key in (ord('q'), ord('Q'), 27):
            cv2.destroyWindow("Calibration")
            return None

    cv2.destroyWindow("Calibration")

    if len(samples) < 5:
        print("[WARN] Not enough samples collected; calibration aborted.")
        return None

    neutral = float(np.mean(samples))
    jitter_std = float(np.std(samples))

    # Dead zone: neutral jitter margin plus a safety pad; soft zone scales
    # proportionally so the "hard turn" feel stays consistent.
    dead_zone = max(6.0, round(jitter_std * 3 + 4, 1))
    release_zone = max(2.0, round(dead_zone * 0.5, 1))
    soft_zone = round(dead_zone * 2.1, 1)

    print(f"[INFO] Neutral angle offset: {neutral:+.1f} deg (jitter std {jitter_std:.2f})")
    print(f"[INFO] Calibrated dead_zone_deg={dead_zone}, release_zone_deg={release_zone}, "
          f"soft_zone_deg={soft_zone}")

    return {
        "neutral_offset_deg": round(neutral, 1),
        "dead_zone_deg": dead_zone,
        "release_zone_deg": release_zone,
        "soft_zone_deg": soft_zone,
    }
