
import csv
import hashlib
import re
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.dependencies import require_roles
from app.models import User, CaseAccess

router = APIRouter(prefix="/cases", tags=["Subscriber CAF"])


@router.post("/{case_id}/evidence/caf/import")
def import_caf(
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
    file_path = case_folder / "caf.csv"

    if not file_path.is_file() or file_path.is_symlink():
        raise HTTPException(
            status_code=404,
            detail="caf.csv not found or invalid."
        )

    if file_path.stat().st_size > 50 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File exceeds 50 MB limit."
        )

    sha256 = hashlib.sha256(file_path.read_bytes()).hexdigest()

    required_headers = {
        "subscriber_number",
        "customer_name",
        "address",
        "id_type",
        "activation_date",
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
                        "message": "Invalid CAF headers.",
                        "required_headers": sorted(required_headers),
                    },
                )

            for row_number, row in enumerate(reader, start=2):
                try:
                    subscriber = row["subscriber_number"].strip()
                    name = row["customer_name"].strip()
                    address = row["address"].strip()
                    id_type = row["id_type"].strip()
                    activation = date.fromisoformat(
                        row["activation_date"].strip()
                    )

                    if not re.fullmatch(r"\d{7,15}", subscriber):
                        raise ValueError("Invalid subscriber number.")

                    if not name or len(name) > 200:
                        raise ValueError("Invalid customer name.")

                    if not address or len(address) > 1000:
                        raise ValueError("Invalid address.")

                    if not id_type or len(id_type) > 50:
                        raise ValueError("Invalid ID type.")

                    db.execute(
                        text("""
                            INSERT INTO caf_records (
                                case_id,
                                subscriber_number,
                                customer_name,
                                address,
                                id_type,
                                activation_date,
                                source_file,
                                source_row,
                                source_sha256,
                                imported_by
                            )
                            VALUES (
                                :case_id,
                                :subscriber,
                                :name,
                                :address,
                                :id_type,
                                :activation,
                                'caf.csv',
                                :source_row,
                                :sha256,
                                :imported_by
                            )
                            ON CONFLICT (
                                case_id, source_file, source_row
                            ) DO NOTHING
                        """),
                        {
                            "case_id": case_id,
                            "subscriber": subscriber,
                            "name": name,
                            "address": address,
                            "id_type": id_type,
                            "activation": activation,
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

    except Exception:
        db.rollback()
        raise

    return {
        "case_id": case_id,
        "source_file": "caf.csv",
        "sha256": sha256,
        "inserted_records": inserted,
        "rejected_records": len(rejected),
        "rejected_rows": rejected,
        "status": "completed",
    }
