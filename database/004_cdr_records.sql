
BEGIN;

CREATE TABLE cdr_records (
    id BIGSERIAL PRIMARY KEY,

    case_id BIGINT NOT NULL
        REFERENCES cases(id) ON DELETE RESTRICT,

    caller VARCHAR(32) NOT NULL,
    receiver VARCHAR(32) NOT NULL,

    call_date DATE NOT NULL,
    call_time TIME NOT NULL,

    duration_seconds INTEGER NOT NULL
        CHECK (duration_seconds >= 0),

    call_type VARCHAR(30) NOT NULL,

    source_file VARCHAR(255) NOT NULL,
    source_row INTEGER NOT NULL
        CHECK (source_row >= 2),

    source_sha256 CHAR(64) NOT NULL,

    imported_by BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,

    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_cdr_source_row
        UNIQUE (case_id, source_file, source_row)
);

CREATE INDEX ix_cdr_case_id
    ON cdr_records(case_id);

CREATE INDEX ix_cdr_caller
    ON cdr_records(case_id, caller);

CREATE INDEX ix_cdr_receiver
    ON cdr_records(case_id, receiver);

CREATE INDEX ix_cdr_call_date
    ON cdr_records(case_id, call_date);

GRANT SELECT, INSERT
ON cdr_records TO investigation_app;

GRANT USAGE, SELECT
ON SEQUENCE cdr_records_id_seq TO investigation_app;

COMMIT;
