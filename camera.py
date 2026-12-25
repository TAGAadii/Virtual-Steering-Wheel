"""Camera discovery and selection."""

import platform
import cv2


def _backend_for_platform():
    return cv2.CAP_AVFOUNDATION if platform.system() == "Darwin" else cv2.CAP_ANY


def list_cameras(max_index=8):
    """Probe camera indices 0..max_index-1 and return the ones that open
    successfully, along with their reported resolution."""
    backend = _backend_for_platform()
    found = []
    for idx in range(max_index):
        cap = cv2.VideoCapture(idx, backend)
        if not cap.isOpened():
            cap = cv2.VideoCapture(idx)
        if cap.isOpened():
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            found.append((idx, w, h))
        cap.release()
    return found


def open_camera(camera_index=None, width=640, height=480, fps=60):
    """Open a camera. If camera_index is None, auto-picks the first available
    camera and, if more than one is found, prints the options (the caller can
    use list_cameras()+prompt separately for interactive selection)."""
    backend = _backend_for_platform()

    if camera_index is None:
        cams = list_cameras()
        if not cams:
            return None
        camera_index = cams[0][0]

    cap = cv2.VideoCapture(camera_index, backend)
    if not cap.isOpened():
        cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        return None

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_FPS, fps)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


def choose_camera_interactively():
    """CLI prompt: list available cameras and let the user pick one."""
    cams = list_cameras()
    if not cams:
        print("[ERROR] No cameras found.")
        return None
    if len(cams) == 1:
        print(f"[INFO] Using the only camera found: index {cams[0][0]}")
        return cams[0][0]

    print("Available cameras:")
    for idx, w, h in cams:
        print(f"  [{idx}] {w}x{h}")
    while True:
        choice = input(f"Select camera index ({', '.join(str(c[0]) for c in cams)}): ").strip()
        try:
            choice_int = int(choice)
            if choice_int in [c[0] for c in cams]:
                return choice_int
        except ValueError:
            pass
        print("Invalid selection, try again.")
