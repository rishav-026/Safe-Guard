from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from dateutil import parser as dt_parser

from ml.explain import build_explanations

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "processed"
ART_DIR = ROOT / "ml" / "artifacts"


@dataclass
class ModelBundle:
    xgb: Any
    iso_pipeline: Any
    feature_spec: Dict
    feature_columns: List[str]
    iso_min: float
    iso_max: float
    iso_behavior_cols: List[str]
    score_calibration: Optional[Dict]


DEFAULT_WEIGHTS = {"xgboost": 0.75, "anomaly": 0.25}
DEFAULT_BEHAVIOR_WEIGHT = 0.2
DEFAULT_THRESHOLDS = {"safe": 30.0, "caution": 70.0}


def _parse_timestamp(value) -> datetime:
    if isinstance(value, datetime):
        return value
    return dt_parser.parse(value)


def _normalize_weights(weights: Dict[str, float]) -> Dict[str, float]:
    total = sum(weights.values())
    if total <= 0:
        return DEFAULT_WEIGHTS.copy()
    return {k: v / total for k, v in weights.items()}


@lru_cache(maxsize=1)
def load_bundle() -> ModelBundle:
    with (DATA_DIR / "feature_spec.json").open("r", encoding="utf-8") as f:
        spec = json.load(f)
    with (ART_DIR / "feature_columns.json").open("r", encoding="utf-8") as f:
        feature_columns = json.load(f)
    with (ART_DIR / "isolation_meta.json").open("r", encoding="utf-8") as f:
        iso_meta = json.load(f)

    xgb_model = joblib.load(ART_DIR / "xgboost_model.pkl")
    iso_pipeline = joblib.load(ART_DIR / "isolation_forest.pkl")

    calibration_path = ART_DIR / "score_calibration.json"
    score_calibration = None
    if calibration_path.exists():
        with calibration_path.open("r", encoding="utf-8") as f:
            score_calibration = json.load(f)

    return ModelBundle(
        xgb=xgb_model,
        iso_pipeline=iso_pipeline,
        feature_spec=spec,
        feature_columns=feature_columns,
        iso_min=float(iso_meta["min_score"]),
        iso_max=float(iso_meta["max_score"]),
        iso_behavior_cols=iso_meta["behavior_cols"],
        score_calibration=score_calibration,
    )


def _build_feature_frame(txn: Dict, baseline: Dict, spec: Dict) -> Tuple[pd.DataFrame, Dict]:
    ts = _parse_timestamp(txn["timestamp"])
    hour = ts.hour
    day_of_week = ts.weekday()
    hour_bucket = "day" if 6 <= hour <= 22 else "night"

    baseline_avg = float(baseline.get("baseline_avg_amount", 0))
    baseline_std = float(baseline.get("baseline_std_amount", 1)) or 1.0
    baseline_hours = baseline.get("baseline_usual_hours", "day")
    baseline_region = baseline.get("baseline_usual_regions", "NA")
    primary_device = baseline.get("primary_device")

    amount = float(txn["amount"])
    amount_deviation = (amount - baseline_avg) / baseline_std

    if "distance_from_usual" in txn:
        distance_from_usual = float(txn["distance_from_usual"])
    else:
        distance_from_usual = 0 if txn["location_region"] == baseline_region else 600

    new_device = 1 if (primary_device and txn["device_id"] != primary_device) else int(txn.get("new_device", 0))

    phone_activity_type = txn.get("phone_activity_type", "none")
    phone_activity_recent = int(txn.get("phone_activity_recent", phone_activity_type != "none"))
    screen_sharing_detected = int(txn.get("screen_sharing_detected", 0))
    recent_call_duration_sec = float(txn.get("recent_call_duration_sec", 0))
    sms_keyword_flag = txn.get("sms_keyword_flag", "none")
    voice_risk_score = float(txn.get("voice_risk_score") or 0)
    deepfake_risk_score = float(txn.get("deepfake_risk_score") or 0)
    is_scam_call = int(txn.get("is_scam_call") or 0)
    behavior_risk_score = float(txn.get("behavior_risk_score") or 0)

    row = {
        "amount": amount,
        "amount_deviation": amount_deviation,
        "baseline_avg_amount": baseline_avg,
        "baseline_std_amount": baseline_std,
        "distance_from_usual": distance_from_usual,
        "hour": hour,
        "day_of_week": day_of_week,
        "new_device": int(new_device),
        "unusual_time": int(hour_bucket != baseline_hours),
        "phone_activity_recent": int(phone_activity_recent),
        "screen_sharing_detected": int(screen_sharing_detected),
        "merchant_category": txn.get("merchant_category", "UPI_P2P"),
        "location_region": txn.get("location_region", baseline_region),
        "phone_activity_type": phone_activity_type,
        "baseline_usual_hours": baseline_hours,
        "recent_call_duration_sec": recent_call_duration_sec,
        "sms_keyword_flag": sms_keyword_flag,
        "voice_risk_score": voice_risk_score,
        "deepfake_risk_score": deepfake_risk_score,
        "is_scam_call": is_scam_call,
        "behavior_risk_score": behavior_risk_score,
    }

    df = pd.DataFrame([row])
    for col, categories in spec["categories"].items():
        df[col] = pd.Categorical(df[col], categories=categories)

    numeric_cols = spec["numeric"] + spec["boolean"]
    df[numeric_cols] = df[numeric_cols].fillna(0)

    X_cat = pd.get_dummies(df[spec["categorical"]], prefix=spec["categorical"])
    X = pd.concat([df[numeric_cols], X_cat], axis=1)

    return X, row


