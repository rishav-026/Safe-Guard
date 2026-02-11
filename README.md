# GuardianShield: Pre-Transaction Fraud Prevention

GuardianShield is a runnable prototype for UPI-style digital payments in India. It builds a dual-model risk engine (XGBoost + Isolation Forest), returns a 0-100 risk score, and exposes a FastAPI service with a React dashboard.

## Project structure
```
Guardian-Shield/
  data/
    raw/
    processed/
    prepare_data.py
    README.md
  ml/
    artifacts/
    train_models.py
    risk_engine.py
    explain.py
  backend/
    main.py
    models.py
    config.py
    behavior/
      feature_engineering.py
      risk_model.py
      router.py
      service.py
    services/
      risk_service.py
  db/
    schema.sql
    seed_data.py
  frontend/
    package.json
    src/
      pages/
      components/
      api/
  scripts/
    demo_scenarios.py
  voice_shield/
    asr/
    features/
    models/
    service/
    README.md
  mcp-biometrics-server/
    src/
    package.json
    tsconfig.json
  docker-compose.yml
  requirements.txt
  README.md
```

## Setup
1. Create a Python virtual environment and install dependencies.
   - `python -m venv .venv`
   - `./.venv/Scripts/activate`
   - `pip install -r requirements.txt`
2. Download the Kaggle Credit Card Fraud dataset and place `creditcard.csv` at `data/raw/creditcard.csv`.
   - Optional: if the Kaggle CLI is configured, run `python data/prepare_data.py --download`.

## Prepare data
1. `python data/prepare_data.py`
2. This writes enriched features, splits, and per-user baselines to `data/processed/`.

## Train models
1. `python ml/train_models.py`
2. Model artifacts are saved in `ml/artifacts/`.

## Run backend
1. `uvicorn backend.main:app --reload`
2. API is available at `http://localhost:8000` with OpenAPI docs at `/docs`.

## Run frontend
1. `cd frontend`
2. `npm install`
3. `npm run dev`
4. The UI runs at `http://localhost:5173`.

## VoiceShield (Audio Intelligence)
1. Install audio deps: `pip install librosa soundfile faster-whisper imageio-ffmpeg`.
2. Analyze a call:
   - `POST /voice/analyze-call` with `audio_file` (multipart/form-data).
   - Returns `call_id`, `voice_risk_score`, `is_scam_call`, `deepfake_risk_score`, and transcript.
3. Link a call to a transaction by sending `recent_call_id` in `/score-transaction`.
4. View call analytics in the Analyst Dashboard (Call Intelligence panel).

## Behavioral biometrics (BioCatch-style)
1. The frontend emits anonymized behavioral signals (keystroke timing, mouse movement, scroll/focus changes).
2. Events are sent to `POST /behavior/session-events` and aggregated into a behavioral risk score.
3. Score a session directly with:
   - `POST /behavior/score-session` (JSON body with `session_id`) or
   - `POST /behavior/score-session?session_id=...`
4. Provide `session_id` in `/score-transaction` to integrate behavioral risk into final scoring.

## MCP server (Copilot tool bridge)
1. `cd mcp-biometrics-server`
2. `npm install`
3. `npm run dev`
4. Configure Copilot MCP with `mcp.json` (example in repo root).
5. Example tool call: `guardian-behavior-mcp.get_behavior_risk` with a `session_id`.

## Demo scenarios
Use the built-in scenario buttons in the UI to trigger:
1. Normal daytime transaction (SAFE).
2. KYC scam at 2-3 AM (BLOCK).
3. Borderline device-change case (CAUTION).

Or run the CLI demo:
1. `python scripts/demo_scenarios.py`
2. `python scripts/demo_behavioral_session.py` (behavioral biometrics demo)

## Database schema
1. Start Postgres with `docker compose up -d`.
2. Apply schema: `psql -h localhost -U gs_user -d guardianshield -f db/schema.sql`.
3. Generate seed SQL: `python db/seed_data.py`, then apply `db/seed.sql`.

## Configuration
Environment variables (optional):
- `RISK_THRESHOLD_SAFE` default `30`
- `RISK_THRESHOLD_CAUTION` default `70`
- `RISK_WEIGHT_XGB` default `0.75`
- `RISK_WEIGHT_ANOMALY` default `0.25`
- `RISK_WEIGHT_BEHAVIOR` default `0.2` (additive boost from behavioral biometrics)
- `GS_DATA_DIR` default `data/processed`

## New MVP features
- Step-up verification: `POST /step-up/verify` accepts `{ user_id, otp }`.
- Social engineering signals: `screen_sharing_detected`, `recent_call_duration_sec`, `sms_keyword_flag`.
- Rules fusion: `rule_hits` + `recommended_action` included in `/score-transaction` response.
- VoiceShield: `POST /voice/analyze-call`, `GET /voice/recent-calls`, `recent_call_id` integration into scoring.

## Notes
- The ML features map to behavioral and social-engineering signals. See `data/README.md` for details.
- The backend reads per-user baselines from `data/processed/user_baselines.csv` when present.
