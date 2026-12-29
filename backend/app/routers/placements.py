"""Placement records, private offer letters and scheduled candidate check-ins."""
import asyncio
import io
import logging
import secrets
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String, Date, JSON, ForeignKey, LargeBinary, Boolean, UniqueConstraint
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, relationship, deferred
from sqlalchemy.orm.exc import StaleDataError

from app.core import Base, SessionLocal, get_db, require_role, settings
from app.models import Application, Company, Interview, User, Job
from app.services import audit, notify, set_status

router = APIRouter(prefix="/api/placements", tags=["placements"])
member = require_role("candidate", "recruiter", "admin")
candidate = require_role("candidate")
recruiter = require_role("recruiter")
admin = require_role("admin")
log = logging.getLogger(__name__)


def today():
    return (datetime.utcnow() + timedelta(hours=5, minutes=30)).date()


class Placement(Base):
    __tablename__ = "placements"
    id = Column(Integer, ForeignKey("applications.id"), primary_key=True, autoincrement=False)
    app = relationship(Application)
    version = Column(Integer, nullable=False)
    __mapper_args__ = {"version_id_col": version}
    letter = deferred(Column(LargeBinary))
    sent = Column(Date)
    planned = Column(Date)
    joined = Column(Date)
    receipt = Column(String, default="")
    outcome = Column(String, default="waiting")
    employer = Column(String, default="")
    feedback = Column(JSON)
    followup = Column(JSON)
    verified = Column(Date)
    code = Column(String, unique=True)
    published = Column(Boolean, default=False)
    fee = Column(Integer, default=0)
    invoice = Column(String, unique=True)
    billed = Column(Date)
    snapshot = Column(JSON)
    interview_id = Column(Integer, ForeignKey("interviews.id"))
    interview = relationship(Interview)
    employer_offer = Column(Boolean, default=False)


class CheckIn(Base):
    __tablename__ = "placement_checkins"
    id = Column(Integer, primary_key=True)
    application_id = Column(Integer, ForeignKey("applications.id"))
    event = Column(String)
    __table_args__ = (UniqueConstraint("application_id", "event"),)


def commit(db):
    try:
        db.commit()
    except (IntegrityError, StaleDataError):
        db.rollback()
        raise HTTPException(409, "This record changed. Refresh and try again.")


def track(db, app, iv=None):
    p = db.get(Placement, app.id)
    if not p:
        p = Placement(id=app.id, app=app, employer_offer=app.status == "Offer")
        db.add(p)
    if iv:
        p.interview = iv
    return p


def owned(db, user, aid):
    a = db.get(Application, aid)
    if not a or (user.role == "candidate" and a.candidate_id != user.id) or (
            user.role == "recruiter" and a.job.company.owner_id != user.id):
        raise HTTPException(404, "Application not found")
    return a


def student_message(db, p, title, message):
    a = p.app
    link = f"/placements?application={p.id}"
    text = f"Hi {a.candidate.name}, {message} Role: {a.job.title} at {a.job.company.name}."
    notify(db, a.candidate_id, title, text, link, "placement", email=True)



def admins(db, p, title):
    for u in db.query(User).filter_by(role="admin", is_active=True):
        notify(db, u.id, title, f"{p.app.job.company.name} · Application #{p.id}",
               f"/placements?application={p.id}", "placement")


def employer_message(db, p, title):
    owner = p.app.job.company.owner_id
    if owner:
        notify(db, owner, title, f"Application #{p.id} · {p.app.job.title}",
               f"/placements?application={p.id}", "placement")


def identity(p):
    a = p.app
    return p.snapshot or dict(name=a.candidate.name, company=a.job.company.name, title=a.job.title)


def view(p, role):
    data = dict(id=p.id, **identity(p), sent=p.sent, planned=p.planned, receipt=p.receipt,
                outcome=p.outcome, joined=p.joined, verified=p.verified, employer=p.employer,
                job_id=p.app.job_id, employer_offer=p.employer_offer, stage=p.app.status)
    if p.sent and p.outcome == "offered" and p.receipt != "received":
        data["outcome"] = "sent"
    if role != "recruiter":
        data.update(feedback=p.feedback, followup=p.followup, published=p.published, code=p.code)
    elif p.app.job.company.blind_mode and p.app.status in ("Applied", "Viewed"):
        data["name"] = f"Candidate #{p.id}"
    if role != "candidate":
        data.update(fee=p.fee, invoice=p.invoice, billed=p.billed)
    return data


