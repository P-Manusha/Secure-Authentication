"""python make_admin.py you@example.com [admin|manager|user]"""
import sys

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.db import User, engine

role = sys.argv[2] if len(sys.argv) > 2 else "admin"
if role not in ("admin", "manager", "user"):
    sys.exit("Role must be admin, manager or user")

with Session(engine) as db:
    n = db.execute(update(User).where(User.email == sys.argv[1].lower(),
                                      User.is_verified).values(role=role)).rowcount
    db.commit()
print(f"Now {role}" if n else "No verified account with that email")
