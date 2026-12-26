
import csv
import hashlib
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.dependencies import require_roles
from app.models import User, CaseAccess
from app.audit import append_audit

router = APIRouter(prefix="/cases", tags=["CDR Import"])

BASE_DIR = (
    Path(__file__).resolve().parents[2] / "demo_data"
).resolve()


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@router.post("/{case_id}/evidence/cdr/import")
def import_cdr(
    case_id: int,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer")
    ),
):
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

    linked_folder = db.execute(
        text("""
            SELECT folder_name
            FROM case_folders
            WHERE case_id = :case_id
        """),
        {"case_id": case_id},
    ).scalar_one_or_none()

    if linked_folder is None:
        raise HTTPException(
            status_code=404,
            detail="No folder linked to this case."
        )

    folder = (BASE_DIR / linked_folder).resolve()

    if not folder.is_relative_to(BASE_DIR) or not folder.is_dir():
        raise HTTPException(
            status_code=400,
            detail="Invalid linked folder."
        )

    path = folder / "cdr.csv"

    if path.is_symlink() or not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="cdr.csv not found."
        )

    path = path.resolve()

    if not path.is_relative_to(folder):
        raise HTTPException(
            status_code=400,
            detail="Invalid evidence file."
        )

    if path.stat().st_size > 50 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="CDR file exceeds 50 MB."
        )

    source_hash = file_hash(path)

    inserted = 0
    rejected = []

    try:
        with path.open(
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as csv_file:

            reader = csv.DictReader(csv_file)

            required = {
                "caller",
                "receiver",
                "call_date",
                "call_time",
                "duration_seconds",
                "call_type",
            }

            if not reader.fieldnames or not required.issubset(
                set(reader.fieldnames)
            ):
                raise HTTPException(
                    status_code=400,
                    detail="CDR CSV headers do not match the required format."
                )

            for row_number, row in enumerate(reader, start=2):
                try:
                    caller = row["caller"].strip()
                    receiver = row["receiver"].strip()
                    call_date = datetime.strptime(
                        row["call_date"].strip(), "%Y-%m-%d"
                    ).date()
                    call_time = datetime.strptime(
                        row["call_time"].strip(), "%H:%M:%S"
                    ).time()
                    duration = int(row["duration_seconds"].strip())
                    call_type = row["call_type"].strip().upper()

                    if not caller.isdigit() or not receiver.isdigit():
                        raise ValueError("Phone numbers must contain digits only.")

                    if not (7 <= len(caller) <= 15):
                        raise ValueError("Invalid caller number length.")

                    if not (7 <= len(receiver) <= 15):
                        raise ValueError("Invalid receiver number length.")

                    if duration < 0:
                        raise ValueError("Duration cannot be negative.")

                    if call_type not in {
                        "INCOMING", "OUTGOING", "MISSED"
                    }:
                        raise ValueError("Invalid call type.")

                    result = db.execute(
                        text("""
                            INSERT INTO cdr_records (
                                case_id, caller, receiver,
                                call_date, call_time,
                                duration_seconds, call_type,
                                source_file, source_row,
                                source_sha256, imported_by
                            )
                            VALUES (
                                :case_id, :caller, :receiver,
                                :call_date, :call_time,
                                :duration, :call_type,
                                :source_file, :source_row,
                                :source_sha256, :imported_by
                            )
                            ON CONFLICT (case_id, source_file, source_row)
                            DO NOTHING
                        """),
                        {
                            "case_id": case_id,
                            "caller": caller,
                            "receiver": receiver,
                            "call_date": call_date,
                            "call_time": call_time,
                            "duration": duration,
                            "call_type": call_type,
                            "source_file": path.name,
                            "source_row": row_number,
                            "source_sha256": source_hash,
                            "imported_by": current_user.id,
                        },
                    )

                    if result.rowcount == 1:
                        inserted += 1

                except (ValueError, TypeError, KeyError) as error:
                    rejected.append({
                        "row": row_number,
                        "reason": str(error)
                    })

        append_audit(
            db,
            current_user.id,
            "evidence.cdr_imported",
            {
                "case_id": case_id,
                "inserted": inserted,
                "rejected": len(rejected),
                "source_file": path.name,
                "source_sha256": source_hash,
            }
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "case_id": case_id,
        "source_file": path.name,
        "sha256": source_hash,
        "inserted_records": inserted,
        "rejected_records": len(rejected),
        "rejected_rows": rejected,
        "status": "completed"
    }
