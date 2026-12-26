GRANT SELECT, INSERT, UPDATE ON users, sessions TO investigation_app;
GRANT SELECT, INSERT ON audit_logs TO investigation_app;

GRANT USAGE, SELECT ON SEQUENCE
    users_id_seq, sessions_id_seq, audit_logs_id_seq
TO investigation_app;
