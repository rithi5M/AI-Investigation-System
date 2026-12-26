from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.storage import get_evidence_root
from app.dependencies import require_roles, verify_case_access
from app.models import User, InvestigationCase
from app.audit import append_audit

router = APIRouter(prefix="/cases", tags=["Case Folders"])

BASE_DIR = get_evidence_root()


class FolderLinkRequest(BaseModel):
    folder_name: str


class FolderLinkResponse(BaseModel):
    case_id: int
    folder_name: str
    status: str


@router.post("/{case_id}/folder", response_model=FolderLinkResponse)
def link_folder(
    case_id: int,
    data: FolderLinkRequest,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("administrator", "investigating_officer")
    ),
):
    name = data.folder_name.strip()

    if (
        not name
        or name in {".", ".."}
        or "/" in name
        or "\\" in name
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid folder name."
        )

    case = db.execute(
        select(InvestigationCase).where(
            InvestigationCase.id == case_id
        )
    ).scalar_one_or_none()

    if case is None:
        raise HTTPException(
            status_code=404,
            detail="Case not found."
        )

    verify_case_access(db, case_id, current_user)

    folder = (BASE_DIR / name).resolve()

    if not folder.is_relative_to(BASE_DIR):
        raise HTTPException(
            status_code=400,
            detail="Invalid folder path."
        )

    if not folder.exists() or not folder.is_dir():
        raise HTTPException(
            status_code=404,
            detail="Folder not found."
        )

    try:
        db.execute(
            text("""
                INSERT INTO case_folders
                    (case_id, folder_name, linked_by)
                VALUES
                    (:case_id, :folder_name, :linked_by)
            """),
            {
                "case_id": case_id,
                "folder_name": name,
                "linked_by": current_user.id,
            },
        )

        append_audit(
            db,
            current_user.id,
            "case.folder_linked",
            {
                "case_id": case_id,
                "folder_name": name,
            },
        )

        db.commit()

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A folder is already linked to this case."
        )

    return FolderLinkResponse(
        case_id=case_id,
        folder_name=name,
        status="Folder linked successfully."
    )

