from app.core import SessionLocal, settings
from app.models import EmailOutbox, User
from tests.test_z_features import c  # noqa: F401

BODY = {"email": "verifyme@example.com", "password": "Password123", "name": "Verify Me", "role": "candidate"}


def test_signup_needs_emailed_code(c):
    settings.SIGNUP_EMAIL_OTP = True
    # no code: no account
    assert c.post("/api/auth/register", json=BODY).status_code == 400
    r = c.post("/api/auth/register/code", json={"email": BODY["email"]})
    assert r.status_code == 200
    code = r.json()["dev_code"]
    with SessionLocal() as s:
        assert s.query(EmailOutbox).filter(EmailOutbox.to == BODY["email"], EmailOutbox.body.contains(code)).count() == 1
        assert s.query(User).filter(User.email == BODY["email"]).count() == 0
    wrong = "000000" if code != "000000" else "111111"
    assert c.post("/api/auth/register", json={**BODY, "code": wrong}).status_code == 400
    ok = c.post("/api/auth/register", json={**BODY, "code": code})
    assert ok.status_code == 200 and ok.json()["token"]
    # the code works once, and an existing email cannot ask for a new one
    assert c.post("/api/auth/register/code", json={"email": BODY["email"]}).status_code == 409


def test_signup_code_locks_after_five_wrong_tries(c):
    settings.SIGNUP_EMAIL_OTP = True
    body = {**BODY, "email": "guesser@example.com"}
    code = c.post("/api/auth/register/code", json={"email": body["email"]}).json()["dev_code"]
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        c.post("/api/auth/register", json={**body, "code": wrong})
    assert c.post("/api/auth/register", json={**body, "code": code}).status_code == 400
