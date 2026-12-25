"""All OpenCV drawing/HUD code, split out of the main loop."""

import math
import cv2
import numpy as np

CLR_WHEEL = (80, 200, 255)
CLR_LEFT = (60, 120, 255)
CLR_RIGHT = (50, 220, 140)
CLR_NEUTRAL = (200, 200, 200)
CLR_TEXT = (255, 255, 255)
CLR_ACCENT = (0, 180, 255)
CLR_HAND_L = (255, 130, 60)
CLR_HAND_R = (60, 230, 130)
CLR_THROTTLE = (60, 230, 130)
CLR_BRAKE = (60, 80, 240)
CLR_GEAR_D = (60, 230, 130)
CLR_GEAR_R = (60, 80, 240)
CLR_HORN = (0, 210, 255)


def draw_steering_wheel(frame, center, angle_deg, direction, strength):
    h, w = frame.shape[:2]
    radius = int(min(w, h) * 0.10)
    cx, cy = center

    color = CLR_NEUTRAL
    if direction == "LEFT":
        color = CLR_LEFT
    elif direction == "RIGHT":
        color = CLR_RIGHT

    cv2.circle(frame, (cx + 4, cy + 5), radius, (0, 0, 0), 4, lineType=cv2.LINE_AA)
    cv2.circle(frame, (cx + 2, cy + 3), radius, (15, 15, 15), 2, lineType=cv2.LINE_AA)

    cv2.circle(frame, (cx, cy), radius, (25, 25, 30), 6, lineType=cv2.LINE_AA)
    cv2.circle(frame, (cx, cy), radius, color, 3, lineType=cv2.LINE_AA)
    cv2.circle(frame, (cx, cy), radius - 4, (255, 255, 255), 1, lineType=cv2.LINE_AA)

    spoke_thickness = 2 + int(round(strength * 2))
    for sa in [0, 120, 240]:
        rad = math.radians(sa - angle_deg)
        x1 = int(cx + radius * 0.32 * math.cos(rad))
        y1 = int(cy - radius * 0.32 * math.sin(rad))
        x2 = int(cx + radius * 0.92 * math.cos(rad))
        y2 = int(cy - radius * 0.92 * math.sin(rad))
        cv2.line(frame, (x1 + 1, y1 + 1), (x2 + 1, y2 + 1), (10, 10, 10), spoke_thickness + 1, lineType=cv2.LINE_AA)
        cv2.line(frame, (x1, y1), (x2, y2), color, spoke_thickness, lineType=cv2.LINE_AA)

    marker_rad = math.radians(90 - angle_deg)
    mkx = int(cx + radius * 0.92 * math.cos(marker_rad))
    mky = int(cy - radius * 0.92 * math.sin(marker_rad))
    cv2.circle(frame, (mkx, mky), 4, (255, 255, 255), -1, lineType=cv2.LINE_AA)
    cv2.circle(frame, (mkx, mky), 4, color, 1, lineType=cv2.LINE_AA)

    cv2.circle(frame, (cx, cy), 9, (10, 10, 10), -1, lineType=cv2.LINE_AA)
    cv2.circle(frame, (cx, cy), 7, color, -1, lineType=cv2.LINE_AA)
    cv2.circle(frame, (cx - 2, cy - 2), 2, (255, 255, 255), -1, lineType=cv2.LINE_AA)

    if direction != "STRAIGHT":
        start_a = -30 if direction == "RIGHT" else 150
        end_a = 30 if direction == "RIGHT" else 210
        cv2.ellipse(frame, (cx, cy), (radius, radius), 0, start_a, end_a, color, 5, lineType=cv2.LINE_AA)


def draw_pinch_indicator(frame, thumb_px, index_px, active, color):
    tx, ty = thumb_px
    ix, iy = index_px
    line_color = color if active else (150, 150, 150)
    thickness = 3 if active else 1
    cv2.line(frame, (tx, ty), (ix, iy), line_color, thickness, lineType=cv2.LINE_AA)
    cv2.circle(frame, (tx, ty), 5, line_color, -1, lineType=cv2.LINE_AA)
    cv2.circle(frame, (ix, iy), 5, line_color, -1, lineType=cv2.LINE_AA)


