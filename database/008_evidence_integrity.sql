BEGIN;

CREATE TABLE evidence_integrity_baselines (
    case_id BIGINT NOT NULL
        REFERENCES cases(id) ON DELETE RESTRICT,

    file_name VARCHAR(255) NOT NULL,
    sha256 CHAR(64) NOT NULL,
    file_size BIGINT NOT NULL CHECK (file_size >= 0),

    registered_by BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,

    registered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (case_id, file_name)
);

GRANT SELECT, INSERT ON evidence_integrity_baselines
    TO investigation_app;

COMMIT;
