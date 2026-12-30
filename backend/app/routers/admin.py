from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import hash_password, get_db, require_role, settings
from app.routers.auth import EmailModel
from app.models import Application, AuditLog, Company, EmailOutbox, Job, SupportTicket, User
from app.services import audit, fan_out_job_alerts, job_dict, notify

router = APIRouter(prefix="/api/admin", tags=["admin"])
adm = require_role("admin")


@router.get("/metrics")
def metrics(admin: User = Depends(adm), db: Session = Depends(get_db)):
    week = datetime.utcnow() - timedelta(days=7)
    roles = dict(db.query(User.role, func.count()).group_by(User.role).all())
    return {
        "users": roles, "new_users_7d": db.query(User).filter(User.created_at >= week).count(),
        "companies": dict(db.query(Company.status, func.count()).filter(Company.owner_id.isnot(None)).group_by(Company.status).all()),
        "directory_companies": db.query(Company).filter(Company.owner_id.is_(None)).count(),
        "jobs": dict(db.query(Job.status, func.count()).group_by(Job.status).all()),
        "flagged_jobs": db.query(Job).filter(Job.flagged == True, Job.status != "removed").count(),  # noqa: E712
        "applications": db.query(Application).count(), "applications_7d": db.query(Application).filter(Application.created_at >= week).count(),
        "emails_queued": db.query(EmailOutbox).count(),
        "support_waiting": db.query(SupportTicket).filter(SupportTicket.status == "open").count(),
    }


class PaymentConfigIn(BaseModel):
    """None leaves a value unchanged. An empty string removes it (the .env value, if any, applies again)."""
    key_id: Optional[str] = Field(None, max_length=100)
    key_secret: Optional[str] = Field(None, max_length=200)
    webhook_secret: Optional[str] = Field(None, max_length=200)


def _payment_config(db: Session) -> dict:
    from app.runtime_settings import source

    def mask(v: str) -> str:
        return ("•" * 8 + v[-4:]) if v else ""

    return {
        "key_id": settings.RAZORPAY_KEY_ID, "key_id_source": source(db, "RAZORPAY_KEY_ID"),
        "key_secret_set": bool(settings.RAZORPAY_KEY_SECRET), "key_secret_hint": mask(settings.RAZORPAY_KEY_SECRET),
        "key_secret_source": source(db, "RAZORPAY_KEY_SECRET"),
        "webhook_secret_set": bool(settings.RAZORPAY_WEBHOOK_SECRET), "webhook_secret_hint": mask(settings.RAZORPAY_WEBHOOK_SECRET),
        "webhook_secret_source": source(db, "RAZORPAY_WEBHOOK_SECRET"),
        "live": settings.RAZORPAY_KEY_ID.startswith("rzp_live_"),
        "ready": bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET),
        "webhook_url": settings.PUBLIC_URL.rstrip("/") + "/api/payments/razorpay/webhook",
    }


@router.get("/payment-config")
def get_payment_config(admin: User = Depends(adm), db: Session = Depends(get_db)):
    return _payment_config(db)


@router.put("/payment-config")
def set_payment_config(body: PaymentConfigIn, admin: User = Depends(adm), db: Session = Depends(get_db)):
    from app.runtime_settings import save

    changes = {"RAZORPAY_KEY_ID": body.key_id, "RAZORPAY_KEY_SECRET": body.key_secret, "RAZORPAY_WEBHOOK_SECRET": body.webhook_secret}
    changes = {k: v.strip() for k, v in changes.items() if v is not None}
    if changes.get("RAZORPAY_KEY_ID") and not changes["RAZORPAY_KEY_ID"].startswith(("rzp_test_", "rzp_live_")):
        raise HTTPException(400, "Key ID must start with rzp_test_ or rzp_live_")
    for k, v in changes.items():
        save(db, k, v)
    audit(db, admin, "update_payment_config", "setting", None, {"fields": sorted(changes), "key_id": settings.RAZORPAY_KEY_ID})  # never log secrets
    db.commit()
    return _payment_config(db)


class CompanyLogin(EmailModel):
    company_name: str = Field(min_length=1, max_length=150)
    owner_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=72)
    website: str = Field("", max_length=250)
    industry: str = Field("", max_length=100)
    location: str = Field("", max_length=120)


