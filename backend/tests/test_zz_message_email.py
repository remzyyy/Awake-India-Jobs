"""A message creates a bell notification and an email alert, both ways (recruiter -> candidate -> recruiter)."""
from app.core import SessionLocal
from app.models import EmailOutbox, Notification
from tests.test_z_features import c, login, new_candidate  # noqa: F401  (c is the shared client fixture)


def _last_email(to):
    with SessionLocal() as db:
        return db.query(EmailOutbox).filter(EmailOutbox.to == to).order_by(EmailOutbox.id.desc()).first()


def _last_notif(uid):
    with SessionLocal() as db:
        return db.query(Notification).filter(Notification.user_id == uid).order_by(Notification.id.desc()).first()


def test_message_sends_notification_and_email_both_ways(c):  # noqa: F811
    cand = new_candidate(c, "msgalert@example.com")
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    cand_id = c.get("/api/auth/me", headers=cand).json()["id"]
    rec_id = c.get("/api/auth/me", headers=rec).json()["id"]

    text = "Hello, are you free for a call tomorrow at 11?"
    assert c.post("/api/messages", headers=rec, json={"recipient_id": cand_id, "body": text}).status_code == 200
    n = _last_notif(cand_id)
    assert n.kind == "message" and n.link == f"/messages?with={rec_id}"
    mail = _last_email("msgalert@example.com")
    assert mail.subject.startswith("New message from") and text in mail.body
    assert f"/messages?with={rec_id}" in mail.body

    reply = "Yes, 11 works for me. Thank you!"
    assert c.post("/api/messages", headers=cand, json={"recipient_id": rec_id, "body": reply}).status_code == 200
    assert _last_notif(rec_id).link == f"/messages?with={cand_id}"
    mail = _last_email("recruiter@awake.in")
    assert reply in mail.body and f"/messages?with={cand_id}" in mail.body
