from collections import deque
import cv2
import numpy as np


class LivenessDetectionService:
    """
    Basic webcam liveness & anti-spoofing checks:
    1. Landmark micro-movement across recent frames (head/eye motion).
    2. High-frequency texture variance check to help flag flat printed/screen photos.
    Note: Basic 2D webcam liveness is not 100% spoof-proof.
    """

    def __init__(self, history_len: int = 8):
        self.nose_history: deque[tuple[float, float]] = deque(maxlen=history_len)

    def reset(self) -> None:
        self.nose_history.clear()

    def check_liveness(self, frame: np.ndarray, face: np.ndarray) -> tuple[bool, str]:
        # YuNet landmarks: [4:6]=right_eye, [6:8]=left_eye, [8:10]=nose_tip
        nose_x, nose_y = float(face[8]), float(face[9])
        self.nose_history.append((nose_x, nose_y))

        # Basic texture/frequency check on face ROI
        x, y, w, h = int(face[0]), int(face[1]), int(face[2]), int(face[3])
        fh, fw = frame.shape[:2]
        roi = frame[max(0, y):min(fh, y + h), max(0, x):min(fw, x + w)]
        if roi.size > 0:
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            if lap_var < 25.0:
                return False, "Low texture detail (possible photo/screen)"

        if len(self.nose_history) < 4:
            return False, "Hold steady / slight head movement for liveness..."

        xs = [p[0] for p in self.nose_history]
        ys = [p[1] for p in self.nose_history]
        movement = max(max(xs) - min(xs), max(ys) - min(ys))
        if movement < 1.2:
            return False, "Please blink or move head slightly for liveness check"

        return True, "Liveness verified"