@router.post("/company-accounts")
def create_company_login(body: CompanyLogin, admin: User = Depends(adm), db: Session = Depends(get_db)):
    from sqlalchemy.exc import IntegrityError
    from app.routers.auth import _norm_name
    name = " ".join(body.company_name.split())
    if not _norm_name(name) or not body.owner_name.strip() or len(body.password.encode()) > 72 or not body.password.strip():
        raise HTTPException(422, "Check company, owner and password.")
    if db.query(User).filter_by(email=body.email).first():
        raise HTTPException(409, "This email already has an account.")
    if any(_norm_name(name) in {_norm_name(existing), *(_norm_name(a) for a in (aliases or "").split(","))}
           for existing, aliases in db.query(Company.name, Company.aliases)):
        raise HTTPException(409, "This company already exists. Use the existing company registration flow.")
    user = User(name=body.owner_name.strip(), email=body.email, password_hash=hash_password(body.password),
                role="recruiter", otp_after_logout=True)
    try:
        db.add(user)
        db.flush()
        co = Company(owner_id=user.id, name=name, website=body.website, industry=body.industry,
                     location=body.location, status="approved")
        db.add(co)
        db.flush()
        audit(db, admin, "create_company_login", "company", co.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Account already exists.")
    return {"id": co.id, "name": name}


@router.get("/companies/{cid}/jobs")
def company_jobs(cid: int, admin: User = Depends(adm), db: Session = Depends(get_db)):
    rows = db.query(Job).filter(Job.company_id == cid, Job.status != "removed").order_by(Job.id.desc())
    return [job_dict(j) for j in rows]


@router.get("/companies")
def companies(status: str = "", admin: User = Depends(adm), db: Session = Depends(get_db)):
    q = db.query(Company).filter(Company.owner_id.isnot(None))  # directory listings have no owner
    if status:
        q = q.filter(Company.status == status)
    return [{"id": c.id, "name": c.name, "website": c.website, "industry": c.industry, "location": c.location, "description": c.description,
             "status": c.status, "owner": {"id": c.owner.id, "name": c.owner.name, "email": c.owner.email}, "created_at": c.created_at,
             "jobs": db.query(Job).filter(Job.company_id == c.id).count()} for c in q.order_by(Company.id.desc()).all()]


class DecisionIn(BaseModel):
    approve: bool
    reason: str = ""


@router.post("/companies/{cid}/review")
def review_company(cid: int, body: DecisionIn, admin: User = Depends(adm), db: Session = Depends(get_db)):
    c = db.get(Company, cid)
    if not c:
        raise HTTPException(404, "Company not found")
    c.status = "approved" if body.approve else "rejected"
    merged = None
    if body.approve and c.owner_id:
        # if this company was already listed (reviews, ratings), hand the listing to its new owner instead of keeping a duplicate
        import re

        key = re.sub(r"[^a-z0-9]+", "", c.name.lower().replace("&", "and"))
        twin = next((x for x in db.query(Company).filter(Company.owner_id.is_(None), Company.id != c.id).all()
                     if re.sub(r"[^a-z0-9]+", "", x.name.lower().replace("&", "and")) == key), None)
        if twin:
            owner, name, site, desc, ind, loc, size = c.owner_id, c.name, c.website, c.description, c.industry, c.location, c.size
            db.query(Job).filter(Job.company_id == c.id).update({"company_id": twin.id})
            db.flush()
            c.owner_id = None
            db.flush()
            twin.owner_id, twin.status, twin.source = owner, "approved", "platform"
            twin.website, twin.description = site or twin.website, desc or twin.description
            twin.industry, twin.location, twin.size = ind or twin.industry, loc or twin.location, size or twin.size
            db.delete(c)
            merged = twin.id
            c = twin
    audit(db, admin, "company." + c.status, "company", c.id, {"reason": body.reason, "merged_into_listing": merged})
    notify(db, c.owner_id, f"Company {c.status}", body.reason or f"Your company '{c.name}' was {c.status}.", "/recruiter/company", "admin", email=True)
    db.commit()
    return {"status": c.status, "merged": merged}


@router.get("/jobs")
def jobs(flagged: bool = False, status: str = "", admin: User = Depends(adm), db: Session = Depends(get_db)):
    q = db.query(Job).filter(Job.status != "removed")
    if flagged:
        q = q.filter(Job.flagged == True)  # noqa: E712
    if status:
        q = q.filter(Job.status == status)
    out = []
    for j in q.order_by(Job.spam_score.desc(), Job.id.desc()).limit(200).all():
        d = job_dict(j)
        d.update({"spam_score": j.spam_score, "spam_reasons": j.spam_reasons or []})
        out.append(d)
    return out


@router.post("/jobs/{jid}/moderate")
def moderate(jid: int, action: str = Query(pattern="^(approve|remove)$"), admin: User = Depends(adm), db: Session = Depends(get_db)):
    j = db.get(Job, jid)
    if not j:
        raise HTTPException(404, "Job not found")
    if action == "remove":
        j.status = "removed"
        notify(db, j.company.owner_id, f"Job removed: {j.title}", "Removed by moderators for violating posting rules.", "/recruiter/jobs", "admin", email=True)
    else:  # approve a flagged job: publish it
        j.flagged = False
        j.status = "published"
        j.posted_at = j.posted_at or datetime.utcnow()
        j.expires_at = j.expires_at or j.posted_at + timedelta(days=30)
        fan_out_job_alerts(db, j)
    audit(db, admin, f"job.{action}", "job", j.id, {"title": j.title, "spam_score": j.spam_score})
    db.commit()
    return {"ok": True}


@router.get("/users")
def users(q: str = "", role: str = "", page: int = Query(1, ge=1), admin: User = Depends(adm), db: Session = Depends(get_db)):
    qs = db.query(User)
    if q:
        qs = qs.filter(User.email.like(f"%{q.lower()}%") | User.name.like(f"%{q}%"))
    if role:
        qs = qs.filter(User.role == role)
    total = qs.count()
    rows = qs.order_by(User.id.desc()).offset((page - 1) * 20).limit(20).all()
    return {"items": [{"id": u.id, "email": u.email, "name": u.name, "role": u.role, "is_active": u.is_active, "created_at": u.created_at} for u in rows],
            "total": total, "pages": max(1, -(-total // 20)), "page": page}


@router.post("/users/{uid}/toggle")
def toggle_user(uid: int, admin: User = Depends(adm), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    if u.id == admin.id or u.role == "admin":
        raise HTTPException(400, "Admin accounts cannot be suspended here")
    u.is_active = not u.is_active
    audit(db, admin, "user.activate" if u.is_active else "user.suspend", "user", u.id, {"email": u.email})
    db.commit()
    return {"is_active": u.is_active}


@router.get("/audit-logs")
def audit_logs(page: int = Query(1, ge=1), admin: User = Depends(adm), db: Session = Depends(get_db)):
    q = db.query(AuditLog)
    total = q.count()
    rows = q.order_by(AuditLog.id.desc()).offset((page - 1) * 30).limit(30).all()
    actors = {u.id: u.email for u in db.query(User).filter(User.id.in_({r.actor_id for r in rows if r.actor_id})).all()}
    return {"items": [{"id": r.id, "actor": actors.get(r.actor_id, "system"), "action": r.action, "entity": r.entity, "entity_id": r.entity_id,
                       "meta": r.meta, "at": r.created_at} for r in rows], "total": total, "pages": max(1, -(-total // 30))}


@router.get("/emails")
def emails(admin: User = Depends(adm), db: Session = Depends(get_db)):
    rows = db.query(EmailOutbox).order_by(EmailOutbox.id.desc()).limit(50).all()
    return [{"id": e.id, "to": e.to, "subject": e.subject, "body": e.body, "sent": e.sent, "at": e.created_at} for e in rows]


# ---------- jobs from company careers pages ----------
class SourceIn(BaseModel):
    board: str  # careers page link (jobs.lever.co/paytm, boards.greenhouse.io/stripe, jobs.ashbyhq.com/atlan) or "kind:handle"
    company_name: str = ""
    india_only: bool = True


def _source_out(db: Session, s) -> dict:
    from app.job_import import LABELS

    live = db.query(Job).filter(Job.source_id == s.id, Job.status == "published").count()
    return {"id": s.id, "kind": s.kind, "kind_label": LABELS.get(s.kind, s.kind), "handle": s.handle, "company_name": s.company_name,
            "india_only": s.india_only, "active": s.active, "last_run": s.last_run, "last_count": s.last_count, "last_error": s.last_error, "live_jobs": live}


@router.get("/job-sources")
def job_sources(admin: User = Depends(adm), db: Session = Depends(get_db)):
    from app.core import settings
    from app.models import JobSource

    rows = db.query(JobSource).order_by(JobSource.kind, JobSource.company_name, JobSource.handle).all()
    imported = db.query(Job).filter(Job.source.isnot(None), Job.source != "platform", Job.status == "published").count()
    return {"items": [_source_out(db, s) for s in rows], "imported_live": imported, "adzuna_ready": bool(settings.ADZUNA_APP_ID and settings.ADZUNA_APP_KEY),
            "enabled": settings.JOB_IMPORT_ENABLED, "every_hours": settings.JOB_IMPORT_EVERY_HOURS}


@router.post("/job-sources")
def add_job_source(body: SourceIn, admin: User = Depends(adm), db: Session = Depends(get_db)):
    from app.core import settings
    from app.job_import import parse_board_url, run_source
    from app.models import JobSource

    parsed = parse_board_url(body.board)
    if not parsed:
        raise HTTPException(400, "Paste the company's careers page link from Greenhouse, Lever or Ashby, e.g. https://jobs.lever.co/paytm")
    kind, handle = parsed
    if kind == "adzuna" and not (settings.ADZUNA_APP_ID and settings.ADZUNA_APP_KEY):
        raise HTTPException(400, "Add the Adzuna key in backend/.env first")
    if db.query(JobSource).filter(JobSource.kind == kind, JobSource.handle == handle).first():
        raise HTTPException(409, "This careers page is already added")
    s = JobSource(kind=kind, handle=handle, company_name=(body.company_name.strip() or (handle[8:] if handle.startswith("company:") else handle.replace("-", " ").title()))[:120], india_only=body.india_only)
    db.add(s)
    db.commit()
    res = run_source(db, s, notify_alerts=False)
    audit(db, admin, "job_source.add", "job_source", s.id, {"kind": kind, "handle": handle})
    db.commit()
    return {**_source_out(db, s), "result": res}


@router.post("/job-sources/{sid}/run")
def run_job_source(sid: int, admin: User = Depends(adm), db: Session = Depends(get_db)):
    from app.job_import import run_source
    from app.models import JobSource

    s = db.get(JobSource, sid)
    if not s:
        raise HTTPException(404, "Source not found")
    res = run_source(db, s)
    return {**_source_out(db, s), "result": res}


@router.post("/job-sources/{sid}/toggle")
def toggle_job_source(sid: int, admin: User = Depends(adm), db: Session = Depends(get_db)):
    """Switching a source off also hides its jobs; switching it back on brings them back at the next refresh."""
    from app.models import JobSource

    s = db.get(JobSource, sid)
    if not s:
        raise HTTPException(404, "Source not found")
    s.active = not s.active
    if not s.active:
        db.query(Job).filter(Job.source_id == s.id, Job.status == "published").update({Job.status: "closed"}, synchronize_session=False)
    audit(db, admin, "job_source.toggle", "job_source", s.id, {"active": s.active})
    db.commit()
    return _source_out(db, s)


@router.delete("/job-sources/{sid}")
def delete_job_source(sid: int, admin: User = Depends(adm), db: Session = Depends(get_db)):
    from app.models import JobSource

    s = db.get(JobSource, sid)
    if not s:
        raise HTTPException(404, "Source not found")
    db.query(Job).filter(Job.source_id == s.id, Job.status == "published").update({Job.status: "closed"}, synchronize_session=False)
    db.query(Job).filter(Job.source_id == s.id).update({Job.source_id: None}, synchronize_session=False)
    audit(db, admin, "job_source.delete", "job_source", s.id, {"kind": s.kind, "handle": s.handle})
    db.delete(s)
    db.commit()
    return {"ok": True}


@router.post("/job-sources/run-all")
def run_all_sources(admin: User = Depends(adm), db: Session = Depends(get_db)):
    from app.job_import import run_all

    return run_all(db)

# Credential values are write-only. Admin checks never send mail or WhatsApp messages.
def integration_status():
    from app.runtime_settings import INTEGRATIONS, PRIVATE
    from app.ai import provider
    return {"values": {k: getattr(settings, k) for k in INTEGRATIONS if k not in PRIVATE},
            "configured": {k: bool(getattr(settings, k)) for k in PRIVATE},
            "ai_ready": bool(provider()[0]), "smtp_ready": bool(settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD),
            "whatsapp_ready": bool(settings.WHATSAPP_PHONE_ID and settings.WHATSAPP_TOKEN)}


@router.get("/config")
def config(admin: User = Depends(adm)):
    return integration_status()


@router.put("/config")
def update_config(body: dict, admin: User = Depends(adm), db: Session = Depends(get_db)):
    import re
    from app.runtime_settings import INTEGRATIONS, save_integrations, _env_values
    from app.routers.auth import EMAIL_RE
    changes = {}
    for key, value in body.items():
        if key not in INTEGRATIONS or not isinstance(value, str) or not value.isprintable() or len(value) > 4096:
            raise HTTPException(422, "Invalid configuration field.")
        value = value.strip()
        if not value:
            continue
        if key == "RESUME_QUESTIONS" and value not in ("5","10","15","20","25","30"):
            raise HTTPException(422, "Choose 5 to 30 questions in steps of five.")
        if key == "AI_PROVIDER" and value not in ("gemini", "gpt"):
            raise HTTPException(422, "Select GPT or Gemini.")
        if key == "SMTP_HOST" and value not in ("smtp.hostinger.com", _env_values[key]):
            raise HTTPException(422, "Use Hostinger or the SMTP host configured on the server.")
        if key == "SMTP_PORT" and value not in ("465", "587"):
            raise HTTPException(422, "Choose SMTP port 465 or 587.")
        if key in ("MAIL_FROM", "SUPPORT_EMAIL") and not EMAIL_RE.fullmatch(value):
            raise HTTPException(422, "Invalid sender or support email.")
        if key == "WHATSAPP_PHONE_ID" and not re.fullmatch("[0-9]{5,25}", value):
            raise HTTPException(422, "Invalid WhatsApp phone number ID.")
        if key.endswith("_MODEL") and not re.fullmatch("[a-zA-Z0-9._:/-]{1,120}", value):
            raise HTTPException(422, "Invalid model name.")
        changes[key] = value
    if changes.get("SMTP_HOST", settings.SMTP_HOST) != settings.SMTP_HOST and not changes.get("SMTP_PASSWORD"):
        raise HTTPException(422, "Enter the password for the new SMTP server.")
    audit(db, admin, "update_config", "setting", None, {"fields":sorted(changes)})
    save_integrations(db, changes)
    return integration_status()


@router.post("/config/test-email")
def check_smtp(admin: User = Depends(adm)):
    import smtplib
    import ssl
    if not integration_status()["smtp_ready"]:
        raise HTTPException(422, "Save SMTP settings first.")
    try:
        ctx = ssl.create_default_context()
        host, port = settings.SMTP_HOST, settings.SMTP_PORT
        client = smtplib.SMTP_SSL(host, port, timeout=8, context=ctx) if port == 465 else smtplib.SMTP(host, port, timeout=8)
        with client:
            if port != 465:
                client.starttls(context=ctx)
            client.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
    except (OSError, smtplib.SMTPException):
        raise HTTPException(502, "SMTP connection or login failed.")
    return {"message":"SMTP login successful. No email sent."}


@router.post("/config/test-whatsapp")
def check_whatsapp(admin: User = Depends(adm)):
    import httpx
    if not integration_status()["whatsapp_ready"] or not settings.WHATSAPP_PHONE_ID.isdigit():
        raise HTTPException(422, "Save WhatsApp credentials first.")
    try:
        r = httpx.get("https://graph.facebook.com/v24.0/" + settings.WHATSAPP_PHONE_ID,
                      headers={"Authorization":"Bearer " + settings.WHATSAPP_TOKEN}, params={"fields":"id"}, timeout=8)
        r.raise_for_status()
        if r.json().get("id") != settings.WHATSAPP_PHONE_ID:
            raise ValueError
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "WhatsApp sender verification failed.")
    return {"message":"WhatsApp sender verified. No message sent."}
