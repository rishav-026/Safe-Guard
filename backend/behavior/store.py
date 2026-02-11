from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Tuple

from backend.behavior.models import BehaviorEvent


class BehaviorStore:
    def __init__(self, max_events_per_session: int = 2000) -> None:
        self.sessions: Dict[str, Dict] = {}
        self.events: Dict[str, List[BehaviorEvent]] = defaultdict(list)
        self.session_features: Dict[str, Dict] = {}
        self.session_scores: Dict[str, float] = {}
        self.session_contributions: Dict[str, Dict] = {}
        self.max_events_per_session = max_events_per_session

    def add_session(self, session_id: str, user_id: str) -> None:
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                "session_id": session_id,
                "user_id": user_id,
                "created_at": datetime.utcnow(),
            }

    def add_events(self, session_id: str, user_id: str, events: List[BehaviorEvent]) -> None:
        self.add_session(session_id, user_id)
        bucket = self.events[session_id]
        bucket.extend(events)
        if len(bucket) > self.max_events_per_session:
            self.events[session_id] = bucket[-self.max_events_per_session :]

    def get_events(self, session_id: str) -> List[BehaviorEvent]:
        return self.events.get(session_id, [])

    def get_session(self, session_id: str) -> Dict | None:
        return self.sessions.get(session_id)

    def session_summary(self, session_id: str) -> Tuple[Dict, int]:
        session = self.sessions.get(session_id) or {}
        count = len(self.events.get(session_id, []))
        return session, count

    def set_session_score(
        self,
        session_id: str,
        features: Dict,
        risk_score: float,
        contributions: Dict,
    ) -> None:
        self.session_features[session_id] = features
        self.session_scores[session_id] = risk_score
        self.session_contributions[session_id] = contributions

    def get_session_score(self, session_id: str) -> Dict | None:
        if session_id not in self.session_scores:
            return None
        return {
            "behavior_risk_score": self.session_scores.get(session_id),
            "features": self.session_features.get(session_id, {}),
            "feature_contributions": self.session_contributions.get(session_id, {}),
        }
