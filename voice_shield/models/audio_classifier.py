from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from voice_shield.features.audio_features import AudioFeatures


@dataclass
class AudioPrediction:
    prob_scam: float
    signal_flags: Dict[str, float]


class AudioScamClassifier:
    """
    Heuristic audio classifier for urgency/pressure signals.
    """

    @classmethod
    def load(cls) -> "AudioScamClassifier":
        return cls()

    def predict(self, features: AudioFeatures) -> AudioPrediction:
        urgency = 0.0
        flags: Dict[str, float] = {}

        if features.rms_mean > 0.12:
            urgency += 0.25
            flags["high_energy"] = features.rms_mean
        if features.pitch_std > 40:
            urgency += 0.2
            flags["pitch_variability"] = features.pitch_std
        if features.zcr_mean > 0.08:
            urgency += 0.2
            flags["fast_speech"] = features.zcr_mean
        if features.duration_sec < 20:
            urgency += 0.05
            flags["short_call"] = features.duration_sec

        prob = min(1.0, urgency)
        return AudioPrediction(prob_scam=prob, signal_flags=flags)
