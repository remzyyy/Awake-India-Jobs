import logging
import smtplib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

from sqlalchemy import event
from sqlalchemy.orm import Session

from app import ai
from app.core import settings
log = logging.getLogger("awake.delivery")

from app.models import (Application, ApplicationStatusHistory, AuditLog, CandidateProfile, CandidateSkill, EmailOutbox, Job,
                        JobAlert, JobSkill, Notification, SavedJob, Skill, User)


def audit(db: Session, actor, action: str, entity: str, entity_id=None, meta=None):
    db.add(AuditLog(actor_id=actor.id if actor else None, action=action, entity=entity, entity_id=entity_id, meta=meta or {}))


# ---------- delivery in the background ----------
# Talking to the mail server (or WhatsApp) takes seconds. Requests only queue the outbox row; the real send
# runs on a worker thread once the request's transaction commits, so login and other actions answer at once.
_delivery_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="delivery")


def _after_commit(db: Session, row: EmailOutbox, send) -> None:
    """Run send() in the background after this session commits, then record on the outbox row whether it worked.
    Nothing is sent when the transaction rolls back."""
    db.flush()  # gives the row its id
    db.info.setdefault("deliveries", []).append((row.id, send))


@event.listens_for(Session, "after_commit")
def _start_deliveries(session):
    for row_id, send in session.info.pop("deliveries", []):
        _delivery_pool.submit(_deliver, row_id, send)


@event.listens_for(Session, "after_rollback")
def _drop_deliveries(session):
    session.info.pop("deliveries", None)


def _deliver(row_id: int, send) -> None:
    from app.core import SessionLocal

    try:
        ok = bool(send())
    except Exception as e:  # never let a delivery failure escape the worker
        log.error("Delivery %s failed: %s", row_id, e)
        ok = False
    db = SessionLocal()
    try:
        row = db.get(EmailOutbox, row_id)
        if row:
            row.sent = ok
            db.commit()
    except Exception as e:
        log.error("Could not record delivery %s: %s", row_id, e)
    finally:
        db.close()


def sender() -> str:
    """'Awake India Jobs <you@gmail.com>': the inbox shows the website's name, not the mailbox owner's."""
    name, addr = parseaddr(settings.MAIL_FROM)
    return formataddr((settings.MAIL_FROM_NAME.strip() or name, addr or settings.MAIL_FROM))


def _smtp_send(to: str, subject: str, body: str) -> bool:
    for attempt in (1, 2):  # one retry: Gmail sometimes times out on the first connection
        if _smtp_send_once(to, subject, body, attempt == 2):
            return True
    return False


def _smtp_send_once(to: str, subject: str, body: str, final: bool) -> bool:
    try:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = sender(), to, subject
        msg.set_content(body)
        if settings.SMTP_PORT == 465:  # implicit SSL (e.g. Hostinger, Zoho, Gmail on 465)
            s = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
        else:
            s = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
            s.starttls()
        with s:
            if settings.SMTP_USER:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            s.send_message(msg)
        return True
    except Exception as e:
        log.error("Email to %s failed%s: %s", to, "" if final else " (retrying)", e)
        return False


def _whatsapp_post(to: str, payload: dict) -> bool:
    import httpx

    try:
        r = httpx.post(f"https://graph.facebook.com/v24.0/{settings.WHATSAPP_PHONE_ID}/messages", timeout=10,
                       headers={"Authorization": f"Bearer {settings.WHATSAPP_TOKEN}"}, json=payload)
        if r.status_code != 200:
            log.error("WhatsApp API failed with HTTP %s", r.status_code)
        return r.status_code == 200
    except Exception as e:
        log.error("WhatsApp API failed: %s", type(e).__name__)
        return False


def send_email(db: Session, to: str, subject: str, body: str):
    row = EmailOutbox(to=to, subject=subject, body=body)
    db.add(row)
    if settings.SMTP_HOST:
        _after_commit(db, row, lambda: _smtp_send(to, subject, body))
    else:
        log.warning("SMTP_HOST not set: email to %s kept in outbox only", to)


def normalize_phone(phone: str) -> str:
    """Last 10 digits, with the India country code added, e.g. 919876543210. Empty if invalid."""
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())[-10:]
    return "91" + digits if len(digits) == 10 else ""


