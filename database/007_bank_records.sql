
BEGIN;

CREATE TABLE bank_records (
    id BIGSERIAL PRIMARY KEY,

    case_id BIGINT NOT NULL
        REFERENCES cases(id) ON DELETE RESTRICT,

    account_number VARCHAR(34) NOT NULL,
    transaction_date DATE NOT NULL,
    transaction_time TIME NOT NULL,
    transaction_type VARCHAR(10) NOT NULL
        CHECK (transaction_type IN ('CREDIT', 'DEBIT')),

    amount NUMERIC(17, 2) NOT NULL
        CHECK (amount > 0),

    counterparty_account VARCHAR(34),
    description TEXT,

    source_file VARCHAR(255) NOT NULL,
    source_row INTEGER NOT NULL CHECK (source_row >= 2),
    source_sha256 CHAR(64) NOT NULL,

    imported_by BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,

    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_bank_source_row
        UNIQUE (case_id, source_file, source_row)
);

CREATE INDEX ix_bank_case_id
    ON bank_records(case_id);

CREATE INDEX ix_bank_account
    ON bank_records(case_id, account_number);

CREATE INDEX ix_bank_counterparty
    ON bank_records(case_id, counterparty_account);

CREATE INDEX ix_bank_transaction_date
    ON bank_records(case_id, transaction_date);

GRANT SELECT, INSERT ON bank_records TO investigation_app;

GRANT USAGE, SELECT
    ON SEQUENCE bank_records_id_seq
    TO investigation_app;

COMMIT;
