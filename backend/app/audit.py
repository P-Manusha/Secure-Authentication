import threading

from .codes import utcnow
from .db import Event, User
from .mailer import send_email


def audit(db, request, user_id: int, action: str, actor_id: int | None = None,
          alert: bool = False) -> None:
    db.add(Event(user_id=user_id, actor_id=actor_id or user_id, action=action,
                 alert=alert, ip=request.client.host, at=utcnow()))
    db.commit()
    if alert:
        email = db.get(User, user_id).email
        threading.Thread(target=send_email,
                         args=(email, "Security alert", action), daemon=True).start()
