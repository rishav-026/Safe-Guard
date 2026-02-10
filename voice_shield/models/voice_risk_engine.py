from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional
import re
from difflib import SequenceMatcher

from voice_shield.asr.transcribe import transcribe_audio
from voice_shield.explain import build_voice_explanations
from voice_shield.features.audio_features import (
    aggregate_features,
    chunk_audio,
    extract_audio_features,
    load_audio,
)
from voice_shield.models.audio_classifier import AudioScamClassifier
from voice_shield.models.deepfake_detector import DeepfakeDetector
from voice_shield.models.text_classifier import ScamTextClassifier


@dataclass
class VoiceRiskResult:
    voice_risk_score: float
    is_scam_call: bool
    scam_type: str
    deepfake_risk_score: float
    user_explanation: str
    analyst_explanations: List[Dict]
    transcript: str
    text_scam_prob: float
    audio_scam_prob: float


def _detect_scam_type(transcript: str) -> str:
    text = transcript.lower()
    tokens = re.findall(r"[a-zA-Z]+", text)

    def fuzzy_any(keyword: str) -> bool:
        for token in tokens:
            ratio = SequenceMatcher(None, token, keyword).ratio()
            if ratio >= 0.75:
                return True
        return False

    if "kyc" in text or fuzzy_any("kyc") or "account block" in text or fuzzy_any("block"):
        return "KYC_verification_scam"
    if "refund" in text or "prize" in text:
        return "refund_prize_scam"
    if "otp" in text or fuzzy_any("otp") or "oti" in text:
        return "otp_harvest"
    return "unknown"


def _normalize_transcript(transcript: str) -> str:
    tokens = re.findall(r"[a-zA-Z]+", transcript.lower())
    replacements = {
        "otp": ["otp", "oti", "auti", "otip", "otpp"],
        "kyc": ["kyc", "kic", "kiyc", "k y c"],
        "account": ["account", "acount", "accont"],
        "block": ["block", "blok", "blocked"],
        "bank": ["bank", "banc", "banak"],
        "verification": ["verification", "verify", "verfication", "verif"],
    }
    normalized = transcript
    for canonical, variants in replacements.items():
        for variant in variants:
            pattern = re.compile(rf"\\b{re.escape(variant)}\\b", re.IGNORECASE)
            normalized = pattern.sub(canonical, normalized)
    # collapse double spaces
    normalized = re.sub(r"\\s+", " ", normalized).strip()
    return normalized


def analyze_call(
    audio_path: str,
    language_hint: Optional[str] = None,
    name_hint: Optional[str] = None,
    transcript_override: Optional[str] = None,
    weights: Optional[Dict[str, float]] = None,
) -> VoiceRiskResult:
    weights = weights or {"text": 0.6, "audio": 0.25, "deepfake": 0.15}

    transcript_result = transcribe_audio(
        audio_path,
        language_hint=language_hint,
        name_hint=name_hint,
        transcript_override=transcript_override,
    )
    transcript = _normalize_transcript(transcript_result.transcript)

    audio, sr = load_audio(audio_path)
    chunks = chunk_audio(audio, sr, chunk_sec=30)
    chunk_features = [extract_audio_features(chunk, sr) for chunk in chunks]
    features = aggregate_features(chunk_features)

    text_model = ScamTextClassifier.load()
    audio_model = AudioScamClassifier.load()
    deepfake_model = DeepfakeDetector.load()

    text_pred = text_model.predict(transcript)
    audio_pred = audio_model.predict(features)

    repetition_score = 0.0
    if transcript.count("otp") >= 2:
        repetition_score = 0.5

    deepfake_pred = deepfake_model.predict(features, repetition_score=repetition_score)

    deepfake_norm = deepfake_pred.risk_score / 100.0
    voice_risk_score = 100.0 * (
        weights["text"] * text_pred.prob_scam
        + weights["audio"] * audio_pred.prob_scam
        + weights["deepfake"] * deepfake_norm
    )

    scam_type = _detect_scam_type(transcript)
    is_scam_call = voice_risk_score >= 70 or text_pred.prob_scam >= 0.6

    explanations = build_voice_explanations(
        text_pred.feature_hits,
        audio_pred.signal_flags,
        deepfake_pred.signal_flags,
    )

    return VoiceRiskResult(
        voice_risk_score=float(round(voice_risk_score, 2)),
        is_scam_call=bool(is_scam_call),
        scam_type=scam_type,
        deepfake_risk_score=float(round(deepfake_pred.risk_score, 2)),
        user_explanation=explanations.user_explanation,
        analyst_explanations=explanations.analyst_explanations,
        transcript=transcript,
        text_scam_prob=float(round(text_pred.prob_scam, 3)),
        audio_scam_prob=float(round(audio_pred.prob_scam, 3)),
    )
