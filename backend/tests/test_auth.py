import os

os.environ["JWT_SECRET"] = "test-secret-" * 4
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["BREVO_API_KEY"] = ""  # never send real mail from tests
os.environ["ADMIN_EMAIL"] = ""
os.environ["TOTP_KEY"] = "a2V5" * 10 + "a2U="

import pyotp
import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from app import codes
from app.db import Base, User, engine
from app.limits import hits
from app.main import app

client = TestClient(app)
USER = {"name": "Asha", "email": "asha@example.com", "password": "Correct-Horse-9"}
outbox: list[str] = []


def post(path, **data):
    return client.post(f"/api/{path}", json=data)


def login(password=USER["password"]):
    return post("login", email=USER["email"], password=password)


def verify(code, password=USER["password"]):
    return post("verify", email=USER["email"], password=password, code=code)


def me(token):
    return client.get("/api/me", headers={"Authorization": f"Bearer {token}"})


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    hits.clear()
    client.cookies.clear()
    outbox.clear()
    monkeypatch.setattr(codes, "send_email", lambda to, subject, body: outbox.append(body.split()[3]))
    post("register", **USER)


def test_unverified_cannot_log_in():
    assert login().status_code == 403


def test_verify_then_login():
    assert verify(outbox[-1]).status_code == 200
    assert me(login().json()["access_token"]).status_code == 200


def test_verify_needs_the_password():
    assert verify(outbox[-1], "Wrong-Password-1").status_code == 400


def test_code_dies_after_five_wrong_guesses():
    wrong = "00000000" if outbox[-1] != "00000000" else "11111111"
    for _ in range(5):
        assert verify(wrong).status_code == 400
    assert verify(outbox[-1]).status_code == 400


def test_register_does_not_reveal_accounts():
    verify(outbox[-1])
    again = post("register", **USER)
    assert again.status_code == 202
    assert len(outbox) == 1


def test_reset_is_single_use_and_revokes_tokens():
    verify(outbox[-1])
    token = login().json()["access_token"]
    post("forgot-password", email=USER["email"])
    data = {"email": USER["email"], "code": outbox[-1], "password": "Brand-New-Pass-7"}
    assert post("reset-password", **data).status_code == 200
    assert post("reset-password", **data).status_code == 400
    assert me(token).status_code == 401
    assert login("Brand-New-Pass-7").status_code == 200


def test_locks_after_five_failures():
    verify(outbox[-1])
    for _ in range(5):
        assert login("wrong").status_code == 401
    assert login().status_code == 401


def test_rate_limit():
    results = [post("resend", email="x@example.com").status_code for _ in range(11)]
    assert results[-1] == 429


def signed_in():
    verify(outbox[-1])
    return login().json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_refresh_rotates_and_reuse_kills_session():
    signed_in()
    old = client.cookies["refresh_token"]
    token = client.post("/api/refresh").json()["access_token"]
    assert client.cookies["refresh_token"] != old
    client.cookies.clear()
    client.cookies.set("refresh_token", old)
    assert client.post("/api/refresh").status_code == 401
    assert me(token).status_code == 401


def test_logout_revokes_immediately():
    token = signed_in()
    assert client.post("/api/logout", headers=auth(token)).status_code == 200
    assert me(token).status_code == 401


def test_revoke_another_session():
    first = signed_in()
    second = login().json()["access_token"]
    sessions = client.get("/api/sessions", headers=auth(second)).json()
    other = next(s for s in sessions if not s["current"])
    client.delete(f"/api/sessions/{other['id']}", headers=auth(second))
    assert me(first).status_code == 401
    assert me(second).status_code == 200


def test_logout_everywhere():
    first = signed_in()
    second = login().json()["access_token"]
    client.delete("/api/sessions", headers=auth(second))
    assert me(first).status_code == me(second).status_code == 401


def test_history_records_failures_and_success():
    verify(outbox[-1])
    login("wrong")
    token = login().json()["access_token"]
    rows = client.get("/api/history", headers=auth(token)).json()
    assert [r["status"] for r in rows] == ["success", "failed"]


def test_2fa_codes_cannot_be_reused():
    token = signed_in()
    secret = client.post("/api/2fa/setup", headers=auth(token),
                         json={"password": USER["password"]}).json()["secret"]
    code = pyotp.TOTP(secret).now()
    codes = client.post("/api/2fa/enable", headers=auth(token),
                        json={"code": code}).json()["recovery_codes"]
    body = {"email": USER["email"], "password": USER["password"]}
    assert post("login", **body).status_code == 401
    assert post("login", **body, otp=code).status_code == 401
    assert post("login", **body, otp=codes[0]).status_code == 200
    assert post("login", **body, otp=codes[0]).status_code == 401


def test_admin_routes_need_the_role():
    token = signed_in()
    assert client.get("/api/admin/users", headers=auth(token)).status_code == 403
    with Session(engine) as db:
        db.execute(update(User).values(role="admin"))
        db.commit()
    assert client.get("/api/admin/users", headers=auth(token)).status_code == 200
    assert client.get("/api/admin/audit", headers=auth(token)).status_code == 200


def test_wrong_password_does_not_burn_the_code():
    assert verify(outbox[-1], "Wrong-Password-1").status_code == 400
    assert verify(outbox[-1]).status_code == 200


def test_admin_email_becomes_admin(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", USER["email"])
    token = signed_in()
    assert me(token).json()["role"] == "admin"


def test_password_is_stored_as_argon2():
    with Session(engine) as db:
        assert db.query(User).one().password_hash.startswith("$argon2id$")


def test_audit_log_covers_security_events(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", USER["email"])
    verify(outbox[-1])
    login("wrong")
    client.post("/api/logout", headers=auth(login().json()["access_token"]))
    token = login().json()["access_token"]
    rows = client.get("/api/admin/audit", headers=auth(token)).json()
    actions = {row["action"] for row in rows}
    assert {"Registration submitted", "Email verified", "Failed login",
            "Login", "Logout"} <= actions
    assert rows[0]["user_id"] == USER["email"]
