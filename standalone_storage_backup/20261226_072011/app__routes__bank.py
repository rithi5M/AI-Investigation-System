
import csv
import hashlib
from datetime import date, time
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.dependencies import require_roles
from app.models import User, CaseAccess

router = APIRouter(prefix="/cases", tags=["Bank Evidence"])


def check_case_access(db, case_id, user_id):
    access = db.execute(
        select(CaseAccess).where(
            CaseAccess.case_id == case_id,
            CaseAccess.user_id == user_id,
        )
    ).scalar_one_or_none()

    if access is None:
        raise HTTPException(
            status_code=404,
            detail="Case not found or access denied."
        )


@router.post("/{case_id}/evidence/bank/import")
def import_bank_statement(
    case_id: int,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer")
    ),
):
    check_case_access(db, case_id, current_user.id)

    folder = db.execute(
        text("""
            SELECT folder_name
            FROM case_folders
            WHERE case_id = :case_id
        """),
        {"case_id": case_id},
    ).scalar_one_or_none()

    if not folder:
        raise HTTPException(
            status_code=404,
            detail="No evidence folder linked."
        )

    project_root = Path(__file__).resolve().parents[2]
    case_folder = project_root / "demo_data" / folder
    file_path = case_folder / "bank.csv"

    if not file_path.is_file() or file_path.is_symlink():
        raise HTTPException(
            status_code=404,
            detail="bank.csv not found or invalid."
        )

    if file_path.stat().st_size > 50 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File exceeds 50 MB limit."
        )

    sha256 = hashlib.sha256(file_path.read_bytes()).hexdigest()

    required_headers = {
        "account_number",
        "transaction_date",
        "transaction_time",
        "transaction_type",
        "amount",
        "counterparty_account",
        "description",
    }

    inserted = 0
    rejected = []

    try:
        with file_path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:
            reader = csv.DictReader(file)

            headers = {
                header.strip() for header in (reader.fieldnames or [])
            }

            if not required_headers.issubset(headers):
                raise HTTPException(
                    status_code=400,
                    detail={
                        "message": "Invalid bank statement headers.",
                        "required_headers": sorted(required_headers),
                    },
                )

            for row_number, row in enumerate(reader, start=2):
                try:
                    account = row["account_number"].strip()
                    transaction_date = date.fromisoformat(
                        row["transaction_date"].strip()
                    )
                    transaction_time = time.fromisoformat(
                        row["transaction_time"].strip()
                    )
                    transaction_type = (
                        row["transaction_type"].strip().upper()
                    )
                    amount = Decimal(row["amount"].strip())
                    counterparty = (
                        row["counterparty_account"].strip()
                    )
                    description = row["description"].strip()

                    if not account or len(account) > 34:
                        raise ValueError("Invalid account number.")

                    if counterparty and len(counterparty) > 34:
                        raise ValueError("Invalid counterparty account.")

                    if transaction_type not in {"CREDIT", "DEBIT"}:
                        raise ValueError(
                            "Transaction type must be CREDIT or DEBIT."
                        )

                    if not amount.is_finite() or amount <= 0:
                        raise ValueError(
                            "Amount must be a positive finite number."
                        )

                    if amount > Decimal("999999999999999.99"):
                        raise ValueError("Amount is too large.")

                    if len(description) > 1000:
                        raise ValueError("Description is too long.")

                    result = db.execute(
                        text("""
                            INSERT INTO bank_records (
                                case_id,
                                account_number,
                                transaction_date,
                                transaction_time,
                                transaction_type,
                                amount,
                                counterparty_account,
                                description,
                                source_file,
                                source_row,
                                source_sha256,
                                imported_by
                            )
                            VALUES (
                                :case_id,
                                :account,
                                :transaction_date,
                                :transaction_time,
                                :transaction_type,
                                :amount,
                                :counterparty,
                                :description,
                                'bank.csv',
                                :source_row,
                                :sha256,
                                :imported_by
                            )
                            ON CONFLICT (
                                case_id, source_file, source_row
                            ) DO NOTHING
                            RETURNING id
                        """),
                        {
                            "case_id": case_id,
                            "account": account,
                            "transaction_date": transaction_date,
                            "transaction_time": transaction_time,
                            "transaction_type": transaction_type,
                            "amount": amount,
                            "counterparty": counterparty or None,
                            "description": description,
                            "source_row": row_number,
                            "sha256": sha256,
                            "imported_by": current_user.id,
                        },
                    )

                    if result.scalar_one_or_none() is not None:
                        inserted += 1

                except (
                    ValueError,
                    TypeError,
                    KeyError,
                    InvalidOperation,
                ) as exc:
                    rejected.append({
                        "row": row_number,
                        "reason": str(exc),
                    })

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "case_id": case_id,
        "source_file": "bank.csv",
        "sha256": sha256,
        "inserted_records": inserted,
        "rejected_records": len(rejected),
        "rejected_rows": rejected,
        "status": "completed",
    }


