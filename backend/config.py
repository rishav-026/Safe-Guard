from __future__ import annotations

from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="GS_")

    data_dir: str = "data/processed"
    models_dir: str = "ml/artifacts"

    risk_threshold_safe: float = 30.0
    risk_threshold_caution: float = 70.0
    risk_weight_xgb: float = 0.75
    risk_weight_anomaly: float = 0.25
    risk_weight_behavior: float = 0.2

    database_url: Optional[str] = None
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]
    voice_call_window_minutes: int = 10


settings = Settings()
