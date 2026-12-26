
BEGIN;

CREATE TABLE ipdr_records (
    id BIGSERIAL PRIMARY KEY,

    case_id BIGINT NOT NULL
        REFERENCES cases(id) ON DELETE RESTRICT,

    ip_address VARCHAR(45) NOT NULL,
    subscriber_number VARCHAR(32) NOT NULL,

    session_start TIMESTAMPTZ NOT NULL,
    session_end TIMESTAMPTZ NOT NULL,

    data_volume_mb NUMERIC(15, 3) NOT NULL
        CHECK (data_volume_mb >= 0),

    source_file VARCHAR(255) NOT NULL,
    source_row INTEGER NOT NULL
        CHECK (source_row >= 2),

    source_sha256 CHAR(64) NOT NULL,

    imported_by BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,

    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_ipdr_source_row
        UNIQUE (case_id, source_file, source_row),

    CONSTRAINT ck_ipdr_session_time
        CHECK (session_end >= session_start)
);

CREATE INDEX ix_ipdr_case_id
    ON ipdr_records(case_id);

CREATE INDEX ix_ipdr_subscriber
    ON ipdr_records(case_id, subscriber_number);

CREATE INDEX ix_ipdr_ip_address
    ON ipdr_records(case_id, ip_address);

GRANT SELECT, INSERT ON ipdr_records TO investigation_app;

GRANT USAGE, SELECT
    ON SEQUENCE ipdr_records_id_seq
    TO investigation_app;

COMMIT;
