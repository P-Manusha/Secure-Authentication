import os
from datetime import timedelta
from pathlib import Path

from fastapi import (BackgroundTasks, Depends, FastAPI, HTTPException, Request,
                     Response)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import account, admin
from .audit import audit
from .codes import send_code, use_code, utcnow
from .db import Base, LoginEvent, LoginSession, User, engine, get_db
from .limits import rate_limit
from .schemas import CodeText, Password
from .security import DUMMY_HASH, hasher, verify_password
from .twofactor import second_factor_ok
from .sessions import current, record_login, revoke, router, start_session

MAX_ATTEMPTS = 5
LOCK_TIME = timedelta(minutes=15)

Base.metadata.create_all(engine)
app = FastAPI()
LIMITED = [Depends(rate_limit)]


class EmailIn(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def lowercase(cls, value: str) -> str:
        return value.lower()


class LoginIn(EmailIn):
    password: str = Field(max_length=128)
    otp: str = Field("", max_length=32)


class RegisterIn(EmailIn):
    name: str = Field(min_length=2, max_length=60)
    password: Password


class VerifyIn(LoginIn):
    code: CodeText


class ResetIn(EmailIn):
    code: CodeText
    password: Password


def find_user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


SENT = {"message": "If the address is eligible, a code has been sent"}


@app.post("/api/register", status_code=202, dependencies=LIMITED)
def register(data: RegisterIn, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    password_hash = hasher.hash(data.password)  # same work for every email
    user = find_user(db, data.email)
    if user is None:
        user = User(email=data.email)
        db.add(user)
    if not user.is_verified:  # never touch a verified account
        user.name = data.name
        user.password_hash = password_hash
        try:
            db.commit()
        except IntegrityError:  # two registrations raced
            db.rollback()
            return SENT
        audit(db, request, user.id, "Registration submitted")
        send_code(db, user, "verify", tasks)
    return SENT


@app.post("/api/verify", dependencies=LIMITED)
def verify(data: VerifyIn, request: Request, db: Session = Depends(get_db)):
    user = find_user(db, data.email)
    # The password is required too, so nobody can verify an account
    # that someone else created with their email address.
    if (user is None or user.is_verified
            or not use_code(db, user, "verify", data.code,
                            lambda: verify_password(user.password_hash, data.password))):
        db.commit()
        raise HTTPException(400, "Invalid or expired code or password")
    user.is_verified = True
    audit(db, request, user.id, "Email verified")
    return {"message": "Email verified. Log in."}


@app.post("/api/resend", status_code=202, dependencies=LIMITED)
def resend(data: EmailIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user = find_user(db, data.email)
    if user and not user.is_verified:
        send_code(db, user, "verify", tasks)
    return SENT


@app.post("/api/forgot-password", status_code=202, dependencies=LIMITED)
def forgot(data: EmailIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user = find_user(db, data.email)
    if user and user.is_verified:
        send_code(db, user, "reset", tasks)
    return SENT


@app.post("/api/reset-password", dependencies=LIMITED)
def reset(data: ResetIn, request: Request, db: Session = Depends(get_db)):
    user = find_user(db, data.email)
    if user is None or not use_code(db, user, "reset", data.code):
        raise HTTPException(400, "Invalid or expired code")
    user.password_hash = hasher.hash(data.password)
    user.token_version += 1  # old access tokens stop working
    user.failed_attempts = 0
    user.locked_until = None
    revoke(db, LoginSession.user_id == user.id)  # also commits
    audit(db, request, user.id, "Password reset", alert=True)
    return {"message": "Password changed. Log in."}


@app.post("/api/login", dependencies=LIMITED)
def login(data: LoginIn, request: Request, response: Response,
          db: Session = Depends(get_db)):
    invalid = HTTPException(401, "Invalid email or password")
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None:
        verify_password(DUMMY_HASH, data.password)
        raise invalid
    if not user.is_active:
        raise invalid
    if user.locked_until and user.locked_until > utcnow():
        record_login(db, request, user.id, "blocked")
        raise invalid

    def fail(status: str, error: HTTPException):
        # Increment inside the database so parallel requests cannot lose counts.
        attempts = db.scalar(
            update(User).where(User.id == user.id)
            .values(failed_attempts=User.failed_attempts + 1)
            .returning(User.failed_attempts))
        locked = attempts >= MAX_ATTEMPTS
        if locked:
            db.execute(update(User).where(User.id == user.id).values(
                failed_attempts=0, locked_until=utcnow() + LOCK_TIME))
        record_login(db, request, user.id, status)
        audit(db, request, user.id, "Failed login")
        if locked:
            audit(db, request, user.id, "Account locked after failed logins", alert=True)
        raise error

    if not verify_password(user.password_hash, data.password):
        fail("failed", invalid)
    if user.totp_secret:
        if not data.otp:
            raise HTTPException(401, "Enter your 2FA code")
        if not second_factor_ok(db, user, data.otp):
            fail("failed", HTTPException(401, "Invalid 2FA code"))
    user.failed_attempts = 0
    user.locked_until = None
    db.commit()
    if not user.is_verified:
        record_login(db, request, user.id, "unverified")
        raise HTTPException(403, "Verify your email first")
    if user.email == os.getenv("ADMIN_EMAIL", "").lower() and user.role != "admin":
        user.role = "admin"  # first admin on a live server, no terminal needed
        db.commit()
    agent = request.headers.get("user-agent", "unknown")[:200]
    seen = db.scalars(select(LoginEvent.user_agent).where(
        LoginEvent.user_id == user.id, LoginEvent.status == "success")).all()
    record_login(db, request, user.id, "success")
    audit(db, request, user.id, "Login from a new device" if seen and agent not in seen
          else "Login", alert=bool(seen) and agent not in seen)
    return start_session(db, request, response, user)


@app.get("/api/me")
def me(auth=Depends(current)):
    user = auth[0]
    return {"name": user.name, "email": user.email, "role": user.role,
            "two_factor": bool(user.totp_secret)}


app.include_router(router)
app.include_router(account.router)
app.include_router(admin.router)

DIST = Path(__file__).parents[2] / "frontend" / "dist"
if DIST.exists():  # production: one server, one origin
    app.mount("/", StaticFiles(directory=DIST, html=True))
