
import csv
import hashlib
import re
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.dependencies import require_roles
from app.models import User, CaseAccess

router = APIRouter(prefix="/cases", tags=["IPDR Evidence"])


@router.post("/{case_id}/evidence/ipdr/import")
def import_ipdr(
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
    file_path = case_folder / "ipdr.csv"

    if not file_path.is_file() or file_path.is_symlink():
        raise HTTPException(
            status_code=404,
            detail="ipdr.csv not found or invalid."
        )

    if file_path.stat().st_size > 50 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File exceeds 50 MB limit."
        )

    sha256 = hashlib.sha256(file_path.read_bytes()).hexdigest()

    required_headers = {
        "ip_address",
        "subscriber_number",
        "session_start",
        "session_end",
        "data_volume_mb",
    }

    inserted = 0
    rejected = []

    try:
        with file_path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:
            reader = csv.DictReader(file)

            if not reader.fieldnames or not required_headers.issubset(
                set(reader.fieldnames)
            ):
                raise HTTPException(
                    status_code=400,
                    detail={
                        "message": "Invalid IPDR headers.",
                        "required_headers": sorted(required_headers),
                    },
                )

            for row_number, row in enumerate(reader, start=2):
                try:
                    ip_address = row["ip_address"].strip()
                    subscriber = row["subscriber_number"].strip()
                    start = datetime.fromisoformat(
                        row["session_start"].strip()
                    )
                    end = datetime.fromisoformat(
                        row["session_end"].strip()
                    )
                    volume = float(row["data_volume_mb"])

                    if not re.fullmatch(r"\d{7,15}", subscriber):
                        raise ValueError("Invalid subscriber number.")

                    if start.tzinfo is None or end.tzinfo is None:
                        raise ValueError(
                            "Session timestamps must include timezone."
                        )

                    if end < start:
                        raise ValueError(
                            "Session end cannot be before session start."
                        )

                    if not 0 <= volume <= 10**9:
                        raise ValueError("Invalid data volume.")

                    if not ip_address or len(ip_address) > 45:
                        raise ValueError("Invalid IP address.")

                    db.execute(
                        text("""
                            INSERT INTO ipdr_records (
                                case_id, ip_address, subscriber_number,
                                session_start, session_end,
                                data_volume_mb, source_file,
                                source_row, source_sha256, imported_by
                            )
                            VALUES (
                                :case_id, :ip_address, :subscriber,
                                :start, :end, :volume,
                                'ipdr.csv', :source_row,
                                :sha256, :imported_by
                            )
                            ON CONFLICT (
                                case_id, source_file, source_row
                            ) DO NOTHING
                        """),
                        {
                            "case_id": case_id,
                            "ip_address": ip_address,
                            "subscriber": subscriber,
                            "start": start,
                            "end": end,
                            "volume": volume,
                            "source_row": row_number,
                            "sha256": sha256,
                            "imported_by": current_user.id,
                        },
                    )

                    inserted += 1

                except (ValueError, TypeError, KeyError) as exc:
                    rejected.append({
                        "row": row_number,
                        "reason": str(exc),
                    })

        db.commit()

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    return {
        "case_id": case_id,
        "source_file": "ipdr.csv",
        "sha256": sha256,
        "inserted_records": inserted,
        "rejected_records": len(rejected),
        "rejected_rows": rejected,
        "status": "completed",
    }
