from __future__ import annotations

from statistics import mean, pstdev
from typing import Dict, List

from backend.behavior.models import BehaviorEvent


DEFAULT_FEATURES: Dict[str, float] = {
    "key_dwell_ms_mean": 0.0,
    "key_dwell_ms_std": 0.0,
    "key_latency_ms_mean": 0.0,
    "key_latency_ms_std": 0.0,
    "backspace_rate": 0.0,
    "edit_count": 0.0,
    "mouse_speed_mean": 0.0,
    "mouse_speed_std": 0.0,
    "scroll_count": 0.0,
    "scroll_reversal_count": 0.0,
    "focus_loss_count": 0.0,
    "focus_loss_ms": 0.0,
    "idle_pause_ms": 0.0,
    "time_to_submit_ms": 0.0,
    "total_events": 0.0,
}


def _safe_mean(values: List[float]) -> float:
    if not values:
        return 0.0
    return float(mean(values))


def _safe_std(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    return float(pstdev(values))


def compute_behavior_features(events: List[BehaviorEvent]) -> Dict[str, float]:
    if not events:
        return DEFAULT_FEATURES.copy()

    events_sorted = sorted(events, key=lambda e: e.timestamp)
    start_ts = events_sorted[0].timestamp
    end_ts = events_sorted[-1].timestamp

    key_dwell = []
    key_latency = []
    backspace_count = 0
    edit_count = 0

    mouse_speeds = []

    scroll_count = 0
    scroll_reversal_count = 0
    last_scroll_dir = None

    focus_loss_count = 0
    focus_loss_ms = 0.0
    focus_lost_at = None

    idle_pause_ms = 0.0
    submit_ts = None

    prev_ts = start_ts

    for event in events_sorted:
        if event.timestamp and prev_ts:
            gap_ms = (event.timestamp - prev_ts).total_seconds() * 1000.0
            if gap_ms > 1500:
                idle_pause_ms += gap_ms
            prev_ts = event.timestamp

        if event.event_type == "key":
            dwell_ms = float(event.payload.get("dwell_ms", 0.0) or 0.0)
            latency_ms = float(event.payload.get("latency_ms", 0.0) or 0.0)
            key_dwell.append(dwell_ms)
            if latency_ms > 0:
                key_latency.append(latency_ms)
            if event.payload.get("is_backspace"):
                backspace_count += 1
        elif event.event_type == "field_edit":
            edit_count += 1
        elif event.event_type == "mouse_move":
            speed = float(event.payload.get("speed", 0.0) or 0.0)
            if speed > 0:
                mouse_speeds.append(speed)
        elif event.event_type == "scroll":
            scroll_count += 1
            direction = event.payload.get("direction")
            if last_scroll_dir and direction and direction != last_scroll_dir:
                scroll_reversal_count += 1
            if direction:
                last_scroll_dir = direction
        elif event.event_type == "focus_change":
            focused = bool(event.payload.get("focused", True))
            if not focused:
                focus_loss_count += 1
                focus_lost_at = event.timestamp
            elif focus_lost_at is not None:
                focus_loss_ms += (event.timestamp - focus_lost_at).total_seconds() * 1000.0
                focus_lost_at = None
        elif event.event_type == "submit":
            submit_ts = event.timestamp

    if focus_lost_at is not None:
        focus_loss_ms += (end_ts - focus_lost_at).total_seconds() * 1000.0

    time_to_submit_ms = 0.0
    if submit_ts is not None:
        time_to_submit_ms = (submit_ts - start_ts).total_seconds() * 1000.0
    else:
        time_to_submit_ms = (end_ts - start_ts).total_seconds() * 1000.0

    total_keys = len(key_dwell)
    backspace_rate = (backspace_count / total_keys) if total_keys else 0.0

    return {
        "key_dwell_ms_mean": _safe_mean(key_dwell),
        "key_dwell_ms_std": _safe_std(key_dwell),
        "key_latency_ms_mean": _safe_mean(key_latency),
        "key_latency_ms_std": _safe_std(key_latency),
        "backspace_rate": backspace_rate,
        "edit_count": float(edit_count),
        "mouse_speed_mean": _safe_mean(mouse_speeds),
        "mouse_speed_std": _safe_std(mouse_speeds),
        "scroll_count": float(scroll_count),
        "scroll_reversal_count": float(scroll_reversal_count),
        "focus_loss_count": float(focus_loss_count),
        "focus_loss_ms": float(focus_loss_ms),
        "idle_pause_ms": float(idle_pause_ms),
        "time_to_submit_ms": float(time_to_submit_ms),
        "total_events": float(len(events_sorted)),
    }
