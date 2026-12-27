"""Run from the backend folder: python delete_user.py you@example.com"""
import sys

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import Code, Event, RecoveryCode, LoginEvent, LoginSession, User, engine

if len(sys.argv) != 2:
    sys.exit("Usage: python delete_user.py you@example.com")

email = sys.argv[1].strip().lower()

with Session(engine) as db:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        sys.exit(f"No account found for {email}")
    for table in (Code, LoginSession, LoginEvent, RecoveryCode, Event):
        db.execute(delete(table).where(table.user_id == user.id))
    db.delete(user)
    db.commit()
    print(f"Deleted {email}")
