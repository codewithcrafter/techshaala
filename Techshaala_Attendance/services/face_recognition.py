from pathlib import Path
import cv2
import numpy as np
from utils.paths import MODELS_DIR


class FaceRecognitionService:
    """OpenCV SFace-based offline face embedding extraction and matching."""

    def __init__(self, model_path: Path | None = None, threshold: float = 0.42, ambiguity_margin: float = 0.05):
        self.model_path = model_path or (MODELS_DIR / "face_recognition_sface_2021dec.onnx")
        self.threshold = threshold
        self.ambiguity_margin = ambiguity_margin
        self._recognizer = None
        if self.model_path.exists():
            self._recognizer = cv2.FaceRecognizerSF.create(str(self.model_path), "")

    def is_ready(self) -> bool:
        return self._recognizer is not None

    def extract_embedding(self, frame: np.ndarray, face: np.ndarray) -> np.ndarray | None:
        """Align face using YuNet landmarks and extract 128-D SFace embedding."""
        if self._recognizer is None:
            return None
        aligned = self._recognizer.alignCrop(frame, face)
        feat = self._recognizer.feature(aligned)
        norm = np.linalg.norm(feat)
        if norm > 0:
            feat = feat / norm
        return feat.flatten().astype(np.float32)

    @staticmethod
    def cosine_similarity(emb1: np.ndarray, emb2: np.ndarray) -> float:
        e1 = emb1.flatten().astype(np.float32)
        e2 = emb2.flatten().astype(np.float32)
        denom = float(np.linalg.norm(e1) * np.linalg.norm(e2))
        if denom == 0.0:
            return 0.0
        return float(np.dot(e1, e2) / denom)

    def match_embedding(
        self,
        probe: np.ndarray,
        gallery: list[tuple[str, np.ndarray]],
    ) -> tuple[str | None, float, str]:
        """
        Match probe embedding against gallery [(student_id, embedding), ...].
        Returns (student_id_or_None, best_score, status_reason).
        """
        if not gallery:
            return None, 0.0, "No registered faces in database"

        scores: list[tuple[str, float]] = []
        for sid, emb in gallery:
            sim = self.cosine_similarity(probe, emb)
            scores.append((sid, sim))

        scores.sort(key=lambda x: x[1], reverse=True)
        best_sid, best_score = scores[0]

        if best_score < self.threshold:
            return None, best_score, "Unknown Face (Low Confidence)"

        if len(scores) > 1:
            second_score = scores[1][1]
            if (best_score - second_score) < self.ambiguity_margin:
                return None, best_score, "Ambiguous Match - Please use Manual Verification"

        return best_sid, best_score, "Matched"
