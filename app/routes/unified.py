
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.dependencies import require_roles, verify_case_access
from app.models import User

router = APIRouter(
    prefix="/cases",
    tags=["Unified Investigation"]
)


@router.get("/{case_id}/analysis/unified")
def unified_analysis(
    case_id: int,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer", "administrator")
    ),
):
    if current_user.role != "administrator":
        access = db.execute(
            select(CaseAccess).where(
                CaseAccess.case_id == case_id,
                CaseAccess.user_id == current_user.id,
            )
        ).scalar_one_or_none()
    
        if access is None:
            raise HTTPException(
                status_code=404,
                detail="Case not found or access denied."
            )

    # 1. Retrieve CDR records
    cdr = db.execute(
        text("""
            SELECT caller, receiver, call_date, call_time,
                   duration_seconds, call_type, source_file,
                   source_row
            FROM cdr_records
            WHERE case_id = :case_id
            ORDER BY call_date, call_time
        """),
        {"case_id": case_id},
    ).mappings().all()

    # 2. Retrieve IPDR records
    ipdr = db.execute(
        text("""
            SELECT ip_address, subscriber_number,
                   session_start, session_end,
                   data_volume_mb, source_file, source_row
            FROM ipdr_records
            WHERE case_id = :case_id
            ORDER BY session_start
        """),
        {"case_id": case_id},
    ).mappings().all()

    # 3. Retrieve subscriber CAF records
    caf = db.execute(
        text("""
            SELECT subscriber_number, customer_name,
                   address, id_type, activation_date,
                   source_file, source_row
            FROM caf_records
            WHERE case_id = :case_id
            ORDER BY subscriber_number
        """),
        {"case_id": case_id},
    ).mappings().all()

    # 4. Retrieve bank transactions
    bank = db.execute(
        text("""
            SELECT account_number, transaction_date,
                   transaction_time, transaction_type,
                   amount, counterparty_account,
                   description, source_file, source_row
            FROM bank_records
            WHERE case_id = :case_id
            ORDER BY transaction_date, transaction_time
        """),
        {"case_id": case_id},
    ).mappings().all()

    # 5. Match CDR numbers with subscriber CAF records
    subscriber_map = {
        record["subscriber_number"]: {
            "customer_name": record["customer_name"],
            "address": record["address"],
            "activation_date": record["activation_date"].isoformat(),
            "source_file": record["source_file"],
            "source_row": record["source_row"],
        }
        for record in caf
    }

    phone_numbers = set()

    for record in cdr:
        phone_numbers.add(record["caller"])
        phone_numbers.add(record["receiver"])

    subscriber_matches = []

    for number in sorted(phone_numbers):
        if number in subscriber_map:
            subscriber_matches.append({
                "phone_number": number,
                "subscriber": subscriber_map[number],
                "match_type": "Exact subscriber number match",
            })

    # 6. Match IPDR subscriber numbers with CAF
    ipdr_matches = []

    for record in ipdr:
        number = record["subscriber_number"]

        if number in subscriber_map:
            ipdr_matches.append({
                "subscriber_number": number,
                "ip_address": record["ip_address"],
                "session_start": record["session_start"].isoformat(),
                "session_end": record["session_end"].isoformat(),
                "data_volume_mb": float(record["data_volume_mb"]),
                "subscriber": subscriber_map[number],
                "source_file": record["source_file"],
                "source_row": record["source_row"],
            })

    # 7. Build a chronological evidence timeline
    timeline = []

    for record in cdr:
        timeline.append({
            "timestamp": (
                f"{record['call_date'].isoformat()}T"
                f"{record['call_time'].isoformat()}"
            ),
            "event_type": "CDR_CALL",
            "description": (
                f"{record['call_type']}: "
                f"{record['caller']} to {record['receiver']}"
            ),
            "duration_seconds": record["duration_seconds"],
            "source_file": record["source_file"],
            "source_row": record["source_row"],
        })

    for record in ipdr:
        timeline.append({
            "timestamp": record["session_start"].isoformat(),
            "event_type": "IPDR_SESSION",
            "description": (
                f"IP session for {record['subscriber_number']} "
                f"using {record['ip_address']}"
            ),
            "data_volume_mb": float(record["data_volume_mb"]),
            "source_file": record["source_file"],
            "source_row": record["source_row"],
        })

    for record in bank:
        timeline.append({
            "timestamp": (
                f"{record['transaction_date'].isoformat()}T"
                f"{record['transaction_time'].isoformat()}"
            ),
            "event_type": "BANK_TRANSACTION",
            "description": (
                f"{record['transaction_type']} transaction "
                f"of {record['amount']} "
                f"from account {record['account_number']}"
            ),
            "counterparty_account": record["counterparty_account"],
            "source_file": record["source_file"],
            "source_row": record["source_row"],
        })

    timeline.sort(key=lambda event: event["timestamp"])

    return {
        "case_id": case_id,

        "evidence_counts": {
            "cdr_records": len(cdr),
            "ipdr_records": len(ipdr),
            "caf_records": len(caf),
            "bank_records": len(bank),
        },

        "subscriber_matches": subscriber_matches,

        "ipdr_subscriber_matches": ipdr_matches,

        "timeline": timeline,

        "bank_transactions": [
            {
                **dict(record),
                "transaction_date": (
                    record["transaction_date"].isoformat()
                ),
                "transaction_time": (
                    record["transaction_time"].isoformat()
                ),
                "amount": str(record["amount"]),
            }
            for record in bank
        ],

        "limitations": [
            "Bank accounts are not linked to phone numbers because "
            "no verified phone-to-account mapping is available.",
            "Timestamp timezone information is preserved where available.",
            "Matches are investigative leads, not proof of wrongdoing.",
            "Every displayed event retains its source file and row."
        ],

        "status": "completed",
    }