def draw_bar(frame, x, y, w, h, fill_ratio, color, label, active):
    cv2.rectangle(frame, (x, y), (x + w, y + h), (50, 50, 60), -1)
    fill_w = int(w * float(np.clip(fill_ratio, 0.0, 1.0)))
    if fill_w > 0:
        cv2.rectangle(frame, (x, y), (x + fill_w, y + h), color, -1)
    cv2.rectangle(frame, (x, y), (x + w, y + h), (10, 10, 10), 1)

    font = cv2.FONT_HERSHEY_SIMPLEX
    status_txt = f"{label} : {'ON' if active else 'OFF'}"
    status_color = color if active else CLR_NEUTRAL
    cv2.putText(frame, status_txt, (x, y - 6), font, 0.42, status_color, 1, lineType=cv2.LINE_AA)


def draw_zone_bar(frame, x, y, w, h, angle, dead_zone_deg, soft_zone_deg, max_deg=45):
    """Visualizes dead-zone / soft-zone / current angle on one strip, so users
    can see how their calibrated (or default) thresholds map onto real motion."""
    cv2.rectangle(frame, (x, y), (x + w, y + h), (35, 35, 40), -1)

    def to_px(deg):
        deg = max(-max_deg, min(max_deg, deg))
        return int(x + (deg + max_deg) / (2 * max_deg) * w)

    dz_lo, dz_hi = to_px(-dead_zone_deg), to_px(dead_zone_deg)
    cv2.rectangle(frame, (dz_lo, y), (dz_hi, y + h), (80, 80, 90), -1)

    sz_lo, sz_hi = to_px(-soft_zone_deg), to_px(soft_zone_deg)
    cv2.rectangle(frame, (sz_lo, y), (dz_lo, y + h), (45, 60, 45), -1)
    cv2.rectangle(frame, (dz_hi, y), (sz_hi, y + h), (45, 60, 45), -1)

    needle_x = to_px(angle)
    cv2.line(frame, (needle_x, y - 3), (needle_x, y + h + 3), CLR_ACCENT, 2, lineType=cv2.LINE_AA)
    cv2.rectangle(frame, (x, y), (x + w, y + h), (10, 10, 10), 1)

    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(frame, "dead/soft zone", (x, y - 6), font, 0.38, CLR_NEUTRAL, 1, lineType=cv2.LINE_AA)


def draw_gear_indicator(frame, x, y, gear):
    color = CLR_GEAR_D if gear == "D" else CLR_GEAR_R
    cv2.circle(frame, (x, y), 18, (20, 20, 25), -1, lineType=cv2.LINE_AA)
    cv2.circle(frame, (x, y), 18, color, 2, lineType=cv2.LINE_AA)
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(frame, gear, (x - 8, y + 7), font, 0.6, color, 2, lineType=cv2.LINE_AA)
    cv2.putText(frame, "GEAR", (x - 20, y + 32), font, 0.35, CLR_NEUTRAL, 1, lineType=cv2.LINE_AA)


def draw_horn_indicator(frame, x, y, honking):
    color = CLR_HORN if honking else (70, 70, 80)
    cv2.circle(frame, (x, y), 14, color, -1 if honking else 2, lineType=cv2.LINE_AA)
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(frame, "HORN", (x - 18, y + 28), font, 0.35, CLR_NEUTRAL, 1, lineType=cv2.LINE_AA)


def draw_hand_connection(frame, lw, rw):
    lx, ly = lw
    rx, ry = rw
    cv2.line(frame, (lx, ly), (rx, ry), (30, 100, 200), 8)
    cv2.line(frame, (lx, ly), (rx, ry), CLR_ACCENT, 2)
    cv2.circle(frame, (lx, ly), 10, CLR_HAND_L, -1)
    cv2.circle(frame, (rx, ry), 10, CLR_HAND_R, -1)
    cv2.circle(frame, (lx, ly), 13, CLR_HAND_L, 2)
    cv2.circle(frame, (rx, ry), 13, CLR_HAND_R, 2)
    mx = (lx + rx) // 2
    my = (ly + ry) // 2
    cv2.circle(frame, (mx, my), 7, CLR_WHEEL, -1)


