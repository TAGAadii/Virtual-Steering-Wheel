"""
Virtual Steering Wheel — drive games with hand gestures via webcam.

New in this version (see README for details):
  --config PATH     Load key bindings / thresholds from a JSON (or YAML) file
  --calibrate       Run interactive calibration before starting
  --camera-select   Interactively choose a camera if multiple are found
  --camera N        Use a specific camera index directly (skips detection)
  --headless        Run without the OpenCV preview window (lighter on low-end machines)
  --gui             Open a live Tkinter settings panel alongside the camera window
  --record          Log the session (angle/pedals/gear) to CSV
  --replay PATH     Replay a previously recorded CSV instead of using the camera
  --output {keyboard,joystick}   Output backend (joystick needs extra setup, see output_backend.py)

Gestures:
  Steering    : angle between both wrists
  Accelerate  : RIGHT hand pinch (thumb + index)
  Brake       : LEFT hand pinch (thumb + index)
  Gear shift  : hold either hand in a fist to toggle Drive/Reverse
  Horn        : show an open palm briefly
"""

import argparse
import time

import cv2
import mediapipe as mp

import config as cfgmod
import camera as cammod
import calibration as calibmod
import hud
from controller import SteeringController, PinchGesture, GearShiftDetector, HornDetector
from output_backend import build_output
from recorder import SessionRecorder, load_session, replay_session

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

FINGERTIP_IDS = [4, 8, 12, 16, 20]
WRIST_ID = 0
PALM_REF_ID = 9  # middle finger MCP, used as a palm-size reference


def parse_args():
    p = argparse.ArgumentParser(description="Virtual Steering Wheel")
    p.add_argument("--config", type=str, default=None, help="Path to JSON/YAML config file")
    p.add_argument("--calibrate", action="store_true", help="Run calibration before starting")
    p.add_argument("--camera", type=int, default=None, help="Camera index to use")
    p.add_argument("--camera-select", action="store_true", help="Interactively choose a camera")
    p.add_argument("--headless", action="store_true", help="Run without the preview window")
    p.add_argument("--gui", action="store_true", help="Open the live Tkinter settings panel")
    p.add_argument("--record", action="store_true", help="Record session data to CSV")
    p.add_argument("--replay", type=str, default=None, help="Replay a recorded CSV session")
    p.add_argument("--output", choices=["keyboard", "joystick"], default=None,
                    help="Output backend (overrides config)")
    return p.parse_args()


def replay_mode(path, headless):
    rows = load_session(path)
    print(f"[INFO] Replaying {len(rows)} frames from {path}")

    def on_frame(row):
        if headless:
            print(row)
            return
        import numpy as np
        canvas = np.full((480, 640, 3), 20, dtype="uint8")
        hud.draw_hud(canvas, row["angle"], row["direction"], row["strength"],
                     True, 0.0, row["accel_active"], 1.0 if row["accel_active"] else 0.0,
                     row["brake_active"], 1.0 if row["brake_active"] else 0.0,
                     gear=row["gear"])
        cv2.imshow("Replay", canvas)
        if cv2.waitKey(1) & 0xFF in (ord('q'), 27):
            raise KeyboardInterrupt

    try:
        replay_session(rows, on_frame, realtime=True)
    except KeyboardInterrupt:
        pass
    finally:
        if not headless:
            cv2.destroyAllWindows()


