from __future__ import annotations

import base64
import os
import uuid
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.models import (
    AdminMetricsResponse,
    CancelTransactionRequest,
    CancelTransactionResponse,
    ScoreTransactionRequest,
    ScoreTransactionResponse,
    StepUpRequest,
    StepUpResponse,
    UserProfileResponse,
    VoiceAnalyzeResponse,
    VoiceCallSummaryResponse,
)
from typing import Optional

from backend.services.risk_service import RiskService
from backend.services.voice_service import voice_service
from backend.behavior.router import router as behavior_router

app = FastAPI(title="GuardianShield API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(behavior_router)

risk_service: Optional[RiskService] = None


@app.on_event("startup")
def startup_event() -> None:
    global risk_service
    os.environ.setdefault("RISK_THRESHOLD_SAFE", str(settings.risk_threshold_safe))
    os.environ.setdefault("RISK_THRESHOLD_CAUTION", str(settings.risk_threshold_caution))
    os.environ.setdefault("RISK_WEIGHT_XGB", str(settings.risk_weight_xgb))
    os.environ.setdefault("RISK_WEIGHT_ANOMALY", str(settings.risk_weight_anomaly))
    os.environ.setdefault("RISK_WEIGHT_BEHAVIOR", str(settings.risk_weight_behavior))
    risk_service = RiskService()


@app.post("/score-transaction", response_model=ScoreTransactionResponse)
def score_transaction(payload: ScoreTransactionRequest) -> ScoreTransactionResponse:
    if risk_service is None:
        raise HTTPException(status_code=500, detail="Risk service not initialized")
    result = risk_service.score(payload.model_dump())
    return ScoreTransactionResponse(
        transaction_id=result["transaction_id"],
        risk_score=result["risk_score"],
        decision=result["decision"],
        user_explanation=result["user_explanation"],
        analyst_explanations=result["analyst_explanations"],
        rule_hits=result["rule_hits"],
        recommended_action=result["recommended_action"],
        cool_off_seconds=result["cool_off_seconds"],
        refund_grace_seconds=result["refund_grace_seconds"],
        refund_expires_at=result["refund_expires_at"],
        interrupt_message=result["interrupt_message"],
        voice_risk_score=result.get("voice_risk_score"),
        is_scam_call=result.get("is_scam_call"),
        deepfake_risk_score=result.get("deepfake_risk_score"),
        call_id=result.get("call_id"),
        behavior_risk_score=result.get("behavior_risk_score"),
        behavior_feature_contributions=result.get("behavior_feature_contributions"),
        model_metadata=result["model_metadata"],
    )


@app.get("/user-profile/{user_id}", response_model=UserProfileResponse)
def user_profile(user_id: str) -> UserProfileResponse:
    if risk_service is None:
        raise HTTPException(status_code=500, detail="Risk service not initialized")
    profile = risk_service.get_user_profile(user_id)
    return UserProfileResponse(**profile)


@app.get("/admin/metrics", response_model=AdminMetricsResponse)
def admin_metrics() -> AdminMetricsResponse:
    if risk_service is None:
        raise HTTPException(status_code=500, detail="Risk service not initialized")
    metrics = risk_service.get_admin_metrics()
    return AdminMetricsResponse(**metrics)


@app.post("/step-up/verify", response_model=StepUpResponse)
def step_up_verify(payload: StepUpRequest) -> StepUpResponse:
    otp = payload.otp.strip()
    approved = otp.isdigit() and len(otp) >= 4
    if approved:
        return StepUpResponse(approved=True, message="Step-up verification successful.")
    return StepUpResponse(approved=False, message="Invalid OTP. Please retry.")


@app.post("/voice/analyze-call", response_model=VoiceAnalyzeResponse)
async def analyze_call(request: Request) -> VoiceAnalyzeResponse:
    content_type = request.headers.get("content-type", "")
    audio_file = None
    audio_base64 = None
    language_hint = None
    name_hint = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        audio_file = form.get("audio_file")
        language_hint = form.get("language_hint")
        transcript_override = form.get("transcript_override")
        if audio_file is not None and hasattr(audio_file, "filename"):
            name_hint = audio_file.filename
    else:
        try:
            body = await request.json()
            audio_base64 = body.get("audio_base64")
            language_hint = body.get("language_hint")
            transcript_override = body.get("transcript_override")
        except Exception:
            audio_base64 = None
            transcript_override = None

    if audio_file is None and audio_base64 is None:
        raise HTTPException(status_code=400, detail="Provide audio_file or audio_base64.")

    if audio_file is not None and hasattr(audio_file, "read"):
        ext = os.path.splitext(getattr(audio_file, "filename", "") or "")[1] or ".wav"
        file_path = voice_service.storage_dir / f"{uuid.uuid4()}{ext}"
        contents = await audio_file.read()
        file_path.write_bytes(contents)
    else:
        file_path = voice_service.storage_dir / f"{uuid.uuid4()}.wav"
        file_path.write_bytes(base64.b64decode(audio_base64))

    record = voice_service.analyze_audio_file(
        str(file_path),
        language_hint=language_hint,
        name_hint=name_hint,
        transcript_override=transcript_override,
    )
    return VoiceAnalyzeResponse(
        call_id=record["call_id"],
        voice_risk_score=record["voice_risk_score"],
        is_scam_call=record["is_scam_call"],
        deepfake_risk_score=record["deepfake_risk_score"],
        user_explanation=record["user_explanation"],
        analyst_explanations=record["analyst_explanations"],
        transcript=record["transcript"],
        scam_type=record["scam_type"],
    )


@app.get("/voice/call-summary/{call_id}", response_model=VoiceCallSummaryResponse)
def call_summary(call_id: str) -> VoiceCallSummaryResponse:
    record = voice_service.get_call(call_id)
    if not record:
        raise HTTPException(status_code=404, detail="Call not found")
    return VoiceCallSummaryResponse(
        call_id=record["call_id"],
        timestamp=record["timestamp"],
        voice_risk_score=record["voice_risk_score"],
        is_scam_call=record["is_scam_call"],
        deepfake_risk_score=record["deepfake_risk_score"],
        transcript=record["transcript"],
        scam_type=record["scam_type"],
    )


@app.get("/voice/recent-calls", response_model=list[VoiceCallSummaryResponse])
def recent_calls() -> list[VoiceCallSummaryResponse]:
    calls = voice_service.list_calls()
    return [
        VoiceCallSummaryResponse(
            call_id=record["call_id"],
            timestamp=record["timestamp"],
            voice_risk_score=record["voice_risk_score"],
            is_scam_call=record["is_scam_call"],
            deepfake_risk_score=record["deepfake_risk_score"],
            transcript=record["transcript"],
            scam_type=record["scam_type"],
        )
        for record in calls
    ]


@app.post("/transaction/cancel", response_model=CancelTransactionResponse)
def cancel_transaction(payload: CancelTransactionRequest) -> CancelTransactionResponse:
    if risk_service is None:
        raise HTTPException(status_code=500, detail="Risk service not initialized")
    result = risk_service.cancel_transaction(payload.transaction_id)
    return CancelTransactionResponse(**result)


@app.websocket("/ws/risk-stream")
async def risk_stream(ws: WebSocket) -> None:
    await ws.accept()
    if risk_service is None:
        await ws.close(code=1011)
        return
    try:
        while True:
            message = await ws.receive_json()
            txn = message.get("transaction") or message
            if "timestamp" not in txn:
                txn["timestamp"] = datetime.now(timezone.utc).isoformat()
            result = risk_service.score(txn)
            await ws.send_json(result)
    except WebSocketDisconnect:
        return
