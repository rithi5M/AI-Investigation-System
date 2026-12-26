
import csv
import hashlib
import re
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.storage import get_evidence_root
from app.dependencies import require_roles, verify_case_access
from app.models import User

router = APIRouter(prefix="/cases", tags=["Subscriber CAF"])


@router.post("/{case_id}/evidence/caf/import")
def import_caf(
    case_id: int,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer", "administrator")
    ),
):
    verify_case_access(db, case_id, current_user)

    folder = db.execute(
        text("""
            SELECT folder_name FROM case_folders
            WHERE case_id = :case_id
        """),
        {"case_id": case_id},
    ).scalar_one_or_none()

    if not folder:
        raise HTTPException(status_code=404, detail="No evidence folder linked.")

    case_folder = (get_evidence_root() / folder).resolve()
    root = get_evidence_root().resolve()

    if not case_folder.is_relative_to(root) or not case_folder.is_dir():
        raise HTTPException(status_code=400, detail="Invalid linked folder.")

    file_path = case_folder / "caf.csv"

    if file_path.is_symlink() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="caf.csv not found or invalid.")

    if file_path.stat().st_size > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 50 MB limit.")

    sha256 = hashlib.sha256(file_path.read_bytes()).hexdigest()

    required_headers = {
        "subscriber_number", "customer_name", "address",
        "id_type", "activation_date",
    }

    inserted = 0
    rejected = []

    try:
        with file_path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            headers = {h.strip() for h in (reader.fieldnames or [])}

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
                    activation = date.fromisoformat(row["activation_date"].strip())

                    if not re.fullmatch(r"\d{7,15}", subscriber):
                        raise ValueError("Invalid subscriber number.")
                    if not name or len(name) > 200:
                        raise ValueError("Invalid customer name.")
                    if not address or len(address) > 1000:
                        raise ValueError("Invalid address.")
                    if not id_type or len(id_type) > 50:
                        raise ValueError("Invalid ID type.")

                    result = db.execute(
                        text("""
                            INSERT INTO caf_records (
                                case_id, subscriber_number, customer_name,
                                address, id_type, activation_date,
                                source_file, source_row, source_sha256,
                                imported_by
                            )
                            VALUES (
                                :case_id, :subscriber, :name, :address,
                                :id_type, :activation, 'caf.csv',
                                :source_row, :sha256, :imported_by
                            )
                            ON CONFLICT (case_id, source_file, source_row)
                            DO NOTHING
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

                    if result.rowcount == 1:
                        inserted += 1

                except (ValueError, TypeError, KeyError) as exc:
                    rejected.append({"row": row_number, "reason": str(exc)})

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
