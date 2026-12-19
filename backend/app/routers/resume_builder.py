"""Resume Builder, ATS score and Razorpay payments for premium templates.

Payments: the server creates the Razorpay order (so the amount is ours, not the browser's) and marks it paid only after it
checks Razorpay's HMAC signature, or after the signed webhook arrives. Without Razorpay keys, and only in dev mode
(DEV_OTP_IN_RESPONSE=true), a clearly labelled test payment unlocks the templates without moving money.
"""
import hashlib
import hmac
import json
import logging
import os
import uuid
from datetime import datetime
from typing import List, Optional

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import ai, ats
from app.core import get_db, require_role, settings
from app.models import Job, Payment, Resume, ResumeDraft, User
from app.resume_templates import ACCENTS, HEX_RE, PREMIUM_IDS, TEMPLATE_IDS, TEMPLATES, render, to_docx, to_text
from app.services import audit, get_profile, notify, pskills

log = logging.getLogger("awake.payments")
router = APIRouter(prefix="/api/resume-builder", tags=["resume builder"])
hooks = APIRouter(prefix="/api/payments", tags=["payments"])
cand = require_role("candidate")
PRODUCT = "resume_premium"


# ---------------------------------------------------------------------------------------------
# data shape
# ---------------------------------------------------------------------------------------------
S = lambda n: Field(default="", max_length=n)  # noqa: E731


class Exp(BaseModel):
    role: str = S(120); company: str = S(120); location: str = S(80); start: str = S(30); end: str = S(30); points: str = S(3000)


class Edu(BaseModel):
    degree: str = S(150); school: str = S(150); location: str = S(80); start: str = S(30); end: str = S(30); details: str = S(300)


class Proj(BaseModel):
    name: str = S(120); link: str = S(200); points: str = S(2000)


class ResumeData(BaseModel):
    name: str = S(100); title: str = S(120); email: str = S(150); phone: str = S(30); location: str = S(100)
    links: List[str] = Field(default_factory=list, max_length=5)
    summary: str = S(1500)
    skills: List[str] = Field(default_factory=list, max_length=40)
    experience: List[Exp] = Field(default_factory=list, max_length=12)
    education: List[Edu] = Field(default_factory=list, max_length=8)
    projects: List[Proj] = Field(default_factory=list, max_length=10)
    certifications: List[str] = Field(default_factory=list, max_length=15)
    achievements: List[str] = Field(default_factory=list, max_length=15)
    languages: List[str] = Field(default_factory=list, max_length=10)


def clip(d: dict) -> dict:
    """Short strings in the plain lists too (pydantic limits list length, this limits each item)."""
    for k in ("links", "skills", "certifications", "achievements", "languages"):
        d[k] = [str(x).strip()[:200] for x in d.get(k) or [] if str(x).strip()]
    return d


class DraftIn(BaseModel):
    data: ResumeData
    template: str = "classic"
    accent: str = ""


def check_style(template: str, accent: str):
    if template not in TEMPLATE_IDS:
        raise HTTPException(422, "Choose a template")
    if accent and not HEX_RE.match(accent):
        raise HTTPException(422, "Choose an accent colour")


# ---------------------------------------------------------------------------------------------
# access
# ---------------------------------------------------------------------------------------------
def unlocked(db: Session, user: User) -> bool:
    q = db.query(Payment).filter(Payment.user_id == user.id, Payment.product == PRODUCT, Payment.status == "paid")
    if pay_mode() != "test":
        q = q.filter(Payment.simulated == False)  # noqa: E712  test unlocks only count while test mode is on
    return q.count() > 0


def pay_mode() -> str:
    if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET:
        return "razorpay"
    return "test" if settings.DEV_OTP_IN_RESPONSE else "off"


def from_profile(db: Session, user: User) -> dict:
    p = get_profile(db, user)
    exp = [{"role": e.get("title", ""), "company": e.get("company", ""), "location": "", "start": "",
            "end": f"{e['years']} yrs" if e.get("years") else "", "points": e.get("description", "")} for e in (p.experience or [])]
    edu = [{"degree": e.get("degree", ""), "school": e.get("institution", ""), "location": "", "start": "", "end": str(e.get("year") or ""), "details": ""}
           for e in (p.education or [])]
    proj = [{"name": x.get("title", ""), "link": x.get("url", ""), "points": x.get("description", "")} for x in (p.projects or [])]
    links = [x for x in [p.portfolio_url, f"github.com/{p.github_username}" if p.github_username else ""] if x]
    data = {"name": user.name or "", "title": p.headline or "", "email": user.email, "phone": user.phone or "", "location": p.location or "",
            "links": links, "summary": p.summary or "", "skills": pskills(p), "experience": exp, "education": edu, "projects": proj,
            "certifications": [], "achievements": [], "languages": []}
    return clip(ResumeData(**{k: (str(v)[:100] if isinstance(v, str) and k == "name" else v) for k, v in data.items()}).model_dump())