def send_whatsapp(db: Session, user: User, text: str, *, fields=None, placement=False) -> bool:
    """Queue a WhatsApp message for an opted-in user. Sent through the Meta Cloud API only when credentials are set;
    otherwise it stays in the outbox (visible to admins) so the flow can be tested."""
    p = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    to = normalize_phone(user.phone)
    if not (p and p.whatsapp_opt_in and to):
        return False
    row = EmailOutbox(to=to, subject="WhatsApp", body=text[:1000], channel="whatsapp")
    db.add(row)
    if settings.WHATSAPP_TOKEN and settings.WHATSAPP_PHONE_ID:
        payload = {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text[:1000]}}
        if fields:
            special = placement and settings.WHATSAPP_PLACEMENT_TEMPLATE
            template = special or settings.WHATSAPP_UPDATE_TEMPLATE
            language = settings.WHATSAPP_PLACEMENT_LANGUAGE if special else settings.WHATSAPP_UPDATE_LANGUAGE
            if not template:
                log.warning("No approved WhatsApp template configured, update kept in outbox")
                return True
            params = [{"type": "text", "text": " ".join(field.split())} for field in fields]
            payload = {"messaging_product": "whatsapp", "to": to, "type": "template",
                       "template": {"name": template,
                                    "language": {"code": language},
                                    "components": [{"type": "body", "parameters": params}]}}
        _after_commit(db, row, lambda: _whatsapp_post(to, payload))
    return True


def send_whatsapp_otp(db: Session, user: User, code: str) -> bool:
    """Send a login code to the user's phone on WhatsApp. A code the user just asked for is transactional,
    so it does not need the marketing opt-in. Stays in the outbox when Meta credentials are not set."""
    to = normalize_phone(user.phone)
    if not to:
        return False
    text = f"Your Awake India Jobs login code is {code}. It expires in 10 minutes. Do not share it."
    row = EmailOutbox(to=to, subject="WhatsApp OTP", body=text, channel="whatsapp")
    db.add(row)
    if settings.WHATSAPP_TOKEN and settings.WHATSAPP_PHONE_ID:
        if settings.WHATSAPP_OTP_TEMPLATE:
            payload = {"messaging_product": "whatsapp", "to": to, "type": "template",
                       "template": {"name": settings.WHATSAPP_OTP_TEMPLATE, "language": {"code": "en"},
                                    "components": [{"type": "body", "parameters": [{"type": "text", "text": code}]},
                                                   # Authentication templates carry the code on the copy-code button too
                                                   {"type": "button", "sub_type": "url", "index": "0",
                                                    "parameters": [{"type": "text", "text": code}]}]}}
        else:
            payload = {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text}}
        _after_commit(db, row, lambda: _whatsapp_post(to, payload))
    else:
        log.warning("WHATSAPP_TOKEN/WHATSAPP_PHONE_ID not set: WhatsApp OTP to %s kept in outbox only", to)
    return True


def whatsapp_update(db, user, title, body, link, kind="info"):
    if kind in ("support", "message"):
        title = "Support update" if kind == "support" else "New message"
        body = "Sign in to read your private message."
    target = settings.PUBLIC_URL.rstrip("/") + (link or "/")
    fields = [title[:120], (body or "Open your account for details.")[:540], target]
    return send_whatsapp(db, user, "\n".join(fields), fields=fields, placement=kind == "placement")


def notify(db: Session, user_id: int, title: str, body: str = "", link: str = "", kind: str = "info", email: bool = False):
    db.add(Notification(user_id=user_id, kind=kind, title=title, body=body, link=link))
    u = db.get(User, user_id)
    if email and u:
        text = body or title
        if link:
            text += f"\n\nOpen it on Awake India Jobs: {settings.PUBLIC_URL.rstrip('/')}{link}"
        send_email(db, u.email, title, text)
    if u and (email or kind in ("status", "alert", "interview", "referral")):
        whatsapp_update(db, u, title, body, link, kind)


def get_skill(db: Session, name: str) -> Skill:
    name = ai.norm_skill(name)
    s = db.query(Skill).filter(Skill.name == name).first()
    if not s:
        s = Skill(name=name)
        db.add(s)
        db.flush()
    return s


def set_profile_skills(db: Session, profile: CandidateProfile, names: list):
    profile.skills.clear()
    db.flush()
    seen = set()
    for n in names[:60]:
        n = ai.norm_skill(str(n))
        if n and n not in seen and len(n) <= 40:
            seen.add(n)
            profile.skills.append(CandidateSkill(skill=get_skill(db, n)))


def set_job_skills(db: Session, job: Job, names: list):
    job.skills.clear()
    db.flush()
    seen = set()
    for n in names[:40]:
        n = ai.norm_skill(str(n))
        if n and n not in seen and len(n) <= 40:
            seen.add(n)
            job.skills.append(JobSkill(skill=get_skill(db, n)))


