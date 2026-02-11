from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field, ConfigDict


class ScoreTransactionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: str
    amount: float
    currency: str = "INR"
    merchant_category: str = "UPI_P2P"
    timestamp: datetime
    device_id: str
    location_region: str
    phone_activity_recent: bool = False
    phone_activity_type: str = "none"
    screen_sharing_detected: bool = False
    recent_call_duration_sec: int = 0
    sms_keyword_flag: str = "none"
    call_in_progress: bool = False
    session_id: Optional[str] = None
    recent_call_id: Optional[str] = None
    voice_risk_score: Optional[float] = None
    is_scam_call: Optional[bool] = None
    deepfake_risk_score: Optional[float] = None


class AnalystExplanation(BaseModel):
    feature: str
    contribution: float
    impact: str


class ModelMetadata(BaseModel):
    xgboost_version: str
    isolation_forest_version: str


class RuleHit(BaseModel):
    rule_id: str
    description: str
    boost: float


class ScoreTransactionResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    transaction_id: str
    risk_score: float
    decision: str
    user_explanation: str
    analyst_explanations: List[AnalystExplanation]
    rule_hits: List[RuleHit]
    recommended_action: str
    cool_off_seconds: int
    refund_grace_seconds: int
    refund_expires_at: Optional[str] = None
    model_metadata: ModelMetadata
    interrupt_message: Optional[str] = None
    voice_risk_score: Optional[float] = None
    is_scam_call: Optional[bool] = None
    deepfake_risk_score: Optional[float] = None
    call_id: Optional[str] = None
    behavior_risk_score: Optional[float] = None
    behavior_feature_contributions: Optional[Dict[str, float]] = None


class StepUpRequest(BaseModel):
    user_id: str
    otp: str = Field(min_length=4, max_length=8)


class StepUpResponse(BaseModel):
    approved: bool
    message: str


class CancelTransactionRequest(BaseModel):
    transaction_id: str


class CancelTransactionResponse(BaseModel):
    cancelled: bool
    message: str


class VoiceAnalyzeResponse(BaseModel):
    call_id: str
    voice_risk_score: float
    is_scam_call: bool
    deepfake_risk_score: float
    user_explanation: str
    analyst_explanations: List[dict]
    transcript: str
    scam_type: str


class VoiceCallSummaryResponse(BaseModel):
    call_id: str
    timestamp: str
    voice_risk_score: float
    is_scam_call: bool
    deepfake_risk_score: float
    transcript: str
    scam_type: str


class UserProfileResponse(BaseModel):
    user_id: str
    baseline: dict
    recent_transactions: List[dict]


class AdminMetricsResponse(BaseModel):
    validation_metrics: Optional[dict] = None
    test_metrics: Optional[dict] = None
    recent_transactions: List[dict] = Field(default_factory=list)
    confusion_matrix: Optional[List[List[int]]] = None
