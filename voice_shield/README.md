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
- `VOICE_ASR_FAST` (1 to prioritize speed: tiny model, beam=1, best_of=1; default 0 for accuracy)
- `VOICE_ASR_THREADS` (CPU threads for faster-whisper)
- `VOICE_ASR_WORKERS` (faster-whisper worker threads)
- `VOICE_ASR_PREFER_INLINE` (1 to run ASR in-process for speed; 0 to use subprocess worker first; default 0 for stability)
- `VOICE_ASR_TIMEOUT` (worker timeout in seconds; default 240 for accuracy)
