-- Track physical machine identity and speed up uniqueness checks

ALTER TABLE diagnostic_reports
  ADD COLUMN IF NOT EXISTS machine_id VARCHAR(64);

UPDATE diagnostic_reports
SET machine_id = 'LEGACY-' || UPPER(SUBSTRING(MD5(hostname), 1, 12))
WHERE machine_id IS NULL;

ALTER TABLE diagnostic_reports
  ALTER COLUMN machine_id SET NOT NULL;

CREATE INDEX IF NOT EXISTS idx_reports_machine_id ON diagnostic_reports (machine_id, collected_at DESC);
CREATE INDEX IF NOT EXISTS idx_reports_hostname_lower ON diagnostic_reports (LOWER(hostname));
CREATE INDEX IF NOT EXISTS idx_reports_unit_code_upper ON diagnostic_reports (UPPER(unit_code));
