
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.models import (
    Session as DbSessionModel,
    User,
    CaseAccess,
    InvestigationCase,
)
from app.security import hash_session_token


bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: DbSession = Depends(get_db),
):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    token_hash = hash_session_token(credentials.credentials)

    session = db.execute(
        select(DbSessionModel).where(
            DbSessionModel.token_hash == token_hash
        )
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)

    if session is None or session.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Invalid session")

    expiry = session.expires_at

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= now:
        raise HTTPException(status_code=401, detail="Session expired")

    user = db.get(User, session.user_id)

    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Inactive account")

    return user


def require_roles(*allowed_roles: str):
    def dependency(user: User = Depends(get_current_user)):
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return user

    return dependency


def verify_case_access(
    db: DbSession,
    case_id: int,
    current_user: User,
):
    if current_user.role == "administrator":
        case = db.execute(
            select(InvestigationCase).where(
                InvestigationCase.id == case_id
            )
        ).scalar_one_or_none()

        if case is None:
            raise HTTPException(
                status_code=404,
                detail="Case not found or access denied.",
            )

        return

    access = db.execute(
        select(CaseAccess).where(
            CaseAccess.case_id == case_id,
            CaseAccess.user_id == current_user.id,
        )
    ).scalar_one_or_none()

    if access is None:
        raise HTTPException(
            status_code=404,
            detail="Case not found or access denied.",
        )
