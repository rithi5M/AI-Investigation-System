from app.db import SessionLocal
from app.audit import verify_audit_chain

db = SessionLocal()

try:
    valid, failed_id = verify_audit_chain(db)

    if valid:
        print("AUDIT CHAIN: VALID")
    else:
        print(f"AUDIT CHAIN: INVALID at record {failed_id}")

finally:
    db.close()