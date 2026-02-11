from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException

from backend.behavior.models import (
    BehaviorScoreResponse,
    ScoreSessionRequest,
    SessionEventsRequest,
    SessionSummaryResponse,
)
from backend.behavior.service import behavior_service

router = APIRouter(prefix="/behavior", tags=["behavior"])


@router.post("/session-events", response_model=SessionSummaryResponse)
async def session_events(payload: SessionEventsRequest) -> SessionSummaryResponse:
    behavior_service.ingest_events(payload.session_id, payload.user_id, payload.events)
    summary = behavior_service.session_summary(payload.session_id)
    return SessionSummaryResponse(**summary)


@router.post("/score-session", response_model=BehaviorScoreResponse)
async def score_session(
    session_id: str | None = None,
    payload: ScoreSessionRequest | None = Body(default=None),
) -> BehaviorScoreResponse:
    resolved_session = payload.session_id if payload else session_id
    if not resolved_session:
        raise HTTPException(status_code=400, detail="session_id is required")
    cached = behavior_service.get_cached_score(resolved_session)
    if cached:
        return BehaviorScoreResponse(**cached)
    result = behavior_service.score_session(resolved_session)
    return BehaviorScoreResponse(**result)
