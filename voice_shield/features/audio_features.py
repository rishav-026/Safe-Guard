from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np

try:
    import librosa
except Exception:  # pragma: no cover - optional dependency
    librosa = None

from voice_shield.utils import ensure_ffmpeg


@dataclass
class AudioFeatures:
    sample_rate: int
    duration_sec: float
    rms_mean: float
    rms_std: float
    pitch_mean: float
    pitch_std: float
    zcr_mean: float
    spectral_flatness: float
    spectral_centroid_mean: float


def load_audio(audio_path: str, target_sr: int = 16000) -> Tuple[np.ndarray, int]:
    if librosa is None:
        raise RuntimeError("librosa is required for audio processing. Install librosa.")
    ensure_ffmpeg()
    y, sr = librosa.load(audio_path, sr=target_sr, mono=True)
    if y.size == 0:
        return np.zeros(target_sr), target_sr
    # normalize
    y = y / (np.max(np.abs(y)) + 1e-6)
    return y, sr


def extract_audio_features(audio: np.ndarray, sample_rate: int) -> AudioFeatures:
    if librosa is None:
        raise RuntimeError("librosa is required for audio processing. Install librosa.")

    duration_sec = float(len(audio) / sample_rate)
    rms = librosa.feature.rms(y=audio)[0]
    pitch = librosa.yin(audio, fmin=50, fmax=350, sr=sample_rate)
    zcr = librosa.feature.zero_crossing_rate(audio)[0]
    flatness = librosa.feature.spectral_flatness(y=audio)[0]
    centroid = librosa.feature.spectral_centroid(y=audio, sr=sample_rate)[0]

    return AudioFeatures(
        sample_rate=sample_rate,
        duration_sec=duration_sec,
        rms_mean=float(np.mean(rms)),
        rms_std=float(np.std(rms)),
        pitch_mean=float(np.mean(pitch)),
        pitch_std=float(np.std(pitch)),
        zcr_mean=float(np.mean(zcr)),
        spectral_flatness=float(np.mean(flatness)),
        spectral_centroid_mean=float(np.mean(centroid)),
    )


def feature_vector(features: AudioFeatures) -> Dict[str, float]:
    return {
        "duration_sec": features.duration_sec,
        "rms_mean": features.rms_mean,
        "rms_std": features.rms_std,
        "pitch_mean": features.pitch_mean,
        "pitch_std": features.pitch_std,
        "zcr_mean": features.zcr_mean,
        "spectral_flatness": features.spectral_flatness,
        "spectral_centroid_mean": features.spectral_centroid_mean,
    }


def chunk_audio(audio: np.ndarray, sample_rate: int, chunk_sec: int = 30) -> list[np.ndarray]:
    chunk_size = int(chunk_sec * sample_rate)
    if len(audio) <= chunk_size:
        return [audio]
    return [audio[i : i + chunk_size] for i in range(0, len(audio), chunk_size)]


def aggregate_features(feature_list: list[AudioFeatures]) -> AudioFeatures:
    if len(feature_list) == 1:
        return feature_list[0]
    def avg(attr: str) -> float:
        return float(np.mean([getattr(f, attr) for f in feature_list]))

    return AudioFeatures(
        sample_rate=feature_list[0].sample_rate,
        duration_sec=sum(f.duration_sec for f in feature_list),
        rms_mean=avg("rms_mean"),
        rms_std=avg("rms_std"),
        pitch_mean=avg("pitch_mean"),
        pitch_std=avg("pitch_std"),
        zcr_mean=avg("zcr_mean"),
        spectral_flatness=avg("spectral_flatness"),
        spectral_centroid_mean=avg("spectral_centroid_mean"),
    )