def draft_of(db: Session, user: User) -> ResumeDraft:
    d = db.query(ResumeDraft).filter(ResumeDraft.user_id == user.id).first()
    if not d:
        d = ResumeDraft(user_id=user.id, data=from_profile(db, user), template="classic", accent=ACCENTS[0])
        db.add(d)
        db.commit()
    return d


# ---------------------------------------------------------------------------------------------
# builder
# ---------------------------------------------------------------------------------------------
@router.get("/config")
def config(user: User = Depends(cand), db: Session = Depends(get_db)):
    mode = pay_mode()
    return {"templates": TEMPLATES, "accents": ACCENTS, "price": settings.RESUME_PREMIUM_PRICE, "unlocked": unlocked(db, user),
            "payment_mode": mode, "key_id": settings.RAZORPAY_KEY_ID if mode == "razorpay" else ""}


@router.get("/draft")
def get_draft(user: User = Depends(cand), db: Session = Depends(get_db)):
    d = draft_of(db, user)
    return {"data": d.data, "template": d.template, "accent": d.accent or ACCENTS[0], "updated_at": str(d.updated_at)}


@router.put("/draft")
def put_draft(body: DraftIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    check_style(body.template, body.accent)
    d = draft_of(db, user)
    d.data, d.template, d.accent = clip(body.data.model_dump()), body.template, body.accent or d.accent
    db.commit()
    return {"ok": True, "updated_at": str(d.updated_at)}


@router.post("/draft/reset")
def reset_draft(user: User = Depends(cand), db: Session = Depends(get_db)):
    """Fill the builder again from the profile."""
    d = draft_of(db, user)
    d.data = from_profile(db, user)
    db.commit()
    return {"data": d.data, "template": d.template, "accent": d.accent}


@router.post("/render")
def render_page(body: DraftIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    """Live preview of unsaved edits. A premium template comes back watermarked until it is paid for."""
    check_style(body.template, body.accent)
    locked = body.template in PREMIUM_IDS and not unlocked(db, user)
    html = render(clip(body.data.model_dump()), body.template, body.accent, locked, settings.RESUME_PREMIUM_PRICE)
    return {"html": html, "locked": locked}


def file_name(data: dict, ext: str) -> str:
    base = "_".join((data.get("name") or "My").split()[:2]) or "My"
    safe = "".join(ch for ch in base if ch.isalnum() or ch in "_-") or "My"
    return f"{safe}_Resume.{ext}"


@router.get("/docx")
def download_docx(user: User = Depends(cand), db: Session = Depends(get_db)):
    """ATS-safe Word file of the saved resume (Simple layout). Free for everyone."""
    d = draft_of(db, user)
    accent = d.accent if d.template in PREMIUM_IDS and unlocked(db, user) else ""
    return Response(to_docx(d.data, accent), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{file_name(d.data, "docx")}"'})


class SuggestIn(BaseModel):
    data: ResumeData
    kind: str = Field(pattern="^(summary|bullets)$")
    index: int = Field(default=0, ge=0, le=20)  # which experience entry, for kind=bullets


def _years(data: dict) -> str:
    n = len(data.get("experience") or [])
    return "fresher" if n == 0 else f"{n} role{'s' if n > 1 else ''} of experience"


@router.post("/suggest")
def suggest(body: SuggestIn, user: User = Depends(cand)):
    """Draft text for the summary or for one job's bullet points. Uses the LLM if OPENAI_API_KEY is set, otherwise a template
    built only from what the user already entered. The user edits it: nothing is saved here."""
    d = clip(body.data.model_dump())
    if body.kind == "summary":
        llm = ai._llm_json("Write a 2-3 sentence resume summary in first-person-implied style. Use only facts given. No invented numbers. "
                           'Return JSON {"text": string}.', json.dumps({k: d[k] for k in ("title", "skills", "experience", "education", "projects")})[:6000])
        if llm and isinstance(llm.get("text"), str) and llm["text"].strip():
            return {"text": llm["text"].strip()[:1500], "source": "ai"}
        title = d["title"] or "Professional"
        skills = ", ".join(d["skills"][:6])
        who = f"{title} with {_years(d)}" if d["experience"] else f"{title}, early in my career"
        text = f"{who}" + (f", skilled in {skills}." if skills else ".") + " Focused on delivering clear, reliable work and learning quickly."
        return {"text": text[:1500], "source": "template"}
    if body.index >= len(d["experience"]):
        raise HTTPException(404, "Experience entry not found")
    e = d["experience"][body.index]
    llm = ai._llm_json("Rewrite these resume bullet points: start each with a strong action verb, keep them factual, do NOT invent numbers. "
                       'Return JSON {"text": string with one bullet per line, no bullet symbols}.', json.dumps(e)[:4000])
    if llm and isinstance(llm.get("text"), str) and llm["text"].strip():
        return {"text": llm["text"].strip()[:3000], "source": "ai"}
    lines = [x.strip(" -•*\t") for x in (e.get("points") or "").splitlines() if x.strip(" -•*\t")]
    if not lines:
        role = e.get("role") or "the role"
        lines = [f"Worked as {role}" + (f" at {e['company']}" if e.get("company") else ""), "Add what you built or improved, with a number (for example: reduced load time by 40%)"]
    else:
        lines = [x[0].upper() + x[1:] for x in lines]
    return {"text": "\n".join(lines)[:3000], "source": "template"}


@router.post("/save-to-resumes")
def save_to_resumes(user: User = Depends(cand), db: Session = Depends(get_db)):
    """Add the built resume to My resumes as a DOCX, so it can be used to apply for jobs."""
    d = draft_of(db, user)
    data = to_docx(d.data)
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    path = os.path.join(settings.UPLOAD_DIR, f"{uuid.uuid4().hex}.docx")
    with open(path, "wb") as fh:
        fh.write(data)
    text = to_text(d.data)
    r = Resume(user_id=user.id, filename=file_name(d.data, "docx").replace("_Resume", "_Resume_Builder"), path=path, text=text[:50000], parsed=ai.parse_resume(text))
    db.add(r)
    db.commit()
    return {"id": r.id, "filename": r.filename}


# ---------------------------------------------------------------------------------------------
# ATS score
# ---------------------------------------------------------------------------------------------
def job_text(db: Session, job_id: Optional[int]) -> tuple:
    if not job_id:
        return "", None
    j = db.get(Job, job_id)
    if not j or j.status != "published":
        raise HTTPException(404, "Job not found")
    return f"{j.title}\n{ai.full_description(j)}", {"id": j.id, "title": j.title}


class AtsIn(BaseModel):
    source: str = Field(pattern="^(builder|resume)$")
    resume_id: Optional[int] = None
    job_id: Optional[int] = None
    jd_text: str = Field(default="", max_length=15000)


@router.post("/ats-check")
def ats_check(body: AtsIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    jd, job = job_text(db, body.job_id)
    jd = jd or body.jd_text
    if body.source == "builder":
        res = ats.score_text(to_text(draft_of(db, user).data), jd)
        res["source"] = "Resume Builder"
    else:
        r = db.get(Resume, body.resume_id or 0)
        if not r or r.user_id != user.id:
            raise HTTPException(404, "Resume not found")
        kind = "docx" if r.filename.lower().endswith(".docx") else "pdf"
        try:
            with open(r.path, "rb") as fh:
                res = ats.score_file(kind, fh.read(), jd, r.filename)
        except OSError:
            res = ats.analyze(r.text or "", jd, kind=kind, filename=r.filename)
        res["source"] = r.filename
    res["job"] = job
    return res


@router.post("/ats-check/upload")
async def ats_check_upload(file: UploadFile = File(...), jd_text: str = Form(default="", max_length=15000), job_id: Optional[int] = Form(default=None),
                           user: User = Depends(cand), db: Session = Depends(get_db)):
    """Score a file without keeping it."""
    data = await file.read(settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    try:
        kind = ai.check_upload(file.filename or "", data)
        jd, job = job_text(db, job_id)
        res = ats.score_file(kind, data, jd or jd_text, os.path.basename(file.filename or ""))
    except ValueError as e:
        raise HTTPException(400, str(e))
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "Could not read this file. Try another PDF or DOCX.")
    res["source"] = os.path.basename(file.filename or "resume")[:200]
    res["job"] = job
    return res


# ---------------------------------------------------------------------------------------------
# payments
# ---------------------------------------------------------------------------------------------
def mark_paid(db: Session, p: Payment, payment_id: str):
    if p.status == "paid":
        return
    p.status, p.payment_id, p.paid_at = "paid", payment_id, datetime.utcnow()
    audit(db, db.get(User, p.user_id), "payment.paid", "payment", p.id,
          {"product": p.product, "order_id": p.order_id, "payment_id": payment_id, "amount": p.amount // 100, "test": p.simulated})
    notify(db, p.user_id, "Premium resume templates unlocked", f"Payment of ₹{p.amount // 100} received. Every premium template is now yours.", "/resume-builder")
    db.commit()


@router.post("/payments/order")
def create_order(user: User = Depends(cand), db: Session = Depends(get_db)):
    if unlocked(db, user):
        raise HTTPException(409, "Premium templates are already unlocked on your account")
    mode = pay_mode()
    if mode == "off":
        raise HTTPException(503, "Payments are not set up yet. Please try again later.")
    amount = settings.RESUME_PREMIUM_PRICE * 100
    receipt = f"rb_{user.id}_{uuid.uuid4().hex[:10]}"
    if mode == "razorpay":
        try:
            r = httpx.post("https://api.razorpay.com/v1/orders", auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET), timeout=15,
                           json={"amount": amount, "currency": "INR", "receipt": receipt, "notes": {"product": PRODUCT, "user_id": str(user.id)}})
        except httpx.HTTPError:
            raise HTTPException(502, "Could not reach Razorpay. Please try again.")
        if r.status_code != 200:
            log.warning("Razorpay order failed: %s %s", r.status_code, r.text[:300])
            raise HTTPException(502, "Razorpay did not accept the order. Please try again.")
        order_id = r.json()["id"]
    else:
        order_id = "test_order_" + uuid.uuid4().hex[:14]
    db.add(Payment(user_id=user.id, product=PRODUCT, amount=amount, order_id=order_id, simulated=mode == "test"))
    db.commit()
    return {"order_id": order_id, "amount": amount, "currency": "INR", "mode": mode, "key_id": settings.RAZORPAY_KEY_ID if mode == "razorpay" else "",
            "name": "Awake India Jobs", "description": "Premium resume templates (lifetime)",
            "prefill": {"name": user.name or "", "email": user.email, "contact": user.phone or ""}}


class VerifyIn(BaseModel):
    razorpay_order_id: str = Field(max_length=64)
    razorpay_payment_id: str = Field(max_length=64)
    razorpay_signature: str = Field(max_length=256)


def my_order(db: Session, user: User, order_id: str) -> Payment:
    p = db.query(Payment).filter(Payment.order_id == order_id).first()
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Order not found")
    return p


@router.post("/payments/verify")
def verify(body: VerifyIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    if pay_mode() != "razorpay":
        raise HTTPException(400, "Razorpay is not set up")
    p = my_order(db, user, body.razorpay_order_id)
    expected = hmac.new(settings.RAZORPAY_KEY_SECRET.encode(), f"{body.razorpay_order_id}|{body.razorpay_payment_id}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, body.razorpay_signature):
        p.status = "failed" if p.status != "paid" else p.status
        db.commit()
        raise HTTPException(400, "Payment could not be verified. If money was taken, it will be refunded by Razorpay, or contact support.")
    mark_paid(db, p, body.razorpay_payment_id)
    return {"ok": True, "unlocked": True}


class SimIn(BaseModel):
    order_id: str = Field(max_length=64)


@router.post("/payments/test-pay")
def test_pay(body: SimIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    """Dev only, and only while no Razorpay keys are set: complete a test order without money."""
    if pay_mode() != "test":
        raise HTTPException(403, "Test payments are switched off")
    p = my_order(db, user, body.order_id)
    if not p.simulated:
        raise HTTPException(400, "This is not a test order")
    mark_paid(db, p, "test_pay_" + uuid.uuid4().hex[:12])
    return {"ok": True, "unlocked": True}


@router.get("/payments")
def my_payments(user: User = Depends(cand), db: Session = Depends(get_db)):
    rows = db.query(Payment).filter(Payment.user_id == user.id, Payment.status == "paid").order_by(Payment.id.desc()).all()
    return [{"order_id": p.order_id, "payment_id": p.payment_id, "amount": p.amount / 100, "currency": p.currency, "test": p.simulated,
             "paid_at": str(p.paid_at), "product": "Premium resume templates"} for p in rows]


@hooks.post("/razorpay/webhook")
async def webhook(request: Request, db: Session = Depends(get_db)):
    """Backup for when the browser closes before /verify: Razorpay calls this with a signed event."""
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        raise HTTPException(404, "Not found")
    raw = await request.body()
    sig = request.headers.get("X-Razorpay-Signature", "")
    expected = hmac.new(settings.RAZORPAY_WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        raise HTTPException(400, "Bad signature")
    try:
        ev = json.loads(raw)
        pay = ev["payload"]["payment"]["entity"]
    except (ValueError, KeyError, TypeError):
        return {"ok": True}
    if ev.get("event") in ("payment.captured", "order.paid") and pay.get("order_id"):
        p = db.query(Payment).filter(Payment.order_id == pay["order_id"]).first()
        if p and not p.simulated and int(pay.get("amount") or 0) >= p.amount:
            mark_paid(db, p, pay.get("id") or "")
    return {"ok": True}

