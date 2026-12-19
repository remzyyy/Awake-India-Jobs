"""A slow mail server must not slow down login: emails go out in the background after the request commits."""
import time

from app import services
from app.core import SessionLocal, settings
from app.models import EmailOutbox
from tests.test_z_features import c, login  # noqa: F401  (c is the shared client fixture)


def test_login_does_not_wait_for_email(c, monkeypatch):  # noqa: F811
    sent = []

    def slow_smtp(to, subject, body):
        time.sleep(3)
        sent.append(subject)
        return True

    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(services, "_smtp_send", slow_smtp)

    t = time.time()
    login(c, "recruiter@awake.in", "Recruiter@123")  # recruiters get a "you logged in" email
    assert time.time() - t < 2, "login waited for the mail server"

    for _ in range(60):  # the email still goes out, and the outbox row is marked sent
        if sent:
            break
        time.sleep(0.1)
    time.sleep(0.3)
    assert sent == ["You logged in to Awake India Jobs"]
    db = SessionLocal()
    row = db.query(EmailOutbox).filter(EmailOutbox.subject == sent[0]).order_by(EmailOutbox.id.desc()).first()
    assert row.sent is True
    db.close()