def pskills(profile) -> list:
    return [cs.skill.name for cs in profile.skills]


def jskills(job) -> list:
    return [js.skill.name for js in job.skills]


def get_profile(db: Session, user: User) -> CandidateProfile:
    p = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not p:
        p = CandidateProfile(user_id=user.id, education=[], experience=[])
        db.add(p)
        db.flush()
    return p


def completeness(profile: CandidateProfile, user: User, has_resume: bool) -> dict:
    checks = [
        ("Name", bool(user.name), 10),
        ("Headline", bool(profile.headline), 10),
        ("Summary", len(profile.summary or "") >= 50, 10),
        ("Location", bool(profile.location), 10),
        ("Skills (5+)", len(profile.skills) >= 5, 20),
        ("Education", bool(profile.education), 10),
        ("Experience", bool(profile.experience) or (profile.experience_years or 0) == 0 and bool(profile.headline), 10),
        ("Expected salary", profile.expected_ctc is not None, 5),
        ("Resume uploaded", has_resume, 15),
    ]
    pct = sum(w for _, ok, w in checks if ok)
    return {"percent": pct, "missing": [n for n, ok, _ in checks if not ok]}


def refresh_profile_embedding(profile: CandidateProfile):
    profile.embedding = ai.embed(ai.profile_text(profile, pskills(profile)))


def refresh_job_embedding(job: Job):
    job.embedding = ai.embed(ai.job_text(job, jskills(job)))


def set_status(db: Session, app: Application, new: str, actor=None):
    if app.status != new:
        db.add(ApplicationStatusHistory(application_id=app.id, from_status=app.status, to_status=new, changed_by=actor.id if actor else None))
        app.status = new
        app.updated_at = datetime.utcnow()
        from app.insights import invalidate_response_stats

        invalidate_response_stats()


def photo_url(profile) -> str:
    return f"/api/photos/{profile.photo}" if profile is not None and profile.photo else ""


def rating_of(company) -> dict:
    rs = [r.rating for r in company.reviews]
    return {"rating": round(sum(rs) / len(rs), 1) if rs else None, "review_count": len(rs)}


def is_sponsored(job) -> bool:
    return bool(job.sponsor_plan) and (job.sponsor_until is None or job.sponsor_until > datetime.utcnow())


def _response(company_id: int):
    from app.insights import stats_for

    return stats_for(company_id)


def job_dict(job: Job, saved: bool = False, applied: bool = False, m: dict = None, full: bool = True) -> dict:
    d = {
        "id": job.id, "title": job.title, "location": job.location, "work_mode": job.work_mode, "job_type": job.job_type,
        "salary_min": job.salary_min, "salary_max": job.salary_max, "exp_min": job.exp_min, "exp_max": job.exp_max,
        "status": job.status, "skills": jskills(job), "posted_at": job.posted_at, "created_at": job.created_at,
        "expires_at": job.expires_at, "saved": saved, "applied": applied, "flagged": job.flagged,
        "company": {"id": job.company.id, "name": job.company.name, "location": job.company.location,
                    "website": job.company.website, "industry": job.company.industry, "status": job.company.status, "verified": bool(job.company.verified),
                    **rating_of(job.company), "response": _response(job.company.id)},
        "job_types": job.job_types or ([job.job_type] if job.job_type else []), "benefits": job.benefits or [], "openings": job.openings or 1,
        "pay": {"mode": job.pay_mode, "rate": job.pay_rate, "min": job.pay_min_amount, "max": job.pay_max_amount},
        "sponsored": is_sponsored(job), "sponsor_plan": job.sponsor_plan if is_sponsored(job) else None,
        "easy_apply": (job.source or "platform") == "platform",
        "source": job.source or "platform", "apply_url": job.apply_url if (job.source or "platform") != "platform" else None,
        "category": job.category,
        "is_new": bool(job.posted_at and (datetime.utcnow() - job.posted_at).days < 3),
    }
    if full:
        d["description"] = job.description
        d["jd"] = job.jd or None
        d["jd_file"] = {"name": job.jd_file_name or "Job description", "url": f"/api/jobs/{job.id}/jd-file", "kind": job.jd_file.rsplit(".", 1)[-1]} if job.jd_file else None
        d["jd_only"] = bool(job.jd) and job.description == ai.jd_as_text(job.jd)  # description was built from the JD, so do not show it twice
        d["company"]["description"] = job.company.description
    if m:
        d["match"] = {"score": m["score"], "reason": m["reason"], "matched": m["matched"], "missing": m["missing"], "breakdown": m.get("breakdown", [])}
    return d


