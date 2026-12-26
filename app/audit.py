import hashlib
import json
from sqlalchemy import select, text
from sqlalchemy.orm import Session as DbSession
from app.models import AuditLog

GENESIS_HASH = "0" * 64

def _canonical_event(actor_user_id, action, details_json, event_time):
    # SQLite drops timezone metadata; canonicalise both aware and naive UTC values identically.
    from datetime import timezone
    if event_time.tzinfo is None:
        event_time = event_time.replace(tzinfo=timezone.utc)
    else:
        event_time = event_time.astimezone(timezone.utc)
    return json.dumps({
        "actor_user_id": actor_user_id,
        "action": action,
        "details_json": details_json,
        "event_time": event_time.isoformat(),
    }, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def append_audit(db: DbSession, actor_user_id: int | None, action: str, details: dict | None = None):
    details_json = json.dumps(details or {}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    # Serialise writers on PostgreSQL to avoid concurrent writers sharing a previous hash.
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(741852963)"))
    previous = db.execute(select(AuditLog).order_by(AuditLog.id.desc()).limit(1)).scalar_one_or_none()
    previous_hash = previous.entry_hash if previous else GENESIS_HASH
    from app.models import utcnow
    event_time = utcnow()
    canonical = _canonical_event(actor_user_id, action, details_json, event_time)
    entry_hash = hashlib.sha256((previous_hash + canonical).encode("utf-8")).hexdigest()
    row = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        details_json=details_json,
        event_time=event_time,
        previous_hash=previous_hash,
        entry_hash=entry_hash,
    )
    db.add(row)
    db.flush()
    return row

def verify_audit_chain(db: DbSession) -> tuple[bool, int | None]:
    rows = db.execute(select(AuditLog).order_by(AuditLog.id.asc())).scalars().all()
    previous_hash = GENESIS_HASH
    for row in rows:
        canonical = _canonical_event(row.actor_user_id, row.action, row.details_json, row.event_time)
        expected = hashlib.sha256((previous_hash + canonical).encode("utf-8")).hexdigest()
        if row.previous_hash != previous_hash or row.entry_hash != expected:
            return False, row.id
        previous_hash = row.entry_hash
    return True, None
