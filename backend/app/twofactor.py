import os
import time

import pyotp
from cryptography.fernet import Fernet
from sqlalchemy import delete, update

from .db import RecoveryCode, User
from .security import hash_code


def box() -> Fernet:
    return Fernet(os.environ["TOTP_KEY"])


def use_totp(db, user: User, secret: str, code: str) -> bool:
    totp, step = pyotp.TOTP(box().decrypt(secret.encode()).decode()), int(time.time()) // 30
    for candidate in (step - 1, step, step + 1):
        if pyotp.utils.strings_equal(totp.at(candidate * 30), code):
            # Each time step works once, so a seen code cannot be replayed.
            rows = db.execute(update(User).where(
                User.id == user.id, User.totp_last_step < candidate)
                .values(totp_last_step=candidate)).rowcount
            db.commit()
            return rows == 1
    return False


def second_factor_ok(db, user: User, code: str) -> bool:
    if use_totp(db, user, user.totp_secret, code):
        return True
    rows = db.execute(delete(RecoveryCode).where(  # recovery codes are single use
        RecoveryCode.user_id == user.id,
        RecoveryCode.code_hash == hash_code(code.lower()))).rowcount
    db.commit()
    return rows == 1
