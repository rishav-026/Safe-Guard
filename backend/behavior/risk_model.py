from __future__ import annotations

from statistics import mean, pstdev
from typing import Dict, List, Tuple


DEFAULT_BASELINES: Dict[str, Tuple[float, float]] = {
    "key_dwell_ms_mean": (140.0, 40.0),
    "key_latency_ms_mean": (220.0, 90.0),
    "backspace_rate": (0.06, 0.04),
    "edit_count": (2.0, 1.5),
    "mouse_speed_mean": (0.8, 0.4),
    "mouse_speed_std": (0.35, 0.2),
    "scroll_reversal_count": (1.0, 1.0),
    "focus_loss_count": (0.5, 0.7),
    "focus_loss_ms": (1800.0, 1600.0),
    "idle_pause_ms": (1200.0, 1500.0),
    "time_to_submit_ms": (9000.0, 6000.0),
}

RISK_WEIGHTS: Dict[str, float] = {
    "backspace_rate": 0.18,
    "focus_loss_ms": 0.18,
    "focus_loss_count": 0.08,
    "key_latency_ms_mean": 0.10,
    "key_dwell_ms_mean": 0.05,
    "mouse_speed_std": 0.10,
    "scroll_reversal_count": 0.05,
    "idle_pause_ms": 0.12,
    "time_to_submit_ms": 0.14,
}


def _positive_deviation(value: float, baseline: Tuple[float, float]) -> float:
    mean_val, std_val = baseline
    if std_val <= 1e-6:
        return 1.0 if value > mean_val else 0.0
    z = (value - mean_val) / std_val
    if z <= 0:
        return 0.0
    return min(z / 3.0, 1.0)


def _compute_baseline(history: List[Dict[str, float]]) -> Dict[str, Tuple[float, float]]:
    baseline: Dict[str, Tuple[float, float]] = {}
    if len(history) < 3:
        return DEFAULT_BASELINES.copy()

    for feature in DEFAULT_BASELINES.keys():
        values = [session.get(feature, DEFAULT_BASELINES[feature][0]) for session in history]
        baseline[feature] = (float(mean(values)), float(pstdev(values) or DEFAULT_BASELINES[feature][1]))
    return baseline


class BehavioralRiskModel:
    def __init__(self, history_limit: int = 20) -> None:
        self.history_limit = history_limit
        self.user_history: Dict[str, List[Dict[str, float]]] = {}

    def load(self) -> None:
        return None

    def score(self, user_id: str, features: Dict[str, float]) -> Tuple[float, Dict[str, float]]:
        history = self.user_history.get(user_id, [])
        baseline = _compute_baseline(history)

        contributions: Dict[str, float] = {}
        weighted_sum = 0.0
        weight_total = 0.0

        for feature, weight in RISK_WEIGHTS.items():
            base = baseline.get(feature, DEFAULT_BASELINES[feature])
            deviation = _positive_deviation(float(features.get(feature, 0.0)), base)
            contribution = weight * deviation * 100.0
            contributions[feature] = float(contribution)
            weighted_sum += contribution
            weight_total += weight

        risk_score = weighted_sum / max(weight_total, 1.0)

        # Pattern boosts for suspicious behavior
        if features.get("focus_loss_count", 0) >= 3 and features.get("backspace_rate", 0) >= 0.15:
            risk_score += 10.0
            contributions["pattern_focus_backspace"] = 10.0
        if features.get("idle_pause_ms", 0) >= 8000 and features.get("time_to_submit_ms", 0) >= 30000:
            risk_score += 8.0
            contributions["pattern_long_idle"] = 8.0
        if features.get("mouse_speed_std", 0) >= 1.2 and features.get("scroll_reversal_count", 0) >= 6:
            risk_score += 6.0
            contributions["pattern_erratic_navigation"] = 6.0

        risk_score = max(0.0, min(risk_score, 100.0))

        # Update baseline history
        history.append(features)
        if len(history) > self.history_limit:
            history = history[-self.history_limit :]
        self.user_history[user_id] = history

        return float(risk_score), contributions