def main():
    args = parse_args()

    if args.replay:
        replay_mode(args.replay, args.headless)
        return

    cfg = cfgmod.load_config(args.config)
    if args.output:
        cfg["output_backend"] = args.output
    if args.record:
        cfg["record_session"] = True

    bindings = cfgmod.resolved_bindings(cfg)
    output = build_output(cfg["output_backend"], bindings)

    camera_index = args.camera if args.camera is not None else cfg["camera_index"]
    if args.camera_select:
        chosen = cammod.choose_camera_interactively()
        if chosen is not None:
            camera_index = chosen

    cap = cammod.open_camera(camera_index)
    if cap is None:
        print("[ERROR] Cannot open camera.")
        print("  -> On macOS: System Settings > Privacy & Security > Camera")
        return

    hands = mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=2,
        model_complexity=0,
        min_detection_confidence=cfg["min_detection_confidence"],
        min_tracking_confidence=cfg["min_tracking_confidence"],
    )

    if args.calibrate:
        result = calibmod.run_calibration(cap, hands, mp_hands)
        if result:
            cfg.update({k: v for k, v in result.items() if k in
                        ("dead_zone_deg", "release_zone_deg", "soft_zone_deg")})

    if args.gui:
        import gui_settings
        gui_settings.launch_settings_panel(cfg)

    controller = SteeringController(
        output, bindings,
        dead_zone_deg=cfg["dead_zone_deg"],
        release_zone_deg=cfg["release_zone_deg"],
        soft_zone_deg=cfg["soft_zone_deg"],
    )
    accel_gesture = PinchGesture(bindings["accelerate"], cfg["pinch_close_ratio"],
                                  cfg["pinch_open_ratio"], cfg["pinch_debounce"], cfg["pinch_grace_frames"])
    brake_gesture = PinchGesture(bindings["brake"], cfg["pinch_close_ratio"],
                                  cfg["pinch_open_ratio"], cfg["pinch_debounce"], cfg["pinch_grace_frames"])
    gear_detector = GearShiftDetector(cfg["fist_ratio_threshold"], cfg["fist_hold_frames"])
    horn_detector = HornDetector(output, bindings["horn"], cfg["horn_open_palm_ratio"])

    recorder = SessionRecorder(cfg["record_path"]) if cfg["record_session"] else None

    conn_style = mp_drawing.DrawingSpec(color=(80, 80, 100), thickness=1)
    landmark_style = mp_drawing.DrawingSpec(color=(200, 200, 255), thickness=1, circle_radius=2)

    prev_time = time.time()
    angle, direction, strength = 0.0, "STRAIGHT", 0.0
    lost_frames = 0

    print("=" * 50)
    print("  Virtual Steering Wheel  |  Press Q to quit")
    print("  Steering   : both wrists")
    print("  Accelerate : RIGHT hand pinch (thumb + index)")
    print("  Brake      : LEFT hand pinch (thumb + index)")
    print("  Gear shift : hold a fist with either hand")
    print("  Horn       : open palm")
    print(f"  Output     : {cfg['output_backend']}")
    if recorder:
        print(f"  Recording to: {cfg['record_path']}")
    print("=" * 50)

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                time.sleep(0.01)
                continue

            if cfg["flip_camera"]:
                frame = cv2.flip(frame, 1)

            h, w = frame.shape[:2]
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            results = hands.process(rgb)
            rgb.flags.writeable = True

            both_visible = False
            hand_data = {}

            if results.multi_hand_landmarks and results.multi_handedness:
                for hand_landmarks, handedness in zip(results.multi_hand_landmarks, results.multi_handedness):
                    label = handedness.classification[0].label
                    if not args.headless:
                        mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS,
                                                   landmark_style, conn_style)

                    lm = hand_landmarks.landmark
                    wrist = lm[WRIST_ID]
                    thumb_tip = lm[4]
                    index_tip = lm[8]
                    middle_mcp = lm[PALM_REF_ID]

                    wx, wy = int(wrist.x * w), int(wrist.y * h)
                    tx, ty = int(thumb_tip.x * w), int(thumb_tip.y * h)
                    ix, iy = int(index_tip.x * w), int(index_tip.y * h)
                    mmx, mmy = int(middle_mcp.x * w), int(middle_mcp.y * h)

                    palm_size = ((wx - mmx) ** 2 + (wy - mmy) ** 2) ** 0.5
                    pinch_dist = ((tx - ix) ** 2 + (ty - iy) ** 2) ** 0.5
                    pinch_ratio = (pinch_dist / palm_size) if palm_size > 1e-6 else 999.0

                    fingertip_px = [(int(lm[i].x * w), int(lm[i].y * h)) for i in FINGERTIP_IDS]
                    avg_tip_dist = sum(((wx - fx) ** 2 + (wy - fy) ** 2) ** 0.5 for fx, fy in fingertip_px) / len(fingertip_px)
                    hand_ratio = (avg_tip_dist / palm_size) if palm_size > 1e-6 else 0.0

                    hand_data[label] = {
                        "wrist_n": (wrist.x, wrist.y),
                        "wrist_px": (wx, wy),
                        "thumb_px": (tx, ty),
                        "index_px": (ix, iy),
                        "pinch_ratio": pinch_ratio,
                        "hand_ratio": hand_ratio,
                    }

                if "Left" in hand_data and "Right" in hand_data:
                    both_visible = True
                    lost_frames = 0
                    lw = hand_data["Left"]["wrist_n"]
                    rw = hand_data["Right"]["wrist_n"]
                    if not args.headless:
                        hud.draw_hand_connection(frame, hand_data["Left"]["wrist_px"], hand_data["Right"]["wrist_px"])
                    angle, direction, strength = controller.update(lw, rw)
                else:
                    lost_frames += 1
                    if lost_frames >= cfg["grace_frames"]:
                        controller.release_steering()
                        angle, direction, strength = 0.0, "STRAIGHT", 0.0
            else:
                lost_frames += 1
                if lost_frames >= cfg["grace_frames"]:
                    controller.release_steering()
                    angle, direction, strength = 0.0, "STRAIGHT", 0.0

            right_ratio = hand_data.get("Right", {}).get("pinch_ratio")
            left_ratio = hand_data.get("Left", {}).get("pinch_ratio")
            accel_active, _ = accel_gesture.update(right_ratio, controller)
            brake_active, _ = brake_gesture.update(left_ratio, controller)

            # Gear shift: check either hand's fist ratio (whichever is present)
            if cfg["gear_shift_enabled"]:
                fist_ratio = None
                for side in ("Left", "Right"):
                    if side in hand_data:
                        fist_ratio = hand_data[side]["hand_ratio"] if fist_ratio is None else min(fist_ratio, hand_data[side]["hand_ratio"])
                shifted = gear_detector.update(fist_ratio)
                if shifted:
                    # Remap brake gesture's key when reversing, so the pinch
                    # that used to brake now drives Reverse (Key.down is
                    # already the reverse binding by default; swap accel too
                    # if you want reverse to disable forward accel).
                    pass

            honking = False
            if cfg["horn_enabled"] and "Right" in hand_data:
                honking = horn_detector.update(hand_data["Right"]["hand_ratio"]) or honking
            if cfg["horn_enabled"] and "Left" in hand_data:
                honking = horn_detector.update(hand_data["Left"]["hand_ratio"]) or honking

            if not args.headless:
                if "Right" in hand_data:
                    hud.draw_pinch_indicator(frame, hand_data["Right"]["thumb_px"], hand_data["Right"]["index_px"],
                                              accel_active, hud.CLR_THROTTLE)
                if "Left" in hand_data:
                    hud.draw_pinch_indicator(frame, hand_data["Left"]["thumb_px"], hand_data["Left"]["index_px"],
                                              brake_active, hud.CLR_BRAKE)

            now = time.time()
            fps = 1.0 / max(now - prev_time, 1e-6)
            prev_time = now

            if recorder:
                recorder.log(angle, direction, strength, accel_active, brake_active, gear_detector.gear)

            if not args.headless:
                hud.draw_hud(frame, angle, direction, strength, both_visible, fps,
                             accel_active, accel_gesture.fill(), brake_active, brake_gesture.fill(),
                             show_angle=cfg["show_angle"],
                             dead_zone_deg=cfg["dead_zone_deg"], soft_zone_deg=cfg["soft_zone_deg"],
                             gear=gear_detector.gear, honking=honking, recording=recorder is not None)
                cv2.imshow("Virtual Steering Wheel", frame)

                key = cv2.waitKey(1) & 0xFF
                if key in (ord('q'), ord('Q'), 27):
                    break
            else:
                time.sleep(0.001)

    finally:
        controller.release_all()
        accel_gesture.reset(controller)
        brake_gesture.reset(controller)
        hands.close()
        cap.release()
        if not args.headless:
            cv2.destroyAllWindows()
        if recorder:
            recorder.close()
        print("\n[INFO] Stopped. All keys released.")


if __name__ == "__main__":
    main()
