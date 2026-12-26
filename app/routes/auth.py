from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession
from app.db import get_db
from app.models import User, Session as DbSessionModel
from app.schemas import LoginRequest, LoginResponse, UserView
from app.security import verify_password, new_session_token, hash_session_token, session_expiry
from app.dependencies import get_current_user
from app.audit import append_audit
from app.config import settings

router = APIRouter(prefix="/auth", tags=["authentication"])

@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: DbSession = Depends(get_db)):
    user = db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(user.password_hash, payload.password):
        # Avoid revealing whether the username exists.
        append_audit(db, user.id if user else None, "auth.login_failed", {"username": payload.username})
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = new_session_token()
    expires = session_expiry()
    db.add(DbSessionModel(user_id=user.id, token_hash=hash_session_token(token), expires_at=expires))
    append_audit(db, user.id, "auth.login_succeeded", {})
    db.commit()
    return LoginResponse(
        access_token=token,
        expires_in_minutes=settings.session_ttl_minutes,
        user=UserView(id=user.id, username=user.username, role=user.role, is_active=user.is_active),
    )

@router.post("/logout")
def logout(user: User = Depends(get_current_user), db: DbSession = Depends(get_db),
           credentials = Depends(__import__("app.dependencies", fromlist=["bearer"]).bearer)):
    # Resolve the exact presented token and revoke only that session.
    token_hash = hash_session_token(credentials.credentials)
    session = db.execute(select(DbSessionModel).where(DbSessionModel.token_hash == token_hash)).scalar_one()
    session.revoked_at = datetime.now(timezone.utc)
    append_audit(db, user.id, "auth.logout", {})
    db.commit()
    return {"status": "logged_out"}

@router.get("/me", response_model=UserView)
def me(user: User = Depends(get_current_user)):
    return UserView(id=user.id, username=user.username, role=user.role, is_active=user.is_active)