@router.get("")
def records(user: User = Depends(member), db: Session = Depends(get_db)):
    query = db.query(Placement).join(Application, Placement.id == Application.id)
    if user.role == "candidate":
        query = query.filter(Application.candidate_id == user.id)
    elif user.role == "recruiter":
        query = query.join(Job, Application.job_id == Job.id).join(Company, Job.company_id == Company.id).filter(Company.owner_id == user.id)
    rows = query.order_by(Placement.id.desc()).all()
    data = {"records": [view(p, user.role) for p in rows], "today": today()}
    if user.role == "admin":
        data.update(companies=db.query(Company).filter(Company.owner_id.isnot(None)).count(),
                    interviews=db.query(Interview).filter_by(status="completed").count())
    return data


@router.post("/{aid}/offer")
def offer(aid: int, joining: date = Form(...), letter: UploadFile = File(...),
          user: User = Depends(recruiter), db: Session = Depends(get_db)):
    app = owned(db, user, aid)
    if app.job.company.status != "approved":
        raise HTTPException(403, "Company approval is required to send offers.")
    if app.status not in ("Shortlisted", "Interview", "Selected", "Offer") or joining < today():
        raise HTTPException(422, "Shortlist the candidate and choose today or a future joining date.")
    content = letter.file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024 or not content.startswith(b"%PDF-") or b"%%EOF" not in content[-2048:]:
        raise HTTPException(422, "Upload a PDF of up to 5 MB.")
    from pypdf import PdfReader
    try:
        doc = PdfReader(io.BytesIO(content))
        if doc.is_encrypted or not doc.pages:
            raise ValueError()
    except Exception:
        raise HTTPException(422, "Choose a readable PDF without a password.")
    p = track(db, app)
    if p.sent or p.joined or p.verified:
        raise HTTPException(409, "An offer or joining record already exists.")
    p.letter, p.sent, p.planned = content, today(), joining
    p.employer_offer, p.outcome = True, "offered"
    set_status(db, app, "Offer", user)
    student_message(db, p, "Congratulations! Your offer is ready", "Please open your private offer letter and confirm whether you received it.")
    audit(db, user, "placement.offer", "application", aid)
    commit(db)
    return {"ok": True}


class Update(BaseModel):
    status: Literal["received", "missing", "help", "accepted", "offered", "joined", "postponed", "declined", "withdrawn", "waiting", "rejected", "no_interview"]
    day: date | None = None


@router.post("/{aid}/status")
def respond(aid: int, body: Update, user: User = Depends(candidate), db: Session = Depends(get_db)):
    app = owned(db, user, aid)
    if app.status in ("Applied", "Viewed") and not db.get(Placement, aid) and body.status not in ("offered", "joined"):
        raise HTTPException(409, "Report an offer or joining first.")
    p = track(db, app)
    s = body.status
    if p.verified or p.joined:
        raise HTTPException(409, "Contact support to correct a reported joining.")
    if s in {"received", "missing", "help"}:
        if not p.sent:
            raise HTTPException(409, "No letter has been sent.")
        if s == p.receipt:
            return {"ok": True}
        p.receipt = s
        if s != "received":
            admins(db, p, "Offer assistance requested")
    else:
        if s == "joined":
            if not body.day or body.day > today() or body.day < (app.created_at + timedelta(hours=5, minutes=30)).date():
                raise HTTPException(422, "Enter the actual joining date, from application date through today.")
            p.joined = body.day
            admins(db, p, "Joining reported • verification needed")
            student_message(db, p, "Congratulations on joining!",
                            "How was your hiring experience? Please share your private placement feedback with Awake India.")
        if s in ("postponed", "accepted"):
            if not body.day or body.day < today():
                raise HTTPException(422, "Choose the expected joining date.")
            p.planned = body.day
            if p.sent and s == "accepted":
                p.receipt = "received"
        if s == "offered" and not p.employer_offer:
            admins(db, p, "Candidate reported an outside offer")
        if p.outcome == s and s not in ("postponed", "accepted"):
            return {"ok": True}
        p.outcome = s
    employer_message(db, p, "Candidate update • " + s.replace("_", " "))
    audit(db, user, "placement." + s, "application", aid)
    commit(db)
    return {"ok": True}


class Feedback(BaseModel):
    interview: int = Field(ge=1, le=5)
    recruiter: int = Field(ge=1, le=5)
    platform: int = Field(ge=1, le=5)
    package: int | None = Field(default=None, ge=1, le=1000000000)
    money_requested: bool
    experience: str = Field(default="", max_length=1500)
    story: str = Field(default="", max_length=500)
    consent: bool = False
    share_package: bool = False


class Followup(BaseModel):
    salary: Literal["on_time", "late", "not_due", "unpaid", "prefer_not_to_say"]
    environment: int = Field(ge=1, le=5)
    satisfaction: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)


