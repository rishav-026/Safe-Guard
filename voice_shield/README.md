# VoiceShield

VoiceShield adds audio intelligence to GuardianShield. It provides a lightweight prototype for:
- Hindi/English/Hinglish ASR (stubbed for demo)
- Scam language detection
- Prosody/urgency scoring
- Deepfake risk heuristics
- Voice risk fusion

## Usage
The FastAPI backend exposes:
- `POST /voice/analyze-call` with an audio file or base64 payload
- `GET /voice/call-summary/{call_id}`
- `GET /voice/recent-calls`

> Note: Real ASR and deepfake models can be swapped in later.

## Audio dependencies
- `librosa` is used for feature extraction.
- `faster-whisper` enables real ASR (default model: `tiny`).
- MP3 support uses FFmpeg (auto-provisioned via `imageio-ffmpeg` if needed).

## Demo
You can upload a Hindi/English/Hinglish MP3 or WAV and VoiceShield will transcribe and score it.
Set env vars to control ASR quality:
- `VOICE_ASR_MODEL` (tiny/base/small)
- `VOICE_ASR_DEVICE` (cpu)
- `VOICE_ASR_COMPUTE_TYPE` (int8)
