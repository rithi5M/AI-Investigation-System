# AI Investigation System — Phase 1

Phase 1 implements the backend security foundation:
- Argon2id password hashing
- Opaque, random bearer sessions (only SHA-256 token hashes are stored)
- Backend-enforced Investigating Officer / Administrator roles
- Append-only, hash-chained audit events
- PostgreSQL schema and database triggers preventing audit UPDATE/DELETE
- Basic automated tests

## Requirements

- Python 3.11+
- PostgreSQL (local installation; no Docker required)
- PostgreSQL database and role created by the operator

This is a development starter, not a certified or production-hardened police evidence system.
Have the security design independently reviewed before operational use.

## 1. Create the environment (Windows PowerShell)

```powershell
cd ai_investigation_phase1
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 2. Create a local PostgreSQL database

Create a database and a dedicated application role using your PostgreSQL administration tool.
Do not use the PostgreSQL superuser as the application's runtime account.

Example SQL (run as a PostgreSQL administrator, replacing the password):

```sql
CREATE ROLE investigation_app LOGIN PASSWORD 'REPLACE_WITH_A_STRONG_LOCAL_SECRET';
CREATE DATABASE investigation_db OWNER investigation_app;
```

Then set the connection string in `.env` (copy `.env.example`):

```powershell
Copy-Item .env.example .env
```

Edit `DATABASE_URL` with your local PostgreSQL credentials. Keep `.env` private and never commit it.

## 3. Apply the Phase 1 schema

```powershell
psql -U investigation_app -d investigation_db -f database/001_phase1.sql
```

The SQL creates users, sessions and audit tables, plus a trigger that rejects audit-row updates and deletes.
The application database role must not own the audit table or have privileges to disable triggers in a production deployment. A separate migration owner is recommended.

## 4. Create the first administrator

```powershell
python -m app.bootstrap_admin
```

The command prompts for a username and password. There is no default account or default password.
Create officer accounts through the administrator-only `POST /admin/users` endpoint after logging in. The administrator can list users and deactivate accounts through the administrator-only endpoints.

## 5. Run the API

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8765
```

The API binds to loopback only. `/docs` is enabled only when `APP_ENV=development`.
Do not expose this API on `0.0.0.0`.

## 6. Run tests

```powershell
pytest -q
```

The included tests use an isolated SQLite database for fast logic/API tests. They do not prove PostgreSQL trigger behavior. Run the PostgreSQL verification below as well.

### PostgreSQL audit immutability check

Connect to the test database and attempt:

```sql
UPDATE audit_logs SET action = 'tampered' WHERE id = (SELECT min(id) FROM audit_logs);
DELETE FROM audit_logs WHERE id = (SELECT min(id) FROM audit_logs);
```

Both statements must fail with `audit_logs is append-only`.

Also verify the runtime application role cannot disable triggers, alter the audit table, or delete audit records. The deployment should use separate migration-owner and runtime roles.

## Security notes / known Phase 1 boundaries

- Session tokens are opaque random values; only their SHA-256 hashes are stored.
- The token is returned once at login. Do not log it or put it in URLs.
- This starter does not yet implement refresh tokens, MFA, account lockout, key management, encrypted case storage, signed installer packages, or full Electron origin/CSRF integration.
- The audit chain detects modification/deletion/reordering when independently verified against a trusted checkpoint. A database superuser could rewrite the entire chain; production deployment needs externally protected checkpoints or signed periodic audit roots.
- The starter audit payload must not contain raw case evidence, passwords, session tokens, or unnecessary personal data.
- Password reset, officer provisioning, user deactivation, and audit export workflows require additional reviewed endpoints before operational deployment.
