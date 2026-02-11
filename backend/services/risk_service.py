from __future__ import annotations

import json
import random
import uuid
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict

import pandas as pd
from dateutil import parser as dt_parser

from backend.config import settings
from backend.behavior.service import behavior_service
from backend.services.voice_service import voice_service
from ml import risk_engine


class RiskService:
    def __init__(self) -> None:
        self.data_dir = Path(settings.data_dir)
        self.baselines = self._load_baselines()
        self.recent = deque(maxlen=300)
        self.metrics = self._load_metrics()
        self.pending: Dict[str, Dict] = {}

    def _load_baselines(self) -> Dict[str, Dict]:
        path = self.data_dir / "user_baselines.csv"
        if not path.exists():
            return {}
        df = pd.read_csv(path)
        return {row.user_id: row._asdict() for row in df.itertuples(index=False)}

    def _load_metrics(self) -> Dict:
        path = Path("ml/artifacts/metrics.json")
        if not path.exists():
            return {}
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _simulate_baseline(self, user_id: str) -> Dict:
        seed = abs(hash(user_id)) % (2**32)
        rng = random.Random(seed)
        avg = rng.uniform(800, 6000)
        std = avg * rng.uniform(0.35, 0.7)
        usual_hours = rng.choice(["day", "night"])
        region = rng.choice(["BLR", "MUM", "DEL", "HYD", "CHE", "PUN"])
        return {
            "user_id": user_id,
            "baseline_avg_amount": avg,
            "baseline_std_amount": std,
            "baseline_usual_hours": usual_hours,
            "baseline_usual_regions": region,
            "primary_device": f"dev_{user_id}_0",
        }

    def get_baseline(self, user_id: str) -> Dict:
        return self.baselines.get(user_id) or self._simulate_baseline(user_id)

    def _normalize_payload(self, payload: Dict) -> Dict:
        if isinstance(payload.get("timestamp"), str):
            payload["timestamp"] = dt_parser.parse(payload["timestamp"])
        if payload.get("call_in_progress"):
            payload["phone_activity_recent"] = True
            if payload.get("phone_activity_type") == "none":
                payload["phone_activity_type"] = "unknown_call"
        session_id = payload.get("session_id")
        if session_id:
            behavior = behavior_service.score_session(session_id, payload.get("user_id"))
            payload["behavior_risk_score"] = behavior.get("behavior_risk_score", 0.0)
            payload["behavior_feature_contributions"] = behavior.get("feature_contributions", {})
        # Attach VoiceShield signals from recent call
        recent_call_id = payload.get("recent_call_id")
        if recent_call_id:
            call_record = voice_service.get_call(recent_call_id)
            if call_record:
                call_time = dt_parser.parse(call_record["timestamp"])
                window = timedelta(minutes=settings.voice_call_window_minutes)
                if datetime.now(timezone.utc) - call_time <= window:
                    payload["voice_risk_score"] = call_record["voice_risk_score"]
                    payload["is_scam_call"] = call_record["is_scam_call"]
                    payload["deepfake_risk_score"] = call_record["deepfake_risk_score"]
                    payload["phone_activity_recent"] = True
                    payload["phone_activity_type"] = payload.get("phone_activity_type", "unknown_call")
                    payload["call_id"] = recent_call_id
        return payload

    def _register_refund_window(self, txn_id: str, seconds: int) -> str | None:
        if seconds <= 0:
            return None
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=seconds)
        self.pending[txn_id] = {"expires_at": expires_at, "status": "PENDING"}
        return expires_at.isoformat()

    def cancel_transaction(self, transaction_id: str) -> Dict:
        record = self.pending.get(transaction_id)
        if not record:
            return {"cancelled": False, "message": "Transaction not found or not cancellable."}
        if record["status"] != "PENDING":
            return {"cancelled": False, "message": "Transaction already finalized."}
        if datetime.now(timezone.utc) > record["expires_at"]:
            record["status"] = "EXPIRED"
            return {"cancelled": False, "message": "Grace period expired."}
        record["status"] = "CANCELLED"
        return {"cancelled": True, "message": "Transaction cancelled within grace period."}

    def score(self, payload: Dict) -> Dict:
        payload = self._normalize_payload(payload)
        baseline = self.get_baseline(payload["user_id"])
        result = risk_engine.score_transaction(payload, baseline)
        txn_id = payload.get("transaction_id") or str(uuid.uuid4())

        refund_grace_seconds = 60 if result["decision"] == "CAUTION" else 0
        refund_expires_at = self._register_refund_window(txn_id, refund_grace_seconds)
        interrupt_message = None
        if result["decision"] == "BLOCK":
            interrupt_message = "Transaction blocked due to high scam risk. Contact your bank."
        elif result["decision"] == "CAUTION":
            interrupt_message = "Potential scam detected. Please verify and wait before proceeding."

        record = {
            "transaction_id": txn_id,
            "user_id": payload["user_id"],
            "amount": payload["amount"],
            "timestamp": payload["timestamp"].isoformat(),
            "location_region": payload["location_region"],
            "session_id": payload.get("session_id"),
            "decision": result["decision"],
            "risk_score": round(result["risk_score"], 2),
            "recommended_action": result["recommended_action"],
            "refund_grace_seconds": refund_grace_seconds,
            "voice_risk_score": result.get("voice_risk_score"),
            "behavior_risk_score": result.get("behavior_risk_score"),
            "call_id": payload.get("call_id"),
            "label": payload.get("label"),
        }
        self.recent.appendleft(record)
        return {
            **result,
            "transaction_id": txn_id,
            "refund_grace_seconds": refund_grace_seconds,
            "refund_expires_at": refund_expires_at,
            "interrupt_message": interrupt_message,
            "call_id": payload.get("call_id"),
        }

    def get_user_profile(self, user_id: str) -> Dict:
        baseline = self.get_baseline(user_id)
        recent_txn = [r for r in self.recent if r["user_id"] == user_id][:10]
        return {
            "user_id": user_id,
            "baseline": baseline,
            "recent_transactions": recent_txn,
        }

    def get_admin_metrics(self) -> Dict:
        response = {
            "validation_metrics": self.metrics.get("validation"),
            "test_metrics": self.metrics.get("test"),
            "confusion_matrix": None,
            "recent_transactions": list(self.recent)[:50],
        }
        if self.metrics.get("test"):
            response["confusion_matrix"] = self.metrics["test"].get("confusion_matrix")
        return response
