# GuardianShield Data Notes

## Feature mapping to behavioral risk scenarios
- `amount_deviation`: Normalized deviation from the user's 30-day average amount. Example high-risk signal: "480% above baseline".
- `unusual_time`: 1 if the transaction occurs outside the user's usual hour bucket (day vs night).
- `new_device`: 1 when the transaction uses a device not seen in the user's primary device baseline.
- `distance_from_usual`: 0 for usual region; higher values indicate larger geographic jumps.
- `phone_activity_type`: Simulated social-engineering signal. `kyc_call` and `unknown_call` are weighted higher for fraud.
- `phone_activity_recent`: Boolean derived from `phone_activity_type != none`.
- `screen_sharing_detected`: Simulated signal for remote access / screen sharing during a call.
- `recent_call_duration_sec`: Longer call durations are treated as higher risk.
- `sms_keyword_flag`: Simulated SMS keyword indicator (e.g., `kyc`, `otp`, `bank`).
- `voice_risk_score`: Simulated VoiceShield score from recent calls (0-100).
- `is_scam_call`: Simulated VoiceShield scam call flag.
- `deepfake_risk_score`: Simulated deepfake voice risk score (0-100).

## Example fraud narrative
- 2:47 AM transaction (`unusual_time = 1`)
- Amount 4.8x the user's baseline (`amount_deviation` high)
- Recent KYC-style call (`phone_activity_type = kyc_call`)
- Screen sharing detected (`screen_sharing_detected = 1`)
- Long call duration (`recent_call_duration_sec > 180`)
- SMS keyword hit (`sms_keyword_flag = kyc`)
- VoiceShield high-risk call (`voice_risk_score >= 80`, `is_scam_call = 1`)
- New device (`new_device = 1`)

These signals combine in the risk engine to produce a high-risk score and a `BLOCK` decision.