def _align_features(X: pd.DataFrame, feature_columns: list) -> pd.DataFrame:
    return X.reindex(columns=feature_columns, fill_value=0)


def _normalize_anomaly(raw_score: float, min_score: float, max_score: float) -> float:
    if max_score - min_score <= 1e-6:
        return 0.0
    norm = (raw_score - min_score) / (max_score - min_score)
    return float(np.clip(norm, 0.0, 1.0))


def _apply_rules(prepared: Dict, txn: Dict) -> Tuple[float, List[Dict]]:
    rule_hits = []
    boost = 0.0

    if (
        prepared["unusual_time"] == 1
        and prepared["amount_deviation"] > 3
        and txn.get("phone_activity_type") == "kyc_call"
    ):
        rule_hits.append(
            {
                "rule_id": "kyc_night_large_amount",
                "description": "KYC call at night with large amount deviation.",
                "boost": 20,
            }
        )
        boost += 20

    if prepared["screen_sharing_detected"] == 1:
        rule_hits.append(
            {
                "rule_id": "screen_sharing_detected",
                "description": "Screen-sharing activity during transaction.",
                "boost": 15,
            }
        )
        boost += 15

    if prepared["recent_call_duration_sec"] >= 180 and txn.get("phone_activity_type") != "none":
        rule_hits.append(
            {
                "rule_id": "long_call_duration",
                "description": "Recent call duration unusually long.",
                "boost": 8,
            }
        )
        boost += 8

    if txn.get("sms_keyword_flag") in {"kyc", "otp", "bank"} and prepared["phone_activity_recent"] == 1:
        rule_hits.append(
            {
                "rule_id": "sms_keyword_risk",
                "description": "Suspicious SMS keyword detected.",
                "boost": 8,
            }
        )
        boost += 8

    if prepared["new_device"] == 1 and prepared["distance_from_usual"] > 500:
        rule_hits.append(
            {
                "rule_id": "new_device_new_region",
                "description": "New device from unusual region.",
                "boost": 6,
            }
        )
        boost += 6

    if prepared.get("voice_risk_score", 0) >= 80:
        rule_hits.append(
            {
                "rule_id": "voice_high_risk",
                "description": "High-risk call detected shortly before transaction.",
                "boost": 15,
            }
        )
        boost += 15

    if prepared.get("is_scam_call", 0) == 1 and prepared.get("amount_deviation", 0) > 2:
        rule_hits.append(
            {
                "rule_id": "scam_call_large_amount",
                "description": "Scam call combined with large amount deviation.",
                "boost": 12,
            }
        )
        boost += 12

    if prepared.get("deepfake_risk_score", 0) >= 60:
        rule_hits.append(
            {
                "rule_id": "deepfake_voice_risk",
                "description": "Deepfake voice risk detected.",
                "boost": 8,
            }
        )
        boost += 8

    if prepared.get("behavior_risk_score", 0) >= 80:
        rule_hits.append(
            {
                "rule_id": "behavior_high_risk",
                "description": "Behavioral biometrics indicate high-risk session patterns.",
                "boost": 12,
            }
        )
        boost += 12
    elif prepared.get("behavior_risk_score", 0) >= 60:
        rule_hits.append(
            {
                "rule_id": "behavior_medium_risk",
                "description": "Behavioral biometrics show unusual session behavior.",
                "boost": 6,
            }
        )
        boost += 6

    return boost, rule_hits


def _calibrate_risk(raw_score: float, calibration: Optional[Dict]) -> float:
    if not calibration:
        return raw_score
    p05 = float(os.getenv("RISK_SCORE_P05", calibration.get("p05", 0.0)))
    p_high_default = calibration.get("p99", calibration.get("p95", 1.0))
    p_high = float(os.getenv("RISK_SCORE_P95", p_high_default))
    if p_high - p05 <= 1e-6:
        return raw_score
    scaled = (raw_score - p05) / (p_high - p05)
    return float(np.clip(scaled, 0.0, 1.0))


