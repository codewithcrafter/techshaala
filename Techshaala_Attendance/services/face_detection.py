from pathlib import Path
import cv2
import numpy as np
from utils.paths import MODELS_DIR


class FaceDetectionService:
    """OpenCV YuNet-based offline face detector with quality validation."""

    def __init__(self, model_path: Path | None = None, score_threshold: float = 0.85):
        self.model_path = model_path or (MODELS_DIR / "face_detection_yunet_2023mar.onnx")
        self.score_threshold = score_threshold
        self._detector = None
        self._input_size = (640, 480)
        if self.model_path.exists():
            self._detector = cv2.FaceDetectorYN.create(
                str(self.model_path),
                "",
                self._input_size,
                self.score_threshold,
                0.3,
                5000,
            )

    def is_ready(self) -> bool:
        return self._detector is not None

    def detect(self, frame: np.ndarray) -> np.ndarray:
        """Detect faces in BGR frame. Returns (N, 15) array or empty array."""
        if self._detector is None or frame is None or frame.size == 0:
            return np.empty((0, 15), dtype=np.float32)
        h, w = frame.shape[:2]
        if (w, h) != self._input_size:
            self._input_size = (w, h)
            self._detector.setInputSize(self._input_size)
        _, faces = self._detector.detect(frame)
        return faces if faces is not None else np.empty((0, 15), dtype=np.float32)

    @staticmethod
    def validate_face_quality(frame: np.ndarray, faces: np.ndarray) -> tuple[bool, str, np.ndarray | None]:
        """Validate single face, size, sharpness, and lighting."""
        if len(faces) == 0:
            return False, "No face detected", None
        if len(faces) > 1:
            return False, "Multiple faces detected. Only one person allowed.", None

        face = faces[0]
        x, y, w, h = int(face[0]), int(face[1]), int(face[2]), int(face[3])
        fh, fw = frame.shape[:2]

        if w < 80 or h < 80:
            return False, "Face too far. Please move closer.", None
        if x < 5 or y < 5 or (x + w) > fw - 5 or (y + h) > fh - 5:
            return False, "Face not centered. Keep full face inside frame.", None

        roi = frame[max(0, y):min(fh, y + h), max(0, x):min(fw, x + w)]
        if roi.size == 0:
            return False, "Invalid face region", None

        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        brightness = float(np.mean(gray))
        if brightness < 45:
            return False, "Lighting too dark. Improve lighting.", None
        if brightness > 235:
            return False, "Lighting too bright / overexposed.", None

        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        if sharpness < 35.0:
            return False, "Image blurry. Hold steady.", None

        return True, "Good quality", face
