from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

from voice_shield.models.voice_risk_engine import VoiceRiskResult, analyze_call


class VoiceShieldService:
    def __init__(self, storage_dir: str = "voice_shield/data") -> None:
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.calls: Dict[str, Dict] = {}

    def analyze_audio_file(
        self,
        audio_path: str,
        language_hint: str | None = None,
        name_hint: str | None = None,
        transcript_override: str | None = None,
    ) -> Dict:
        prefer_inline = os.getenv("VOICE_ASR_PREFER_INLINE", "0") == "1"
        result = None

        if prefer_inline:
            try:
                inline_result: VoiceRiskResult = analyze_call(
                    audio_path,
                    language_hint=language_hint,
                    name_hint=name_hint,
                    transcript_override=transcript_override,
                )
                result = inline_result.__dict__
            except Exception:
                result = None

        if result is None:
            result = self._run_worker(
                audio_path,
                language_hint=language_hint,
                name_hint=name_hint,
                transcript_override=transcript_override,
                disable_asr=False,
            )
        if result is None:
            result = self._run_worker(
                audio_path,
                language_hint=language_hint,
                name_hint=name_hint,
                transcript_override=transcript_override,
                disable_asr=True,
            )
        if result is None:
            fallback: VoiceRiskResult = analyze_call(
                audio_path,
                language_hint=language_hint,
                name_hint=name_hint,
                transcript_override=transcript_override,
            )
            result = fallback.__dict__

        call_id = str(uuid.uuid4())
        record = {
            "call_id": call_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "audio_path": audio_path,
            "voice_risk_score": result["voice_risk_score"],
            "is_scam_call": result["is_scam_call"],
            "deepfake_risk_score": result["deepfake_risk_score"],
            "user_explanation": result["user_explanation"],
            "analyst_explanations": result["analyst_explanations"],
            "transcript": result["transcript"],
            "scam_type": result["scam_type"],
        }
        self.calls[call_id] = record
        return record

    def _run_worker(
        self,
        audio_path: str,
        language_hint: str | None,
        name_hint: str | None,
        transcript_override: str | None,
        disable_asr: bool,
    ) -> Dict | None:
        cmd = [
            sys.executable,
            "-m",
            "voice_shield.service.worker",
            "--audio",
            audio_path,
        ]
        if language_hint:
            cmd += ["--language", language_hint]
        if name_hint:
            cmd += ["--name", name_hint]
        if transcript_override:
            cmd += ["--transcript", transcript_override]
        if disable_asr:
            cmd += ["--disable-asr"]

        try:
            timeout = int(os.getenv("VOICE_ASR_TIMEOUT", "240"))
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=True,
            )
            return json.loads(result.stdout.strip())
        except Exception:
            return None

    def get_call(self, call_id: str) -> Dict | None:
        return self.calls.get(call_id)

    def list_calls(self, limit: int = 20) -> list[Dict]:
        return list(self.calls.values())[-limit:][::-1]
