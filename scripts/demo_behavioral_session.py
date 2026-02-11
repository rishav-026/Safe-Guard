from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from urllib import request

BASE_URL = "http://localhost:8000"


def _post(path: str, payload: dict) -> dict:
    req = request.Request(
        f"{BASE_URL}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_events(normal: bool) -> list[dict]:
    now = datetime.now(timezone.utc)
    events: list[dict] = []

    dwell = 120 if normal else 220
    latency = 180 if normal else 520
    backspace_every = 20 if normal else 3

    for i in range(40):
        ts = now + timedelta(milliseconds=i * latency)
        events.append(
            {
                "event_type": "key",
                "timestamp": ts.isoformat(),
                "payload": {
                    "field": "amount",
                    "dwell_ms": dwell,
                    "latency_ms": latency,
                    "is_backspace": i % backspace_every == 0,
                },
            }
        )

    # Mouse movement
    for i in range(20):
        ts = now + timedelta(milliseconds=300 + i * 120)
        speed = 0.6 + (0.05 * i) if normal else 2.0 + (0.4 * ((-1) ** i))
        events.append(
            {
                "event_type": "mouse_move",
                "timestamp": ts.isoformat(),
                "payload": {
                    "distance": 20 + i,
                    "duration_ms": 120,
                    "speed": speed,
                },
            }
        )

    # Scroll behavior
    for i in range(6 if normal else 16):
        ts = now + timedelta(milliseconds=1200 + i * 160)
        direction = "down" if (i % 2 == 0) else "up"
        events.append(
            {
                "event_type": "scroll",
                "timestamp": ts.isoformat(),
                "payload": {
                    "delta": 120 if direction == "down" else -120,
                    "direction": direction,
                },
            }
        )

    # Focus loss events
    if normal:
        blur_ts = now + timedelta(seconds=6)
        focus_ts = blur_ts + timedelta(seconds=1)
    else:
        blur_ts = now + timedelta(seconds=8)
        focus_ts = blur_ts + timedelta(seconds=10)

    events.append(
        {
            "event_type": "focus_change",
            "timestamp": blur_ts.isoformat(),
            "payload": {"focused": False},
        }
    )
    events.append(
        {
            "event_type": "focus_change",
            "timestamp": focus_ts.isoformat(),
            "payload": {"focused": True},
        }
    )

    # Edit events
    for i in range(2 if normal else 8):
        ts = now + timedelta(milliseconds=500 + i * 250)
        events.append(
            {
                "event_type": "field_edit",
                "timestamp": ts.isoformat(),
                "payload": {"field": "amount"},
            }
        )

    # Submit event
    submit_delay = 12 if normal else 45
    submit_ts = now + timedelta(seconds=submit_delay)
    events.append(
        {
            "event_type": "submit",
            "timestamp": submit_ts.isoformat(),
            "payload": {},
        }
    )

    return events


def run_demo(normal: bool) -> None:
    session_id = str(uuid.uuid4())
    user_id = "u00042"
    events = build_events(normal)
    _post(
        "/behavior/session-events",
        {"session_id": session_id, "user_id": user_id, "events": events},
    )
    score = _post("/behavior/score-session", {"session_id": session_id})

    txn = {
        "user_id": user_id,
        "amount": 1200 if normal else 38000,
        "currency": "INR",
        "merchant_category": "UPI_P2P",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "device_id": "dev_u00042_0" if normal else "dev_u00042_9",
        "location_region": "BLR",
        "session_id": session_id,
        "phone_activity_recent": False,
        "phone_activity_type": "none",
    }
    decision = _post("/score-transaction", txn)

    label = "NORMAL" if normal else "COERCED"
    print(f"{label} session {session_id}")
    print(f"Behavior risk: {score['behavior_risk_score']:.1f}")
    print(f"Decision: {decision['decision']} (risk {decision['risk_score']:.1f})")
    print("-")


if __name__ == "__main__":
    run_demo(normal=True)
    run_demo(normal=False)
