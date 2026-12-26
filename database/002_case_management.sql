
BEGIN;

CREATE TABLE cases (
    id BIGSERIAL PRIMARY KEY,
    case_number VARCHAR(80) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    description TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'closed')),
    created_by BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE case_access (
    id BIGSERIAL PRIMARY KEY,
    case_id BIGINT NOT NULL
        REFERENCES cases(id) ON DELETE RESTRICT,
    user_id BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,
    granted_by BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_case_access_user UNIQUE (case_id, user_id)
);

CREATE INDEX ix_case_access_user_id ON case_access(user_id);
CREATE INDEX ix_case_access_case_id ON case_access(case_id);

GRANT SELECT, INSERT, UPDATE ON cases, case_access TO investigation_app;

GRANT USAGE, SELECT ON SEQUENCE
    cases_id_seq, case_access_id_seq TO investigation_app;

COMMIT;
