from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.dependencies import require_roles
from app.models import User, InvestigationCase, CaseAccess
from app.audit import append_audit


router = APIRouter(prefix="/cases", tags=["Case Management"])


# =========================
# REQUEST SCHEMA
# =========================

class CaseCreate(BaseModel):
    case_number: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None


# =========================
# RESPONSE SCHEMA
# =========================

class CaseResponse(BaseModel):
    id: int
    case_number: str
    title: str
    description: str | None
    status: str


# =========================
# CREATE A CASE
# =========================

@router.post("/", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_case(
    data: CaseCreate,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer", "administrator")
    ),
):
    case = InvestigationCase(
        case_number=data.case_number.strip(),
        title=data.title.strip(),
        description=data.description,
        created_by=current_user.id,
    )

    db.add(case)

    try:
        db.flush()

        access = CaseAccess(
            case_id=case.id,
            user_id=current_user.id,
            granted_by=current_user.id,
        )

        db.add(access)

        append_audit(
            db,
            current_user.id,
            "case.created",
            {
                "case_id": case.id,
                "case_number": case.case_number,
            },
        )

        db.commit()
        db.refresh(case)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Case number already exists.",
        )

    return CaseResponse(
        id=case.id,
        case_number=case.case_number,
        title=case.title,
        description=case.description,
        status=case.status,
    )


# =========================
# LIST CASES
# =========================

@router.get("/", response_model=list[CaseResponse])
def list_cases(
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer", "administrator")
    ),
):
    if current_user.role == "administrator":
        cases = db.execute(
            select(InvestigationCase)
            .order_by(InvestigationCase.created_at.desc())
        ).scalars().all()

    else:
        cases = db.execute(
            select(InvestigationCase)
            .join(
                CaseAccess,
                CaseAccess.case_id == InvestigationCase.id,
            )
            .where(CaseAccess.user_id == current_user.id)
            .order_by(InvestigationCase.created_at.desc())
        ).scalars().all()

    return [
        CaseResponse(
            id=case.id,
            case_number=case.case_number,
            title=case.title,
            description=case.description,
            status=case.status,
        )
        for case in cases
    ]


# =========================
# VIEW ONE CASE
# =========================

@router.get("/{case_id}", response_model=CaseResponse)
def get_case(
    case_id: int,
    db: DbSession = Depends(get_db),
    current_user: User = Depends(
        require_roles("investigating_officer", "administrator")
    ),
):
    if current_user.role == "administrator":
        case = db.execute(
            select(InvestigationCase).where(
                InvestigationCase.id == case_id
            )
        ).scalar_one_or_none()

    else:
        case = db.execute(
            select(InvestigationCase)
            .join(
                CaseAccess,
                CaseAccess.case_id == InvestigationCase.id,
            )
            .where(
                InvestigationCase.id == case_id,
                CaseAccess.user_id == current_user.id,
            )
        ).scalar_one_or_none()

    if case is None:
        raise HTTPException(
            status_code=404,
            detail="Case not found or access denied.",
        )

    return CaseResponse(
        id=case.id,
        case_number=case.case_number,
        title=case.title,
        description=case.description,
        status=case.status,
    )