def alert_matches(alert: JobAlert, job: Job) -> bool:
    hay = f"{job.title} {ai.full_description(job)} {' '.join(jskills(job))}".lower()
    kws = [k.strip().lower() for k in alert.keywords.split(",") if k.strip()]
    if kws and not any(k in hay for k in kws):
        return False
    if alert.location and alert.location.lower() not in (job.location or "").lower() and job.work_mode != "Remote":
        return False
    if alert.work_mode and alert.work_mode != job.work_mode:
        return False
    if alert.min_salary and (job.salary_max or 0) < alert.min_salary:
        return False
    return True


def fan_out_job_alerts(db: Session, job: Job):
    for a in db.query(JobAlert).filter(JobAlert.active == True).all():  # noqa: E712
        if alert_matches(a, job):
            notify(db, a.user_id, f"New job: {job.title}", f"{job.company.name} · {job.location} ({job.work_mode})",
                   f"/jobs/{job.id}", "alert", email=a.frequency == "instant")


# ----------------------------------------------------------------- daily / weekly job alert emails
DIGEST_PERIOD = {"daily": timedelta(days=1), "weekly": timedelta(days=7)}
DIGEST_MAX_JOBS = 15


def _digest_line(n: int, j: Job, base: str) -> str:
    pay = f" · ₹{j.salary_min:g}–{j.salary_max:g} LPA" if j.salary_min is not None and j.salary_max is not None else ""
    return f"{n}. {j.title} at {j.company.name}\n   {j.location or 'India'} · {j.work_mode}{pay}\n   {base}/jobs/{j.id}"


def run_alert_digests(db: Session, now: datetime = None) -> int:
    """Email each candidate one summary of the new jobs that match their daily or weekly alerts. Returns emails sent."""
    from app.routers.jobs import public_jobs

    now = now or datetime.utcnow()
    due = []
    for a in db.query(JobAlert).filter(JobAlert.active == True, JobAlert.frequency.in_(list(DIGEST_PERIOD))).all():  # noqa: E712
        period = DIGEST_PERIOD[a.frequency]
        since = a.last_digest_at or now - period  # a new alert starts with the last day (or week)
        if now - since >= period:
            due.append((a, since))
    if not due:
        return 0
    oldest = min(since for _, since in due)
    jobs = public_jobs(db).filter(Job.created_at > oldest).order_by(Job.created_at.desc()).limit(3000).all()
    per_user = {}
    for a, since in due:
        a.last_digest_at = now
        picked = per_user.setdefault(a.user_id, {"jobs": {}, "weekly": False})
        picked["weekly"] |= a.frequency == "weekly"
        for j in jobs:
            if j.created_at and j.created_at > since and j.id not in picked["jobs"] and alert_matches(a, j):
                picked["jobs"][j.id] = j
    base, sent = settings.PUBLIC_URL.rstrip("/"), 0
    for uid, picked in per_user.items():
        u = db.get(User, uid)
        found = list(picked["jobs"].values())
        if not (u and u.is_active and found):
            continue
        when = "this week" if picked["weekly"] else "today"
        first = found[0]
        subject = (f"New job for you: {first.title} at {first.company.name}" if len(found) == 1
                   else f"{len(found)} new jobs for you {when}: {first.title} and more")
        lines = [f"Hi {u.name},", "", f"{len(found)} new job{'s' if len(found) > 1 else ''} on Awake India Jobs match your job alerts {when}:", ""]
        lines += [_digest_line(i, j, base) + "\n" for i, j in enumerate(found[:DIGEST_MAX_JOBS], 1)]
        if len(found) > DIGEST_MAX_JOBS:
            lines.append(f"...and {len(found) - DIGEST_MAX_JOBS} more. See them all: {base}/recommended\n")
        lines += [f"Change or stop these emails: {base}/alerts", "", "Awake India Jobs"]
        send_email(db, u.email, subject, "\n".join(lines))
        whatsapp_update(db, u, subject, "View your latest job matches.", "/recommended")
        sent += 1
    db.commit()
    return sent


async def alert_digest_loop():
    import asyncio

    from app.core import SessionLocal

    await asyncio.sleep(60)  # let the server finish starting
    while True:
        try:
            def work():
                with SessionLocal() as s:
                    return run_alert_digests(s)

            n = await asyncio.to_thread(work)
            if n:
                log.info("Job alert digests sent: %s", n)
        except Exception:
            log.exception("Job alert digest failed")
        await asyncio.sleep(3600)  # check every hour; each alert is emailed at most once a day (or week)
