from __future__ import annotations

from typing import Dict

from backend.behavior.feature_engineering import compute_behavior_features
from backend.behavior.models import BehaviorEvent
from backend.behavior.risk_model import BehavioralRiskModel
from backend.behavior.store import BehaviorStore


class BehaviorService:
    def __init__(self) -> None:
        self.store = BehaviorStore()
        self.model = BehavioralRiskModel()
        self.model.load()

    def ingest_events(self, session_id: str, user_id: str, events: list[BehaviorEvent]) -> None:
        self.store.add_events(session_id, user_id, events)

    def score_session(self, session_id: str, user_id: str | None = None) -> Dict:
        session = self.store.get_session(session_id)
        if not session:
            return {
                "session_id": session_id,
                "user_id": user_id or "unknown",
                "behavior_risk_score": 0.0,
                "features": {},
                "feature_contributions": {},
            }

        resolved_user = user_id or session.get("user_id", "unknown")
        events = self.store.get_events(session_id)
        features = compute_behavior_features(events)
        risk_score, contributions = self.model.score(str(resolved_user), features)
        self.store.set_session_score(session_id, features, risk_score, contributions)

        return {
            "session_id": session_id,
            "user_id": resolved_user,
            "behavior_risk_score": risk_score,
            "features": features,
            "feature_contributions": contributions,
        }

    def session_summary(self, session_id: str) -> Dict:
        session, count = self.store.session_summary(session_id)
        created_at = session.get("created_at")
        if created_at is None:
            from datetime import datetime

            created_at = datetime.utcnow()
        return {
            "session_id": session.get("session_id", session_id),
            "user_id": session.get("user_id", "unknown"),
            "created_at": created_at,
            "event_count": count,
        }

    def get_cached_score(self, session_id: str) -> Dict | None:
        cached = self.store.get_session_score(session_id)
        if cached:
            return {"session_id": session_id, **cached}
        return None


behavior_service = BehaviorService()
