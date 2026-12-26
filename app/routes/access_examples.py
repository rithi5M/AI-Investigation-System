from fastapi import APIRouter, Depends
from app.dependencies import require_roles
from app.models import User

router = APIRouter(tags=["permission examples"])

@router.get("/officer/workspace")
def officer_workspace(user: User = Depends(require_roles("investigating_officer"))):
    # Demonstrates server-side role enforcement. Case APIs arrive in Phase 2.
    return {"message": "Officer-only endpoint", "actor": user.username}
