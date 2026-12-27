import os
import secrets
from datetime import timedelta

import jwt
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .audit import audit
from .codes import utcnow
from .db import LoginEvent, LoginSession, User, get_db
from .security import create_access_token, hash_code, read_access_token

REFRESH_LIFETIME = timedelta(days=7)
router = APIRouter(prefix="/api")
bearer = HTTPBearer()


def client_info(request: Request) -> dict:
    return {"ip": request.client.host,
            "user_agent": request.headers.get("user-agent", "unknown")[:200]}


def record_login(db: Session, request: Request, user_id: int, status: str) -> None:
    db.add(LoginEvent(user_id=user_id, status=status, at=utcnow(),
                      **client_info(request)))
    db.commit()


def issue_tokens(response: Response, user: User, session_id: str, secret: str) -> dict:
    response.set_cookie(
        "refresh_token", f"{session_id}.{secret}", httponly=True, samesite="strict",
        secure=os.getenv("COOKIE_SECURE") == "1", path="/api",
        max_age=int(REFRESH_LIFETIME.total_seconds()))
    token = create_access_token(user.id, user.token_version, session_id)
    return {"access_token": token, "token_type": "bearer"}


def start_session(db: Session, request: Request, response: Response, user: User) -> dict:
    session_id, secret = secrets.token_urlsafe(16), secrets.token_urlsafe(32)
    now = utcnow()
    db.add(LoginSession(id=session_id, user_id=user.id, refresh_hash=hash_code(secret),
                        created_at=now, expires_at=now + REFRESH_LIFETIME,
                        **client_info(request)))
    db.commit()
    return issue_tokens(response, user, session_id, secret)


def revoke(db: Session, *conditions) -> int:
    rows = db.execute(update(LoginSession)
                      .where(LoginSession.revoked_at.is_(None), *conditions)
                      .values(revoked_at=utcnow())).rowcount
    db.commit()
    return rows


def current(auth: HTTPAuthorizationCredentials = Depends(bearer),
            db: Session = Depends(get_db)) -> tuple[User, str]:
    """Returns (user, session id). Revoked sessions are rejected immediately."""
    try:
        user_id, version, session_id = read_access_token(auth.credentials)
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, user_id)
    session = db.get(LoginSession, session_id)
    if (user is None or not user.is_active or user.token_version != version
            or session is None or session.revoked_at or session.user_id != user_id):
        raise HTTPException(401, "Invalid or expired token")
    return user, session_id


@router.post("/refresh")
def refresh(response: Response, refresh_token: str = Cookie(""),
            db: Session = Depends(get_db)):
    session_id, _, secret = refresh_token.partition(".")
    session = db.get(LoginSession, session_id)
    if session is None or session.revoked_at or session.expires_at <= utcnow():
        raise HTTPException(401, "Log in again")
    new_secret = secrets.token_urlsafe(32)
    # Rotate only if the old secret is still the current one (atomic).
    rotated = db.execute(
        update(LoginSession)
        .where(LoginSession.id == session_id, LoginSession.revoked_at.is_(None),
               LoginSession.refresh_hash == hash_code(secret))
        .values(refresh_hash=hash_code(new_secret))).rowcount
    db.commit()
    if not rotated:  # an old token came back: assume it was stolen
        revoke(db, LoginSession.id == session_id)
        raise HTTPException(401, "Log in again")
    return issue_tokens(response, db.get(User, session.user_id), session_id, new_secret)


@router.post("/logout")
def logout(request: Request, response: Response, auth=Depends(current), db: Session = Depends(get_db)):
    revoke(db, LoginSession.id == auth[1])
    audit(db, request, auth[0].id, "Logout")
    response.delete_cookie("refresh_token", path="/api")
    return {"message": "Logged out"}


@router.get("/sessions")
def list_sessions(auth=Depends(current), db: Session = Depends(get_db)):
    user, session_id = auth
    rows = db.scalars(select(LoginSession).where(
        LoginSession.user_id == user.id, LoginSession.revoked_at.is_(None),
        LoginSession.expires_at > utcnow()).order_by(LoginSession.created_at.desc()))
    return [{"id": s.id, "device": s.user_agent, "ip": s.ip,
             "created_at": s.created_at.isoformat() + "Z",
             "current": s.id == session_id} for s in rows]


@router.delete("/sessions/{target}")
def revoke_one(target: str, request: Request, auth=Depends(current), db: Session = Depends(get_db)):
    if not revoke(db, LoginSession.id == target, LoginSession.user_id == auth[0].id):
        raise HTTPException(404, "Session not found")
    audit(db, request, auth[0].id, "Session revoked")
    return {"message": "Session revoked"}


@router.delete("/sessions")
def revoke_all(request: Request, response: Response, auth=Depends(current), db: Session = Depends(get_db)):
    revoke(db, LoginSession.user_id == auth[0].id)
    audit(db, request, auth[0].id, "Logged out everywhere")
    response.delete_cookie("refresh_token", path="/api")
    return {"message": "Logged out everywhere"}


@router.get("/history")
def history(auth=Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(select(LoginEvent).where(LoginEvent.user_id == auth[0].id)
                      .order_by(LoginEvent.id.desc()).limit(20))
    return [{"id": e.id, "status": e.status, "device": e.user_agent, "ip": e.ip,
             "at": e.at.isoformat() + "Z"} for e in rows]
