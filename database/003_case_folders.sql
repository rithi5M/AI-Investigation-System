
BEGIN;

CREATE TABLE case_folders (
    id BIGSERIAL PRIMARY KEY,
    case_id BIGINT NOT NULL UNIQUE
        REFERENCES cases(id) ON DELETE RESTRICT,
    folder_name VARCHAR(200) NOT NULL,
    linked_by BIGINT NOT NULL
        REFERENCES users(id) ON DELETE RESTRICT,
    linked_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

GRANT SELECT, INSERT, UPDATE
ON case_folders TO investigation_app;

GRANT USAGE, SELECT
ON SEQUENCE case_folders_id_seq TO investigation_app;

COMMIT;
