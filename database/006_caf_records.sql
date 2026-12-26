
BEGIN;

CREATE TABLE caf_records (
    id BIGSERIAL PRIMARY KEY,

    case_id BIGINT NOT NULL
        REFERENCES cases(id) ON DELETE RESTRICT,

    subscriber_number VARCHAR(32) NOT NULL,
    customer_name VARCHAR(200) NOT NULL,
    address TEXT NOT NULL,
    id_type VARCHAR(50) NOT NULL,
    activation_date DATE NOT NULL,

    source_file VARCHAR(255) NOT NULL,
    source_row INTEGER NOT NULL CHECK (source_row >= 2),
    source_sha256 CHAR(64) NOT NULL,

    imported_by BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,

    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_caf_source_row
        UNIQUE (case_id, source_file, source_row)
);

CREATE INDEX ix_caf_case_id
    ON caf_records(case_id);

CREATE INDEX ix_caf_subscriber
    ON caf_records(case_id, subscriber_number);

GRANT SELECT, INSERT ON caf_records TO investigation_app;

GRANT USAGE, SELECT
    ON SEQUENCE caf_records_id_seq
    TO investigation_app;

COMMIT;
