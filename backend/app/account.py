import secrets

import pyotp
import segno
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .audit import audit
from .db import Event, LoginSession, RecoveryCode, User, get_db
from .limits import rate_limit
from .schemas import Password
from .security import hash_code, hasher, verify_password
from .sessions import current, revoke
from .twofactor import box, second_factor_ok, use_totp

router = APIRouter(prefix="/api")
LIMITED = [Depends(rate_limit)]


class ProfileIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)


class PasswordIn(BaseModel):
    password: str = Field(max_length=128)
    new_password: Password


class SecondIn(BaseModel):
    password: str = Field("", max_length=128)
    code: str = Field("", max_length=32)


def check_password(user: User, password: str) -> None:
    if not verify_password(user.password_hash, password):
        raise HTTPException(400, "Current password is incorrect")


@router.patch("/profile")
def profile(data: ProfileIn, request: Request, auth=Depends(current),
            db: Session = Depends(get_db)):
    auth[0].name = data.name
    audit(db, request, auth[0].id, "Profile updated")
    return {"message": "Saved"}


@router.post("/change-password", dependencies=LIMITED)
def change_password(data: PasswordIn, request: Request, auth=Depends(current),
                    db: Session = Depends(get_db)):
    user, session_id = auth
    check_password(user, data.password)
    user.password_hash = hasher.hash(data.new_password)
    revoke(db, LoginSession.user_id == user.id, LoginSession.id != session_id)
    audit(db, request, user.id, "Password changed", alert=True)
    return {"message": "Password changed. Other devices were logged out."}


@router.post("/2fa/setup", dependencies=LIMITED)
def setup(data: SecondIn, auth=Depends(current), db: Session = Depends(get_db)):
    user = auth[0]
    check_password(user, data.password)
    if user.totp_secret:
        raise HTTPException(409, "2FA is already on")
    secret = pyotp.random_base32()
    user.totp_pending = box().encrypt(secret.encode()).decode()
    db.commit()
    uri = pyotp.TOTP(secret).provisioning_uri(user.email, issuer_name="SecureAuth")
    return {"qr": segno.make(uri).svg_data_uri(scale=5, light="white"), "secret": secret}


@router.post("/2fa/enable", dependencies=LIMITED)
def enable(data: SecondIn, request: Request, auth=Depends(current),
           db: Session = Depends(get_db)):
    user, session_id = auth
    if not user.totp_pending or not use_totp(db, user, user.totp_pending, data.code):
        raise HTTPException(400, "Invalid code")
    user.totp_secret, user.totp_pending = user.totp_pending, None
    codes = [secrets.token_hex(8) for _ in range(8)]
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    db.add_all(RecoveryCode(user_id=user.id, code_hash=hash_code(c)) for c in codes)
    revoke(db, LoginSession.user_id == user.id, LoginSession.id != session_id)
    audit(db, request, user.id, "Two-factor authentication enabled", alert=True)
    return {"recovery_codes": codes}


@router.post("/2fa/disable", dependencies=LIMITED)
def disable(data: SecondIn, request: Request, auth=Depends(current),
            db: Session = Depends(get_db)):
    user = auth[0]
    check_password(user, data.password)
    if not user.totp_secret or not second_factor_ok(db, user, data.code):
        raise HTTPException(400, "Invalid code")
    user.totp_secret = None
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    audit(db, request, user.id, "Two-factor authentication disabled", alert=True)
    return {"message": "2FA turned off"}


@router.get("/alerts")
def alerts(auth=Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(select(Event).where(Event.user_id == auth[0].id, Event.alert)
                      .order_by(Event.id.desc()).limit(20))
    return [{"id": e.id, "action": e.action, "ip": e.ip,
             "at": e.at.isoformat() + "Z"} for e in rows]