@router.get("/{case_id}/analysis/bank-summary")
def bank_analysis_summary(
    case_id: int,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer")
    ),
):
    check_case_access(db, case_id, current_user.id)

    totals = db.execute(
        text("""
            SELECT
                COUNT(*) AS transaction_count,
                COALESCE(
                    SUM(amount) FILTER (
                        WHERE transaction_type = 'CREDIT'
                    ), 0
                ) AS total_credits,
                COALESCE(
                    SUM(amount) FILTER (
                        WHERE transaction_type = 'DEBIT'
                    ), 0
                ) AS total_debits
            FROM bank_records
            WHERE case_id = :case_id
        """),
        {"case_id": case_id},
    ).mappings().one()

    accounts = db.execute(
        text("""
            SELECT
                account_number,
                COUNT(*) AS transaction_count,
                COALESCE(
                    SUM(amount) FILTER (
                        WHERE transaction_type = 'CREDIT'
                    ), 0
                ) AS credits,
                COALESCE(
                    SUM(amount) FILTER (
                        WHERE transaction_type = 'DEBIT'
                    ), 0
                ) AS debits
            FROM bank_records
            WHERE case_id = :case_id
            GROUP BY account_number
            ORDER BY account_number
        """),
        {"case_id": case_id},
    ).mappings().all()

    counterparties = db.execute(
        text("""
            SELECT
                account_number,
                counterparty_account,
                COUNT(*) AS transaction_count,
                SUM(amount) AS total_amount
            FROM bank_records
            WHERE case_id = :case_id
              AND counterparty_account IS NOT NULL
              AND counterparty_account <> ''
            GROUP BY account_number, counterparty_account
            ORDER BY total_amount DESC
        """),
        {"case_id": case_id},
    ).mappings().all()

    repeated = db.execute(
        text("""
            SELECT
                account_number,
                counterparty_account,
                amount,
                transaction_type,
                COUNT(*) AS occurrence_count
            FROM bank_records
            WHERE case_id = :case_id
            GROUP BY
                account_number,
                counterparty_account,
                amount,
                transaction_type
            HAVING COUNT(*) > 1
            ORDER BY occurrence_count DESC
        """),
        {"case_id": case_id},
    ).mappings().all()

    return {
        "case_id": case_id,
        "transaction_count": totals["transaction_count"],
        "total_credits": str(totals["total_credits"]),
        "total_debits": str(totals["total_debits"]),
        "accounts": [
            {
                "account_number": row["account_number"],
                "transaction_count": row["transaction_count"],
                "credits": str(row["credits"]),
                "debits": str(row["debits"]),
            }
            for row in accounts
        ],
        "counterparty_flows": [
            {
                "account_number": row["account_number"],
                "counterparty_account": row["counterparty_account"],
                "transaction_count": row["transaction_count"],
                "total_amount": str(row["total_amount"]),
            }
            for row in counterparties
        ],
        "repeated_patterns": [
            {
                "account_number": row["account_number"],
                "counterparty_account": row["counterparty_account"],
                "amount": str(row["amount"]),
                "transaction_type": row["transaction_type"],
                "occurrences": row["occurrence_count"],
            }
            for row in repeated
        ],
        "limitations": [
            "Repeated patterns are indicators for review, not proof of wrongdoing.",
            "No account ownership or phone-number relationship is inferred.",
            "Source records remain the basis for verification."
        ],
        "status": "completed",
    }