def draw_hud(frame, angle, direction, strength, both_hands_visible, fps,
             accel_active, accel_fill, brake_active, brake_fill,
             show_angle=True, dead_zone_deg=12, soft_zone_deg=25,
             gear="D", honking=False, recording=False):
    h, w = frame.shape[:2]

    panel_h = 170
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, h - panel_h), (w, h), (10, 10, 20), -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)

    bar_w = int(w * 0.5)
    bar_h = 14
    bar_x = (w - bar_w) // 2
    bar_y = h - 130
    cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (50, 50, 60), -1)

    mid = bar_x + bar_w // 2
    cv2.rectangle(frame, (mid - 2, bar_y - 4), (mid + 2, bar_y + bar_h + 4), (180, 180, 180), -1)

    fill_len = int((bar_w // 2) * strength)
    if direction == "LEFT" and fill_len > 0:
        cv2.rectangle(frame, (mid - fill_len, bar_y), (mid, bar_y + bar_h), CLR_LEFT, -1)
    elif direction == "RIGHT" and fill_len > 0:
        cv2.rectangle(frame, (mid, bar_y), (mid + fill_len, bar_y + bar_h), CLR_RIGHT, -1)

    font = cv2.FONT_HERSHEY_SIMPLEX
    dir_color = CLR_LEFT if direction == "LEFT" else (CLR_RIGHT if direction == "RIGHT" else CLR_NEUTRAL)
    cv2.putText(frame, "  <- LEFT", (bar_x, bar_y - 10), font, 0.45, CLR_LEFT, 1)
    cv2.putText(frame, "RIGHT ->", (bar_x + bar_w - 80, bar_y - 10), font, 0.45, CLR_RIGHT, 1)
    cv2.putText(frame, direction, (mid - 30, bar_y + bar_h + 24), font, 0.8, dir_color, 2)

    if show_angle:
        cv2.putText(frame, f"{angle:+.1f} deg", (bar_x, bar_y + bar_h + 24), font, 0.5, CLR_TEXT, 1)

    cv2.putText(frame, f"FPS: {fps:.0f}", (w - 90, 30), font, 0.55, CLR_ACCENT, 1)

    status = "BOTH HANDS DETECTED" if both_hands_visible else "SHOW BOTH HANDS"
    status_color = (60, 220, 60) if both_hands_visible else (0, 80, 255)
    cv2.putText(frame, status, (10, 30), font, 0.55, status_color, 1)

    if recording:
        cv2.circle(frame, (w - 110, 30), 6, (0, 0, 255), -1, lineType=cv2.LINE_AA)
        cv2.putText(frame, "REC", (w - 100, 36), font, 0.5, (0, 0, 255), 1)

    small_bar_w = int(w * 0.32)
    small_bar_h = 16
    gap = 24
    total_w = small_bar_w * 2 + gap
    start_x = (w - total_w) // 2
    small_bar_y = h - 40

    draw_bar(frame, start_x, small_bar_y, small_bar_w, small_bar_h,
             accel_fill, CLR_THROTTLE, "ACCELERATOR", accel_active)
    draw_bar(frame, start_x + small_bar_w + gap, small_bar_y, small_bar_w, small_bar_h,
             brake_fill, CLR_BRAKE, "BRAKE", brake_active)

    # New: dead/soft zone calibration strip, above the steering bar
    draw_zone_bar(frame, bar_x, bar_y - 34, bar_w, 8, angle, dead_zone_deg, soft_zone_deg)

    draw_steering_wheel(frame, (w - 80, h - 80), angle, direction, strength)

    # New: gear + horn indicators, left side
    draw_gear_indicator(frame, 40, h - 80, gear)
    draw_horn_indicator(frame, 40, h - 30, honking)
