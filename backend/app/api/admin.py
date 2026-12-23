from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import require_admin
from app.db.session import get_db
from app.models import AuditLog, User
from app.schemas import AuditOut, RoleUpdateIn, UserOut
from app.services.audit import log_audit

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/users", response_model=list[UserOut])
def list_users(user: User = Depends(require_admin), db: Session = Depends(get_db)) -> list:
    return db.query(User).order_by(User.id.asc()).all()


@router.patch("/users/{user_id}/role", response_model=UserOut)
def update_role(
    user_id: int,
    payload: RoleUpdateIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> User:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    if target.id == admin.id and payload.role != "admin":
        raise HTTPException(status_code=400, detail="You cannot remove your own admin role")
    old_role = target.role
    target.role = payload.role
    log_audit(
        db,
        admin.id,
        "user_role_changed",
        "user",
        target.id,
        {"from": old_role, "to": payload.role},
    )
    db.commit()
    db.refresh(target)
    return target


@router.get("/audit", response_model=list[AuditOut])
def list_audit(
    admin: User = Depends(require_admin), db: Session = Depends(get_db), limit: int = 200
) -> list:
    limit = max(1, min(limit, 500))
    return db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
