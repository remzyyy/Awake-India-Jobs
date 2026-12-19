"""Daily/weekly job alerts arrive as one summary email."""
from datetime import datetime, timedelta

from app.core import SessionLocal
from app.models import Company, EmailOutbox, Job, JobAlert, User
from app.services import run_alert_digests
from tests.test_z_features import c, new_candidate  # noqa: F401  (c is the shared client fixture)


def _job(db, title, created_at):
    co = db.query(Company).filter(Company.status == "approved").first()
    j = Job(company_id=co.id, title=title, description="Build things", location="Pune", work_mode="Hybrid", status="published",
            salary_min=6, salary_max=9, created_at=created_at, posted_at=created_at, source="platform")
    db.add(j)
    db.flush()
    return j


def test_daily_alert_digest_sends_one_email_then_waits(c):  # noqa: F811
    new_candidate(c, "digest@example.com")
    now = datetime.utcnow()
    with SessionLocal() as db:
        uid = db.query(User).filter(User.email == "digest@example.com").one().id
        db.add(JobAlert(user_id=uid, keywords="zebrafish", frequency="daily"))
        new1 = _job(db, "Zebrafish Data Engineer", now - timedelta(hours=2))
        new2 = _job(db, "Zebrafish Lab Analyst", now - timedelta(hours=5))
        _job(db, "Zebrafish Old Role", now - timedelta(days=3))  # older than a day: not in the digest
        db.commit()
        ids = new1.id, new2.id

        run_alert_digests(db, now)
        mails = db.query(EmailOutbox).filter(EmailOutbox.to == "digest@example.com", EmailOutbox.subject.like("%new job%")).all()
        assert len(mails) == 1
        body = mails[0].body
        assert mails[0].subject.startswith("2 new jobs for you today")
        assert f"/jobs/{ids[0]}" in body and f"/jobs/{ids[1]}" in body and "Old Role" not in body and "/alerts" in body

        run_alert_digests(db, now + timedelta(hours=3))  # within the same day: nothing more
        assert db.query(EmailOutbox).filter(EmailOutbox.to == "digest@example.com", EmailOutbox.subject.like("%new job%")).count() == 1

