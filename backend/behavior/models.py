from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class BehaviorEvent(BaseModel):
    event_type: str
    timestamp: datetime
    payload: Dict[str, Any] = Field(default_factory=dict)


class SessionEventsRequest(BaseModel):
    session_id: str
    user_id: str
    events: List[BehaviorEvent]


class ScoreSessionRequest(BaseModel):
    session_id: str


class BehaviorScoreResponse(BaseModel):
    session_id: str
    behavior_risk_score: float
    feature_contributions: Dict[str, float]
    features: Dict[str, float]


class SessionSummaryResponse(BaseModel):
    session_id: str
    user_id: str
    created_at: datetime
    event_count: int
