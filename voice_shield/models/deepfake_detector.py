from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from voice_shield.features.audio_features import AudioFeatures


@dataclass
class DeepfakePrediction:
    risk_score: float
    signal_flags: Dict[str, float]


class DeepfakeDetector:
    """
    Lightweight deepfake risk heuristic using spectral flatness and centroid stability.
    """

    @classmethod
    def load(cls) -> "DeepfakeDetector":
        return cls()

    def predict(self, features: AudioFeatures, repetition_score: float = 0.0) -> DeepfakePrediction:
        score = 0.0
        flags: Dict[str, float] = {}

        if features.spectral_flatness > 0.35:
            score += 30
            flags["spectral_flatness"] = features.spectral_flatness
        if features.spectral_centroid_mean < 900:
            score += 15
            flags["low_centroid"] = features.spectral_centroid_mean
        if repetition_score > 0.4:
            score += 20
            flags["script_repetition"] = repetition_score

        risk = min(100.0, score)
        return DeepfakePrediction(risk_score=risk, signal_flags=flags)
