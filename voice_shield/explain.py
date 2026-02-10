from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass
class VoiceExplanation:
    user_explanation: str
    analyst_explanations: List[Dict]


def build_voice_explanations(
    text_hits: Dict[str, int],
    audio_flags: Dict[str, float],
    deepfake_flags: Dict[str, float],
) -> VoiceExplanation:
    analyst = []
    if text_hits.get("otp_request", 0) > 0:
        analyst.append({"feature": "otp_keywords", "impact": "high_positive"})
    if text_hits.get("kyc_threat", 0) > 0:
        analyst.append({"feature": "threat_urgency_language", "impact": "medium_positive"})
    if text_hits.get("credential_request", 0) > 0:
        analyst.append({"feature": "credential_request", "impact": "high_positive"})
    if audio_flags.get("high_energy"):
        analyst.append({"feature": "emotion_urgency", "impact": "medium_positive"})
    if deepfake_flags:
        analyst.append({"feature": "deepfake_risk_score", "impact": "low_positive"})

    if not analyst:
        analyst.append({"feature": "benign_language", "impact": "low_negative"})

    user_sentences = []
    if text_hits.get("otp_request", 0) > 0:
        user_sentences.append("Caller asked for OTP or sensitive credentials.")
    if text_hits.get("kyc_threat", 0) > 0:
        user_sentences.append("Caller used KYC or account-blocking threats.")
    if audio_flags.get("high_energy"):
        user_sentences.append("Voice tone sounded urgent or pressured.")
    if deepfake_flags:
        user_sentences.append("Voice authenticity appears uncertain.")

    if not user_sentences:
        user_sentences.append("No strong scam language detected in the call.")

    return VoiceExplanation(
        user_explanation=" ".join(user_sentences[:2]),
        analyst_explanations=analyst,
    )