def joined_record(db, user, aid):
    owned(db, user, aid)
    p = db.get(Placement, aid)
    if not p or not p.joined:
        raise HTTPException(409, "Confirm joining first.")
    return p


@router.post("/{aid}/feedback")
def feedback(aid: int, body: Feedback, user: User = Depends(candidate), db: Session = Depends(get_db)):
    p = joined_record(db, user, aid)
    if body.consent and not body.story.strip():
        raise HTTPException(422, "Add a public story or turn off sharing.")
    if body.money_requested and not (p.feedback or {}).get("money_requested"):
        admins(db, p, "Private report • payment requested")
    p.feedback, p.published = body.model_dump(), False
    commit(db)
    return {"ok": True}


@router.post("/{aid}/followup")
def followup(aid: int, body: Followup, user: User = Depends(candidate), db: Session = Depends(get_db)):
    p = joined_record(db, user, aid)
    if today() < p.joined + timedelta(days=30):
        raise HTTPException(409, "The check-in opens after 30 days.")
    p.followup = body.model_dump()
    if body.salary in ("late", "unpaid"):
        admins(db, p, "Private salary concern")
    commit(db)
    return {"ok": True}


@router.post("/{aid}/employer")
def confirm(aid: int, body: Update, user: User = Depends(recruiter), db: Session = Depends(get_db)):
    p = joined_record(db, user, aid)
    if (p.verified and body.status != "joined") or body.status not in ("joined", "withdrawn"):
        raise HTTPException(409, "This joining cannot be changed.")
    p.employer = "confirmed" if body.status == "joined" else "disputed"
    admins(db, p, "Employer " + p.employer + " joining")
    audit(db, user, "placement." + p.employer, "application", aid)
    commit(db)
    return {"ok": True}


class Decision(BaseModel):
    action: Literal["verify", "reopen", "publish", "hide", "invoice"]
    amount: int = Field(default=0, ge=0, le=10000000)
    evidence: str = Field(default="", max_length=300)


@router.post("/{aid}/decision")
def decide(aid: int, body: Decision, user: User = Depends(admin), db: Session = Depends(get_db)):
    p = joined_record(db, user, aid)
    action = body.action
    if action == "verify":
        if p.verified or not body.evidence.strip():
            raise HTTPException(409, "Record how you verified this joining.")
        p.snapshot = identity(p)
        p.verified, p.code = today(), secrets.token_urlsafe(16)
        student_message(db, p, "Placement verified", "Your placement badge, certificate and poster are ready.")
        employer_message(db, p, "Placement verified")
    elif action == "reopen":
        if p.invoice:
            raise HTTPException(409, "Resolve the invoice before reopening.")
        p.verified = p.joined = p.code = p.snapshot = None
        p.published, p.outcome, p.employer = False, "waiting", ""
        student_message(db, p, "Please check your joining details", "Please submit the corrected status in your application.")
    elif not p.verified:
        raise HTTPException(409, "Verify the joining first.")
    elif action == "invoice":
        if p.invoice or not body.amount or not body.evidence.strip() or p.employer != "confirmed":
            raise HTTPException(409, "Confirm joining and provide an agreed fee and agreement reference.")
        p.invoice, p.billed, p.fee = f"AIT-{aid}", today(), body.amount
        employer_message(db, p, "Placement invoice available")
    elif action == "publish":
        if not (p.feedback or {}).get("consent"):
            raise HTTPException(409, "The candidate has not opted in.")
        p.published = True
    else:
        p.published = False
    audit(db, user, "placement." + action, "application", aid, {"reference": body.evidence, "amount": body.amount})
    commit(db)
    return {"ok": True}


@router.get("/impact")
def impact(db: Session = Depends(get_db)):
    verified = db.query(Placement).filter(Placement.verified.isnot(None)).all()
    packages = [p.feedback["package"] for p in verified if p.feedback and p.feedback.get("share_package") and p.feedback.get("package")]
    stories = [{**identity(p), "story": p.feedback["story"]} for p in verified if p.published and p.feedback and p.feedback.get("consent")]
    return {"students": db.query(User).filter_by(role="candidate", is_active=True).count(),
            "companies": db.query(Company).filter(Company.owner_id.isnot(None), Company.status == "approved").count(),
            "placements": len(verified), "highest": max(packages, default=None), "stories": stories[-6:]}


@router.get("/verify/{code}")
def verify(code: str, db: Session = Depends(get_db)):
    p = db.query(Placement).filter_by(code=code).first()
    if not p or not p.verified:
        raise HTTPException(404, "No verified placement for this code.")
    return {**identity(p), "verified": p.verified, "joined": p.joined}


