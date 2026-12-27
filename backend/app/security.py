import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

SECRET = os.environ["JWT_SECRET"]  # fail at startup, not at first login
if len(SECRET) < 32:
    raise RuntimeError("JWT_SECRET must be at least 32 characters")

hasher = PasswordHasher()
# Verified against when the email is unknown, so both paths take similar time.
DUMMY_HASH = hasher.hash("not-a-real-password")


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_access_token(user_id: int, version: int, session_id: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=15)
    claims = {"sub": str(user_id), "ver": version, "sid": session_id, "exp": expires}
    return jwt.encode(claims, SECRET, "HS256")


def read_access_token(token: str) -> tuple[int, int, str]:
    claims = jwt.decode(token, SECRET, ["HS256"],
                        options={"require": ["exp", "sub", "ver", "sid"]})
    return int(claims["sub"]), claims["ver"], claims["sid"]


def hash_code(code: str) -> str:
    # Keyed hash: a leaked database alone cannot be brute-forced.
    return hmac.new(SECRET.encode(), code.encode(), "sha256").hexdigest()
