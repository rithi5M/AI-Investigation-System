
from collections import Counter

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.dependencies import require_roles, verify_case_access
from app.models import User

router = APIRouter(prefix="/cases", tags=["Investigation Analysis"])


class ChatQuestion(BaseModel):
    question: str = Field(min_length=2, max_length=500)


@router.get("/{case_id}/analysis/summary")
def cdr_summary(
    case_id: int,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer", "administrator")
    ),
):
    verify_case_access(db, case_id, current_user)

    records = db.execute(
        text("""
            SELECT caller, receiver, call_date,
                   duration_seconds, call_type
            FROM cdr_records
            WHERE case_id = :case_id
            ORDER BY call_date
        """),
        {"case_id": case_id},
    ).mappings().all()

    if not records:
        return {
            "case_id": case_id,
            "total_calls": 0,
            "total_duration_seconds": 0,
            "unique_numbers": 0,
            "top_contacts": [],
            "daily_activity": [],
            "message": "No imported CDR records found."
        }

    contact_counts = Counter()
    daily_counts = Counter()
    numbers = set()
    total_duration = 0

    for record in records:
        caller = record["caller"]
        receiver = record["receiver"]
        day = record["call_date"].isoformat()

        contact_counts[receiver] += 1
        numbers.update([caller, receiver])
        daily_counts[day] += 1
        total_duration += record["duration_seconds"]

    return {
        "case_id": case_id,
        "total_calls": len(records),
        "total_duration_seconds": total_duration,
        "unique_numbers": len(numbers),
        "top_contacts": [
            {"number": number, "calls": count}
            for number, count in contact_counts.most_common(10)
        ],
        "daily_activity": [
            {"date": day, "calls": count}
            for day, count in sorted(daily_counts.items())
        ]
    }


@router.get("/{case_id}/analysis/records")
def get_cdr_records(
    case_id: int,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer", "administrator")
    ),
):
    verify_case_access(db, case_id, current_user)

    records = db.execute(
        text("""
            SELECT
                caller,
                receiver,
                call_date,
                call_time,
                duration_seconds,
                call_type
            FROM cdr_records
            WHERE case_id = :case_id
            ORDER BY call_date, call_time
        """),
        {"case_id": case_id},
    ).mappings().all()

    return {
        "case_id": case_id,
        "records": [dict(record) for record in records]
    }


@router.post("/{case_id}/chat")
def evidence_chat(
    case_id: int,
    payload: ChatQuestion,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer", "administrator")
    ),
):
    verify_case_access(db, case_id, current_user)

    question = payload.question.strip().lower()

    counts = db.execute(
        text("""
            SELECT
                (SELECT COUNT(*) FROM cdr_records
                 WHERE case_id = :case_id) AS cdr,
                (SELECT COUNT(*) FROM ipdr_records
                 WHERE case_id = :case_id) AS ipdr,
                (SELECT COUNT(*) FROM caf_records
                 WHERE case_id = :case_id) AS caf,
                (SELECT COUNT(*) FROM bank_records
                 WHERE case_id = :case_id) AS bank
        """),
        {"case_id": case_id},
    ).mappings().one()

    cdr = counts["cdr"]
    ipdr = counts["ipdr"]
    caf = counts["caf"]
    bank = counts["bank"]
    total = cdr + ipdr + caf + bank

    sources = [
        "cdr_records",
        "ipdr_records",
        "caf_records",
        "bank_records",
    ]

    if any(word in question for word in ["count", "how many", "total", "number of", "evidence"]):
        if "cdr" in question and not any(
            word in question for word in ["evidence", "all", "total records"]
        ):
            answer = f"There are {cdr} imported CDR records."
            sources = ["cdr_records"]

        elif "ipdr" in question:
            answer = f"There are {ipdr} imported IPDR records."
            sources = ["ipdr_records"]

        elif "caf" in question or "subscriber" in question:
            answer = f"There are {caf} imported CAF subscriber records."
            sources = ["caf_records"]

        elif "bank" in question or "transaction" in question:
            answer = f"There are {bank} imported bank transaction records."
            sources = ["bank_records"]

        else:
            answer = (
                f"Evidence count for this case:\n"
                f"CDR records: {cdr}\n"
                f"IPDR records: {ipdr}\n"
                f"CAF records: {caf}\n"
                f"Bank records: {bank}\n"
                f"Total imported records: {total}"
            )

    else:
        answer = (
            "I can answer predefined questions about evidence counts. "
            "Try asking for the total evidence count, CDR count, "
            "IPDR count, CAF count, or bank transaction count."
        )
        sources = []

    return {
        "case_id": case_id,
        "question": payload.question,
        "answer": answer,
        "sources": sources,
        "mode": "rule_based"
    }
