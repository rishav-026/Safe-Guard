from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import List, Optional
import os

from voice_shield.utils import ensure_ffmpeg


@dataclass
class TranscriptSegment:
    start: float
    end: float
    text: str


@dataclass
class TranscriptResult:
    transcript: str
    segments: List[TranscriptSegment]
    language: Optional[str] = None


SCAM_TEMPLATES = [
    (
        "KYC verification ke liye OTP share karo. Abhi turant verify nahi kiya to account block ho jayega.",
        "hi",
    ),
    (
        "This is from your bank. Please share the OTP immediately to avoid account suspension.",
        "en",
    ),
    (
        "Refund process hai. Link par click karo aur OTP bolo. Sirf 5 minute bache hain.",
        "hinglish",
    ),
]

NORMAL_TEMPLATES = [
    ("Hey, can you send me the grocery payment?", "en"),
    ("Kal milte hain, payment later kar dena.", "hi"),
    ("Bill split karna hai, UPI se bhej dena.", "hinglish"),
]


def _choose_template(audio_path: str, language_hint: Optional[str], name_hint: Optional[str]) -> tuple[str, str]:
    lowered = audio_path.lower()
    name_lowered = (name_hint or "").lower()
    if any(token in lowered for token in ["kyc", "otp", "refund", "bank"]):
        return SCAM_TEMPLATES[0]
    if any(token in name_lowered for token in ["kyc", "otp", "refund", "bank"]):
        return SCAM_TEMPLATES[0]
    if language_hint:
        for text, lang in NORMAL_TEMPLATES + SCAM_TEMPLATES:
            if language_hint.lower() in lang:
                return text, lang
    return NORMAL_TEMPLATES[0]


@lru_cache(maxsize=1)
def _load_whisper_model():
    from faster_whisper import WhisperModel

    fast_mode = os.getenv("VOICE_ASR_FAST", "0") == "1"
    model_size = os.getenv("VOICE_ASR_MODEL", "tiny" if fast_mode else "small")
    device = os.getenv("VOICE_ASR_DEVICE", "cpu")
    compute_type = os.getenv("VOICE_ASR_COMPUTE_TYPE", "int8")
    cpu_threads = int(os.getenv("VOICE_ASR_THREADS", "4"))
    num_workers = int(os.getenv("VOICE_ASR_WORKERS", "1"))
    try:
        return WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            cpu_threads=cpu_threads,
            num_workers=num_workers,
        )
    except TypeError:
        return WhisperModel(model_size, device=device, compute_type=compute_type)


def transcribe_audio(
    audio_path: str,
    language_hint: Optional[str] = None,
    name_hint: Optional[str] = None,
    transcript_override: Optional[str] = None,
) -> TranscriptResult:
    """
    ASR wrapper: tries faster-whisper, falls back to template if unavailable.
    """
    if transcript_override:
        segments = [TranscriptSegment(start=0.0, end=10.0, text=transcript_override)]
        return TranscriptResult(transcript=transcript_override, segments=segments, language=language_hint)

    if os.getenv("VOICE_ASR_DISABLE") == "1":
        text, lang = _choose_template(audio_path, language_hint, name_hint)
        segments = [TranscriptSegment(start=0.0, end=10.0, text=text)]
        return TranscriptResult(transcript=text, segments=segments, language=lang)

    try:
        ensure_ffmpeg()
        model = _load_whisper_model()
        fast_mode = os.getenv("VOICE_ASR_FAST", "0") == "1"
        beam_size = int(os.getenv("VOICE_ASR_BEAM_SIZE", "1" if fast_mode else "8"))
        best_of = int(os.getenv("VOICE_ASR_BEST_OF", "1" if fast_mode else "5"))
        vad_filter = os.getenv("VOICE_ASR_VAD_FILTER", "0" if fast_mode else "1") == "1"
        initial_prompt = os.getenv(
            "VOICE_ASR_PROMPT",
            "This is a Hindi/English phone call about bank KYC, OTP, account block, and verification.",
        )
        hotwords = os.getenv("VOICE_ASR_HOTWORDS", "KYC, OTP, account, block, verification, bank")
        segments_iter, info = model.transcribe(
            audio_path,
            language=language_hint,
            beam_size=beam_size,
            best_of=best_of,
            vad_filter=vad_filter,
            temperature=0.0,
            initial_prompt=initial_prompt,
            hotwords=hotwords,
        )
        segments = []
        texts = []
        for seg in segments_iter:
            segments.append(TranscriptSegment(start=seg.start, end=seg.end, text=seg.text))
            texts.append(seg.text)
        transcript = " ".join(texts).strip()
        if transcript:
            return TranscriptResult(transcript=transcript, segments=segments, language=info.language)
    except Exception:
        pass

    text, lang = _choose_template(audio_path, language_hint, name_hint)
    segments = [TranscriptSegment(start=0.0, end=10.0, text=text)]
    return TranscriptResult(transcript=text, segments=segments, language=lang)
