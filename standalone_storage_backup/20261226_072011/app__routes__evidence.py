import csv
import hashlib
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.dependencies import require_roles
from app.models import User, CaseAccess
from app.audit import append_audit

router = APIRouter(prefix="/cases", tags=["Evidence Management"])

BASE_DIR = (
    Path(__file__).resolve().parents[2] / "demo_data"
).resolve()

MAX_FILE_SIZE = 50 * 1024 * 1024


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


def calculate_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()

    with file_path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


@router.get("/{case_id}/evidence/scan")
def scan_evidence(
    case_id: int,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer")
    ),
):
    check_case_access(db, case_id, current_user.id)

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

    if not folder.is_relative_to(BASE_DIR):
        raise HTTPException(
            status_code=400,
            detail="Invalid folder path."
        )

    if not folder.exists() or not folder.is_dir():
        raise HTTPException(
            status_code=404,
            detail="Linked folder does not exist."
        )

    results = []
    observed_names = set()

    for file_path in sorted(folder.iterdir()):
        if file_path.suffix.lower() != ".csv":
            continue

        if file_path.is_symlink() or not file_path.is_file():
            continue

        resolved = file_path.resolve()

        if not resolved.is_relative_to(folder):
            continue

        observed_names.add(file_path.name)

        if resolved.stat().st_size > MAX_FILE_SIZE:
            results.append({
                "file": file_path.name,
                "status": "REJECTED",
                "reason": "File exceeds 50 MB limit."
            })
            continue

        try:
            with resolved.open(
                "r",
                encoding="utf-8-sig",
                newline=""
            ) as csv_file:
                reader = csv.reader(csv_file)
                headers = next(reader, [])
                row_count = sum(1 for row in reader)

            current_hash = calculate_sha256(resolved)
            file_size = resolved.stat().st_size

            inserted = db.execute(
                text("""
                    INSERT INTO evidence_integrity_baselines (
                        case_id,
                        file_name,
                        sha256,
                        file_size,
                        registered_by
                    )
                    VALUES (
                        :case_id,
                        :file_name,
                        :sha256,
                        :file_size,
                        :registered_by
                    )
                    ON CONFLICT (case_id, file_name)
                    DO NOTHING
                    RETURNING file_name
                """),
                {
                    "case_id": case_id,
                    "file_name": file_path.name,
                    "sha256": current_hash,
                    "file_size": file_size,
                    "registered_by": current_user.id,
                },
            ).scalar_one_or_none()

            baseline = db.execute(
                text("""
                    SELECT sha256, file_size, registered_at
                    FROM evidence_integrity_baselines
                    WHERE case_id = :case_id
                    AND file_name = :file_name
                """),
                {
                    "case_id": case_id,
                    "file_name": file_path.name,
                },
            ).mappings().one()

            if inserted is not None:
                status = "BASELINED"
            elif baseline["sha256"].strip() != current_hash:
                status = "MODIFIED"
            else:
                status = "INTACT"

            results.append({
                "file": file_path.name,
                "headers": headers,
                "data_rows": row_count,
                "sha256": current_hash,
                "baseline_sha256": baseline["sha256"].strip(),
                "file_size": file_size,
                "baseline_file_size": baseline["file_size"],
                "baseline_registered_at": baseline["registered_at"].isoformat(),
                "status": status
            })

        except (UnicodeDecodeError, csv.Error, OSError) as error:
            results.append({
                "file": file_path.name,
                "status": "REJECTED",
                "reason": str(error)
            })

    baselines = db.execute(
        text("""
            SELECT file_name, sha256, registered_at
            FROM evidence_integrity_baselines
            WHERE case_id = :case_id
        """),
        {"case_id": case_id},
    ).mappings().all()

    for baseline in baselines:
        if baseline["file_name"] not in observed_names:
            results.append({
                "file": baseline["file_name"],
                "status": "MISSING",
                "baseline_sha256": baseline["sha256"].strip(),
                "baseline_registered_at": baseline["registered_at"].isoformat()
            })

    status_counts = {}

    for result in results:
        status = result["status"].upper()
        status_counts[status] = status_counts.get(status, 0) + 1

    # Record the existing security audit event.
    append_audit(
        db,
        current_user.id,
        "evidence.integrity_scanned",
        {
            "case_id": case_id,
            "files_found": len(observed_names),
            "status_counts": status_counts
        }
    )

    # Save a permanent detailed scan history record.
    db.execute(
        text("""
            INSERT INTO evidence_scan_history (
                case_id,
                scanned_by,
                files_found,
                status_counts,
                file_results
            )
            VALUES (
                :case_id,
                :scanned_by,
                :files_found,
                CAST(:status_counts AS jsonb),
                CAST(:file_results AS jsonb)
            )
        """),
        {
            "case_id": case_id,
            "scanned_by": current_user.id,
            "files_found": len(observed_names),
            "status_counts": json.dumps(status_counts),
            "file_results": json.dumps(results),
        }
    )

    db.commit()

    return {
        "case_id": case_id,
        "folder": linked_folder,
        "files_found": len(observed_names),
        "status_counts": status_counts,
        "files": results,
        "integrity_note": (
            "BASELINED means the first observed hash was registered. "
            "INTACT means the current hash matches that baseline. "
            "MODIFIED means the hashes differ. "
            "MISSING means a previously registered file was not found. "
            "A baseline does not establish the file's integrity before registration."
        )
    }


@router.get("/{case_id}/evidence/history")
def get_evidence_history(
    case_id: int,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer")
    ),
):
    check_case_access(db, case_id, current_user.id)

    history = db.execute(
        text("""
            SELECT
                id,
                case_id,
                scanned_by,
                scanned_at,
                files_found,
                status_counts,
                file_results
            FROM evidence_scan_history
            WHERE case_id = :case_id
            ORDER BY scanned_at DESC, id DESC
            LIMIT 100
        """),
        {"case_id": case_id},
    ).mappings().all()

    return {
        "case_id": case_id,
        "total_scans": len(history),
        "history": [
            {
                "id": item["id"],
                "case_id": item["case_id"],
                "scanned_by": item["scanned_by"],
                "scanned_at": item["scanned_at"].isoformat(),
                "files_found": item["files_found"],
                "status_counts": item["status_counts"],
                "files": item["file_results"],
            }
            for item in history
        ]
    }