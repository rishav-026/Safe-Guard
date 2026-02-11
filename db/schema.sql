CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS user_baselines (
  user_id UUID REFERENCES users(id) ON DELETE CASCADE,
  baseline_avg_amount NUMERIC,
  baseline_std_amount NUMERIC,
  baseline_usual_hours TEXT,
  baseline_usual_regions TEXT,
  primary_device TEXT,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  PRIMARY KEY (user_id)
);

CREATE TABLE IF NOT EXISTS transactions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES users(id) ON DELETE SET NULL,
  amount NUMERIC NOT NULL,
  currency TEXT DEFAULT 'INR',
  timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
  device_id TEXT,
  location_region TEXT,
  phone_activity_recent BOOLEAN DEFAULT FALSE,
  phone_activity_type TEXT DEFAULT 'none',
  session_id UUID,
  recent_call_id UUID,
  voice_risk_score NUMERIC,
  is_scam_call BOOLEAN,
  deepfake_risk_score NUMERIC,
  behavior_risk_score NUMERIC,
  behavior_feature_contributions JSONB,
  decision TEXT,
  risk_score NUMERIC,
  is_fraud_label BOOLEAN,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS model_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  model_type TEXT NOT NULL,
  version TEXT NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS calls (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES users(id) ON DELETE SET NULL,
  audio_path TEXT,
  timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  voice_risk_score NUMERIC,
  is_scam_call BOOLEAN,
  deepfake_risk_score NUMERIC,
  transcript_excerpt TEXT,
  scam_type TEXT
);

CREATE TABLE IF NOT EXISTS behavior_sessions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id UUID UNIQUE NOT NULL,
  user_id UUID REFERENCES users(id) ON DELETE SET NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS behavior_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id UUID REFERENCES behavior_sessions(session_id) ON DELETE CASCADE,
  event_type TEXT NOT NULL,
  timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
  payload JSONB
);
