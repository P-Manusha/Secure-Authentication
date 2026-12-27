from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .audit import audit
from .db import Event, LoginSession, User, get_db
from .sessions import current, revoke

router = APIRouter(prefix="/api/admin")


def require(*roles):
    def check(auth=Depends(current)) -> User:
        if auth[0].role not in roles:
            raise HTTPException(403, "Not allowed")
        return auth[0]
    return check


class UserChange(BaseModel):
    role: Literal["user", "manager", "admin"]
    is_active: bool


@router.get("/users", dependencies=[Depends(require("admin", "manager"))])
def users(page: int = 1, db: Session = Depends(get_db)):
    rows = db.scalars(select(User).order_by(User.id)
                      .offset((max(page, 1) - 1) * 50).limit(50))
    return [{"id": u.id, "name": u.name, "email": u.email, "role": u.role,
             "is_active": u.is_active} for u in rows]


@router.patch("/users/{user_id}")
def change_user(user_id: int, data: UserChange, request: Request,
                admin: User = Depends(require("admin")), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    if user.id == admin.id:  # so an admin cannot lock out the last admin (self)
        raise HTTPException(400, "You cannot change your own account")
    user.role, user.is_active = data.role, data.is_active
    revoke(db, LoginSession.user_id == user.id)
    state = "active" if data.is_active else "disabled"
    audit(db, request, user.id, f"Account set to {data.role}, {state}", admin.id, True)
    return {"message": "Updated"}


@router.get("/audit", dependencies=[Depends(require("admin"))])
def audit_log(db: Session = Depends(get_db)):
    rows = db.scalars(select(Event).order_by(Event.id.desc()).limit(100))
    emails = dict(db.execute(select(User.id, User.email)).all())
    return [{"id": e.id, "user_id": emails.get(e.user_id), "actor_id": emails.get(e.actor_id),
             "action": e.action, "ip": e.ip, "at": e.at.isoformat() + "Z"} for e in rows]
