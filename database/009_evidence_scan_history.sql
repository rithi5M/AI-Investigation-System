BEGIN;

CREATE TABLE IF NOT EXISTS evidence_scan_history (
    id BIGSERIAL PRIMARY KEY,
    case_id BIGINT NOT NULL REFERENCES cases(id) ON DELETE RESTRICT,
    scanned_by BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    scanned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    files_found INTEGER NOT NULL DEFAULT 0,
    status_counts JSONB NOT NULL DEFAULT '{}'::jsonb,
    file_results JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_evidence_scan_history_case_time
ON evidence_scan_history (case_id, scanned_at DESC);

GRANT SELECT, INSERT ON evidence_scan_history TO investigation_app;
GRANT USAGE, SELECT ON SEQUENCE evidence_scan_history_id_seq TO investigation_app;

COMMIT;