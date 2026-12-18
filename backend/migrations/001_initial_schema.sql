-- JaReiniciou Initial PostgreSQL Schema (Idempotent)

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS schema_migrations (
  version VARCHAR(64) PRIMARY KEY,
  applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(120) NOT NULL,
  email VARCHAR(160) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(24) NOT NULL CHECK (role IN ('admin', 'technician')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS api_keys (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  label VARCHAR(120) NOT NULL,
  key_prefix VARCHAR(16) NOT NULL,
  key_hash VARCHAR(64) NOT NULL UNIQUE,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by UUID REFERENCES users(id) ON DELETE SET NULL,
  last_used_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS units (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  code VARCHAR(32) NOT NULL UNIQUE,
  name VARCHAR(120) NOT NULL,
  description VARCHAR(255),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS diagnostic_reports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  external_report_id UUID NOT NULL UNIQUE,
  schema_version VARCHAR(24) NOT NULL,
  hostname VARCHAR(128) NOT NULL,
  unit_id UUID REFERENCES units(id) ON DELETE SET NULL,
  unit_code VARCHAR(32),
  os_name VARCHAR(64) NOT NULL,
  os_version VARCHAR(128) NOT NULL,
  architecture VARCHAR(32) NOT NULL,
  uptime_seconds INTEGER NOT NULL CHECK (uptime_seconds >= 0),
  sanitized BOOLEAN NOT NULL DEFAULT FALSE,
  health_score INTEGER NOT NULL CHECK (health_score BETWEEN 0 AND 100),
  overall_status VARCHAR(16) NOT NULL CHECK (overall_status IN ('healthy', 'warning', 'critical')),
  summary_json JSONB NOT NULL,
  raw_payload_json JSONB NOT NULL,
  source_type VARCHAR(24) NOT NULL CHECK (source_type IN ('cli_upload', 'manual_import', 'seed')),
  collected_at TIMESTAMPTZ NOT NULL,
  ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS diagnostic_checks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  report_id UUID NOT NULL REFERENCES diagnostic_reports(id) ON DELETE CASCADE,
  category VARCHAR(48) NOT NULL,
  check_name VARCHAR(96) NOT NULL,
  status VARCHAR(16) NOT NULL CHECK (status IN ('pass', 'warn', 'fail', 'skip')),
  metric_value VARCHAR(128),
  metric_unit VARCHAR(32),
  message TEXT NOT NULL,
  details_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  duration_ms INTEGER NOT NULL DEFAULT 0 CHECK (duration_ms >= 0)
);

CREATE INDEX IF NOT EXISTS idx_reports_hostname_collected ON diagnostic_reports (hostname, collected_at DESC);
CREATE INDEX IF NOT EXISTS idx_reports_status_collected ON diagnostic_reports (overall_status, collected_at DESC);
CREATE INDEX IF NOT EXISTS idx_reports_unit_code ON diagnostic_reports (unit_code);
CREATE INDEX IF NOT EXISTS idx_checks_report_id ON diagnostic_checks (report_id);
CREATE INDEX IF NOT EXISTS idx_checks_cat_status ON diagnostic_checks (category, status);
CREATE INDEX IF NOT EXISTS idx_api_keys_hash ON api_keys (key_hash) WHERE active = TRUE;