def document(p, kind):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import simpleSplit
    out = io.BytesIO()
    w, h = (650, 790) if kind == "poster" else (842, 595)
    pdf = Canvas(out, pagesize=(w, h))
    pdf.setTitle("Awake India Tech | " + kind.title())
    pdf.setFillColorRGB(.03, .14, .23)
    pdf.rect(0, 0, w, h, fill=1, stroke=0)
    pdf.setStrokeColorRGB(.32, .86, .76)
    pdf.rect(22, 22, w-44, h-44)
    def line(y, value, size=17, bold=False, accent=False):
        font = "Helvetica-Bold" if bold else "Helvetica"
        text = " ".join(str(value).split())
        while size > 9 and pdf.stringWidth(text, font, size) > w-96:
            size -= 1
        pdf.setFont(font, size)
        pdf.setFillColorRGB(*((.45, .93, .81) if accent else (1, 1, 1)))
        for i, part in enumerate(simpleSplit(text, font, size, w-96)[:2]):
            pdf.drawCentredString(w/2, y-i*(size+2), part)
    who = identity(p)
    line(h-75, "A W A K E    I N D I A    T E C H", 14, True, True)
    if kind == "invoice":
        line(445, "Placement invoice  " + p.invoice, 32, True)
        line(390, "Issued on " + str(p.billed))
        line(335, "Bill to  " + who["company"], 24)
        line(270, who["name"] + "  /  " + who["title"])
        line(207, "Joining date  " + str(p.joined))
        line(130, f"Amount due   INR {p.fee:,}", 29, True, True)
        line(65, "Payment is subject to the recorded hiring agreement. This is not a payment receipt.", 12)
    else:
        line(h-153, "Congratulations!" if kind == "poster" else "Certificate of Placement", 36, True)
        line(h*.60, who["name"], 34, True, True)
        line(h*.48, who["title"], 24)
        line(h*.39, who["company"], 25, True)
        line(h*.26, "Joined " + str(p.joined) + "    /    Verified " + str(p.verified), 14)
        url = settings.PUBLIC_URL.rstrip("/") + "/placement-check/" + p.code
        line(66, url, 12)
        pdf.linkURL(url, (40, 54, w-40, 90))
    pdf.showPage()
    pdf.save()
    return out.getvalue()


@router.get("/{aid}/file/{kind}")
def download(aid: int, kind: Literal["offer", "certificate", "poster", "invoice"],
             user: User = Depends(member), db: Session = Depends(get_db)):
    owned(db, user, aid)
    p = db.get(Placement, aid)
    if not p:
        raise HTTPException(404, "Record not found")
    if kind == "offer" and p.sent:
        content = p.letter
    elif kind == "invoice" and user.role != "candidate" and p.invoice:
        content = document(p, kind)
    elif kind in ("certificate", "poster") and user.role == "candidate" and p.verified:
        content = document(p, kind)
    else:
        raise HTTPException(404, "Document unavailable")
    return Response(content, media_type="application/pdf", headers={"Cache-Control": "private, no-store",
                    "Content-Disposition": f'attachment; filename="awake-{kind}-{aid}.pdf"'})


def due(p, day):
    if p.joined:
        if not p.followup and day >= p.joined + timedelta(days=30):
            return f"month-{p.joined}", "How is your new job?", "Please tell us about your salary, work environment and job satisfaction."
    elif p.outcome in ("offered", "accepted", "postponed") and p.planned:
        if day >= p.planned + timedelta(days=2):
            return f"join-{p.planned}", "Have you joined?", "Please confirm joining, a change of date or a withdrawn offer."
    elif p.outcome in ("waiting", "offered") and p.interview:
        iv = p.interview
        if iv.scheduled_at and iv.status in ("confirmed", "completed"):
            age = (day - iv.scheduled_at.date()).days
            if age > 30:
                return
            for n in (30, 15, 7):
                if age >= n:
                    return f"interview-{iv.id}-{n}", "How did your interview go?", "Please tell us if you got an offer, joined or are still waiting."


def checkins(db, day):
    sent = 0
    for p in db.query(Placement).all():
        item = due(p, day)
        if not item or not p.app.candidate.is_active:
            continue
        event, title, message = item
        if db.query(CheckIn).filter_by(application_id=p.id, event=event).first():
            continue
        db.add(CheckIn(application_id=p.id, event=event))
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            continue
        student_message(db, p, title, message)
        db.commit()
        sent += 1
    return sent


async def reminder_loop():
    def run():
        with SessionLocal() as db:
            checkins(db, today())
    while True:
        try:
            await asyncio.to_thread(run)
        except Exception:
            log.exception("Placement follow-up failed")
        await asyncio.sleep(900)
