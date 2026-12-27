import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from fastapi import BackgroundTasks
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from .db import Code, User
from .mailer import send_email
from .security import hash_code

LIFETIME = timedelta(minutes=15)
COOLDOWN = timedelta(seconds=60)
MAX_GUESSES = 5


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def send_code(db: Session, user: User, purpose: str, tasks: BackgroundTasks) -> None:
    old = db.get(Code, (user.id, purpose))
    if old and utcnow() - old.created_at < COOLDOWN:
        return
    code = f"{secrets.randbelow(10**8):08d}"
    db.merge(Code(user_id=user.id, purpose=purpose, code_hash=hash_code(code),
                  created_at=utcnow(), attempts=0))
    db.commit()
    # Sent after the response, so response time does not reveal the account.
    # The details sit after "#", so they never reach server logs.
    link = (f"{os.getenv('APP_URL', 'http://localhost:5173')}/#{purpose}"
            f"?email={quote(user.email)}&code={code}")
    subject = "Verify your email" if purpose == "verify" else "Reset your password"
    body = f"Your code is {code}\nIt expires in 15 minutes.\n\nOr open this link:\n{link}"
    tasks.add_task(send_email, user.email, subject, body)


def use_code(db: Session, user: User, purpose: str, code: str, check=lambda: True) -> bool:
    match = (Code.user_id == user.id, Code.purpose == purpose)
    # Count the guess first, atomically, so parallel guesses cannot exceed the cap.
    stored = db.execute(
        update(Code)
        .where(*match, Code.attempts < MAX_GUESSES,
               Code.created_at > utcnow() - LIFETIME)
        .values(attempts=Code.attempts + 1)
        .returning(Code.code_hash)).scalar()
    db.commit()
    if stored is None or not hmac.compare_digest(stored, hash_code(code)):
        return False
    if not check():  # a wrong password must not burn a correct code
        return False
    # Single use: only the request that deletes the row wins.
    used = db.execute(delete(Code).where(*match, Code.code_hash == stored)).rowcount
    return used == 1