def score_transaction(txn: Dict, baseline: Dict) -> Dict:
    bundle = load_bundle()
    X, prepared = _build_feature_frame(txn, baseline, bundle.feature_spec)
    X = _align_features(X, bundle.feature_columns)

    xgb_score = float(bundle.xgb.predict_proba(X)[:, 1][0])

    beh_values = [prepared[col] for col in bundle.iso_behavior_cols]
    beh_frame = pd.DataFrame([beh_values], columns=bundle.iso_behavior_cols)
    raw_anomaly = -float(bundle.iso_pipeline.decision_function(beh_frame)[0])
    anomaly_score = _normalize_anomaly(raw_anomaly, bundle.iso_min, bundle.iso_max)

    weights = {
        "xgboost": float(os.getenv("RISK_WEIGHT_XGB", DEFAULT_WEIGHTS["xgboost"])),
        "anomaly": float(os.getenv("RISK_WEIGHT_ANOMALY", DEFAULT_WEIGHTS["anomaly"])),
    }
    weights = _normalize_weights(weights)

    raw_score = weights["xgboost"] * xgb_score + weights["anomaly"] * anomaly_score
    calibrated = _calibrate_risk(raw_score, bundle.score_calibration)
    risk_score = 100.0 * calibrated

    behavior_score = float(txn.get("behavior_risk_score") or 0.0)
    if txn.get("behavior_risk_score") is not None:
        behavior_weight = float(os.getenv("RISK_WEIGHT_BEHAVIOR", DEFAULT_BEHAVIOR_WEIGHT))
        risk_score += behavior_weight * behavior_score

    rule_boost, rule_hits = _apply_rules(prepared, txn)
    risk_score = float(np.clip(risk_score + rule_boost, 0.0, 100.0))

    safe_threshold = float(os.getenv("RISK_THRESHOLD_SAFE", DEFAULT_THRESHOLDS["safe"]))
    caution_threshold = float(os.getenv("RISK_THRESHOLD_CAUTION", DEFAULT_THRESHOLDS["caution"]))

    if risk_score < safe_threshold:
        decision = "SAFE"
    elif risk_score < caution_threshold:
        decision = "CAUTION"
    else:
        decision = "BLOCK"

    explanations = build_explanations(
        bundle.xgb,
        X,
        bundle.feature_columns,
        baseline,
        {**txn, "timestamp": _parse_timestamp(txn["timestamp"])},
    )

    behavior_score = float(txn.get("behavior_risk_score") or 0.0)
    if behavior_score >= 70:
        behavior_note = "Your typing and navigation patterns look unusual for this payment."
        if behavior_note not in explanations.user_explanation:
            explanations.user_explanation = f"{explanations.user_explanation} {behavior_note}"
        explanations.analyst_explanations.append(
            {
                "feature": "behavior_risk_score",
                "contribution": behavior_score / 100.0,
                "impact": "high_positive" if behavior_score >= 85 else "medium_positive",
            }
        )

    behavior_contribs = txn.get("behavior_feature_contributions") or {}
    if behavior_contribs:
        top_features = sorted(
            behavior_contribs.items(),
            key=lambda item: abs(item[1]),
            reverse=True,
        )[:2]
        for feature, contribution in top_features:
            explanations.analyst_explanations.append(
                {
                    "feature": f"behavior_{feature}",
                    "contribution": float(contribution),
                    "impact": "high_positive" if contribution >= 12 else "medium_positive",
                }
            )

    if decision == "SAFE":
        recommended_action = "ALLOW"
        cool_off_seconds = 0
    elif decision == "CAUTION":
        recommended_action = "STEP_UP"
        cool_off_seconds = 30
    else:
        recommended_action = "BLOCK"
        cool_off_seconds = 120

    return {
        "risk_score": float(risk_score),
        "decision": decision,
        "xgboost_score": xgb_score,
        "anomaly_score": anomaly_score,
        "user_explanation": explanations.user_explanation,
        "analyst_explanations": explanations.analyst_explanations,
        "rule_hits": rule_hits,
        "recommended_action": recommended_action,
        "cool_off_seconds": cool_off_seconds,
        "voice_risk_score": prepared.get("voice_risk_score", 0.0),
        "is_scam_call": bool(prepared.get("is_scam_call", 0)),
        "deepfake_risk_score": prepared.get("deepfake_risk_score", 0.0),
        "behavior_risk_score": float(txn.get("behavior_risk_score") or 0.0),
        "behavior_feature_contributions": txn.get("behavior_feature_contributions"),
        "model_metadata": {
            "xgboost_version": "v1",
            "isolation_forest_version": "v1",
        },
    }
