from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List, Optional

import numpy as np
import shap


@dataclass
class Explanation:
    user_explanation: str
    analyst_explanations: List[Dict]


def _impact_label(value: float) -> str:
    abs_val = abs(value)
    if abs_val >= 0.6:
        return "high_positive" if value > 0 else "high_negative"
    if abs_val >= 0.3:
        return "medium_positive" if value > 0 else "medium_negative"
    return "low_positive" if value > 0 else "low_negative"


@lru_cache(maxsize=2)
def get_explainer(model) -> shap.TreeExplainer:
    return shap.TreeExplainer(model)


def _format_time(ts) -> str:
    return ts.strftime("%H:%M")


def _feature_sentence(
    feature: str,
    value: float,
    baseline: Dict,
    txn: Dict,
) -> Optional[str]:
    if feature == "amount_deviation":
        avg = baseline.get("baseline_avg_amount", 0) or 0
        if avg > 0:
            pct = ((txn["amount"] - avg) / avg) * 100
            pct = max(pct, 0)
            return f"Amount is {pct:.0f}% above your 30-day average."
        return "Amount is well above your typical level."
    if feature == "unusual_time" and value >= 0.5:
        return (
            f"Time is {_format_time(txn['timestamp'])}; your usual window is "
            f"{baseline.get('baseline_usual_hours', 'day')}."
        )
    if feature == "new_device" and value >= 0.5:
        return "Transaction initiated from a new device."
    if feature == "screen_sharing_detected" and value >= 0.5:
        return "Screen-sharing activity detected during the session."
    if feature == "recent_call_duration_sec" and value >= 180:
        return "Recent call duration was unusually long."
    if feature == "voice_risk_score" and value >= 70:
        return "Recent call voice analysis indicates high scam risk."
    if feature == "is_scam_call" and value >= 0.5:
        return "A recent call was flagged as a scam."
    if feature == "deepfake_risk_score" and value >= 50:
        return "Voice authenticity risk detected in the recent call."
    if feature == "distance_from_usual" and value > 0:
        return (
            f"Location deviates from your usual region "
            f"({baseline.get('baseline_usual_regions', 'NA')})."
        )
    if feature.startswith("phone_activity_type_") and value >= 0.5:
        tag = feature.split("phone_activity_type_", 1)[1]
        if tag == "kyc_call":
            return "Recent phone activity suggests a KYC-related call."
        if tag == "unknown_call":
            return "Recent phone activity includes an unknown call."
        if tag == "otp_request":
            return "Recent OTP-related phone activity detected."
    if feature == "phone_activity_recent" and value >= 0.5:
        return "Recent phone or SMS activity detected."
    if feature.startswith("sms_keyword_flag_") and value >= 0.5:
        keyword = feature.split("sms_keyword_flag_", 1)[1].replace("_", " ")
        if keyword == "kyc":
            return "Recent SMS mentions KYC-related keywords."
        if keyword == "otp":
            return "Recent SMS mentions OTP-related keywords."
        if keyword == "bank":
            return "Recent SMS references a bank alert."
        if keyword == "upi":
            return "Recent SMS references UPI activity."
        if keyword == "loan":
            return "Recent SMS references a loan or credit message."
    return None


def build_explanations(
    model,
    feature_vector,
    feature_columns: List[str],
    baseline: Dict,
    txn: Dict,
    max_features: int = 3,
) -> Explanation:
    try:
        explainer = get_explainer(model)
        shap_values = explainer.shap_values(feature_vector)
        if isinstance(shap_values, list):
            shap_values = shap_values[1]
        shap_values = np.array(shap_values).reshape(-1)
    except Exception:
        shap_values = np.zeros(len(feature_columns))

    values = feature_vector.iloc[0].values
    contributions = list(zip(feature_columns, values, shap_values))
    contributions.sort(key=lambda x: abs(x[2]), reverse=True)

    analyst_explanations = []
    user_sentences = []
    for feature, value, contribution in contributions[: max_features + 2]:
        analyst_explanations.append(
            {
                "feature": feature,
                "contribution": float(contribution),
                "impact": _impact_label(float(contribution)),
            }
        )
        sentence = _feature_sentence(feature, float(value), baseline, txn)
        if sentence and sentence not in user_sentences:
            user_sentences.append(sentence)
        if len(user_sentences) >= max_features:
            break

    if not user_sentences:
        user_sentences.append("Risk signals detected based on your recent behavior profile.")

    user_explanation = " ".join(user_sentences[:max_features])
    return Explanation(user_explanation=user_explanation, analyst_explanations=analyst_explanations)
