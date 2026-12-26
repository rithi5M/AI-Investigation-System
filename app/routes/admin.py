from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.dependencies import require_roles
from app.models import User, AuditLog
from app.security import hash_password
from app.audit import append_audit, verify_audit_chain

router = APIRouter(prefix="/admin", tags=["administrator"])


class CreateUserRequest(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-zA-Z0-9._-]+$"
    )
    password: str = Field(min_length=12, max_length=256)
    role: str = Field(
        pattern=r"^(investigating_officer|administrator)$"
    )


class ChangeUsernameRequest(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-zA-Z0-9._-]+$"
    )


@router.get("/users")
def list_users(
    _: User = Depends(require_roles("administrator")),
    db: DbSession = Depends(get_db)
):
    users = db.execute(
        select(User).order_by(User.id.asc())
    ).scalars().all()

    return [
        {
            "id": u.id,
            "username": u.username,
            "role": u.role,
            "is_active": u.is_active,
            "created_at": u.created_at.isoformat()
        }
        for u in users
    ]


@router.post("/users", status_code=201)
def create_user(
    payload: CreateUserRequest,
    actor: User = Depends(require_roles("administrator")),
    db: DbSession = Depends(get_db)
):
    username = payload.username.strip()

    existing = db.execute(
        select(User).where(User.username == username)
    ).scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Username already exists"
        )

    user = User(
        username=username,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True
    )

    db.add(user)
    db.flush()

    append_audit(
        db,
        actor.id,
        "admin.user_created",
        {
            "target_user_id": user.id,
            "role": user.role
        }
    )

    db.commit()

    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "is_active": user.is_active
    }


@router.patch("/me/username")
def change_my_username(
    payload: ChangeUsernameRequest,
    actor: User = Depends(require_roles("administrator")),
    db: DbSession = Depends(get_db)
):
    new_username = payload.username.strip()

    if new_username == actor.username:
        return {
            "id": actor.id,
            "username": actor.username,
            "role": actor.role,
            "is_active": actor.is_active
        }

    existing = db.execute(
        select(User).where(User.username == new_username)
    ).scalar_one_or_none()

    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="Username already exists"
        )

    old_username = actor.username
    actor.username = new_username

    append_audit(
        db,
        actor.id,
        "admin.username_changed",
        {
            "old_username": old_username,
            "new_username": new_username
        }
    )

    db.commit()

    return {
        "id": actor.id,
        "username": actor.username,
        "role": actor.role,
        "is_active": actor.is_active
    }


@router.post("/users/{user_id}/deactivate")
def deactivate_user(
    user_id: int,
    actor: User = Depends(require_roles("administrator")),
    db: DbSession = Depends(get_db)
):
    if actor.id == user_id:
        raise HTTPException(
            status_code=400,
            detail="Administrators cannot deactivate their own account"
        )

    target = db.get(User, user_id)

    if target is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    if not target.is_active:
        return {"status": "already_inactive"}

    target.is_active = False

    append_audit(
        db,
        actor.id,
        "admin.user_deactivated",
        {"target_user_id": target.id}
    )

    db.commit()

    return {
        "status": "deactivated",
        "user_id": target.id
    }


@router.get("/audit")
def read_audit(
    limit: int = 100,
    actor: User = Depends(require_roles("administrator")),
    db: DbSession = Depends(get_db)
):
    if limit < 1 or limit > 500:
        raise HTTPException(
            status_code=400,
            detail="limit must be between 1 and 500"
        )

    valid, first_invalid_id = verify_audit_chain(db)

    rows = db.execute(
        select(AuditLog)
        .order_by(AuditLog.id.desc())
        .limit(limit)
    ).scalars().all()

    return {
        "chain_valid": valid,
        "first_invalid_entry_id": first_invalid_id,
        "events": [
            {
                "id": r.id,
                "actor_user_id": r.actor_user_id,
                "action": r.action,
                "event_time": r.event_time.isoformat(),
                "details": r.details_json,
                "previous_hash": r.previous_hash,
                "entry_hash": r.entry_hash
            }
            for r in rows
        ]
    }
