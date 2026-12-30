import os
import re
import uuid
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import ai
from app.core import get_db, require_role, settings
from app.insights import REASONS, rejection_feedback
from app.models import (ResumeShare, can_share_resume, TalentLibrary, STATUSES, Interview, Application, ApplicationStatusHistory, CandidateProfile, CandidateSkill, Company, Job, Resume, Skill, User)
from app.routers.jobs import public_jobs
from app.services import (photo_url, audit, fan_out_job_alerts, get_profile, job_dict, jskills, notify, pskills, refresh_job_embedding, set_job_skills, set_status)

router = APIRouter(prefix="/api/recruiter", tags=["recruiter"])
rec = require_role("recruiter")


def my_company(db: Session, user: User) -> Company:
    c = db.query(Company).filter(Company.owner_id == user.id).first()
    if not c:
        c = Company(owner_id=user.id, name=f"{user.name}'s Company")
        db.add(c)
        db.flush()
    return c


def my_job(db: Session, user: User, job_id: int) -> Job:
    j = db.get(Job, job_id)
    if not j or j.company.owner_id != user.id:
        raise HTTPException(404, "Job not found")
    return j


class CompanyIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    website: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=3000)
    location: str = Field(default="", max_length=100)
    industry: str = Field(default="", max_length=100)
    size: str = Field(default="", max_length=50)


@router.get("/company")
def get_company(user: User = Depends(rec), db: Session = Depends(get_db)):
    c = my_company(db, user)
    db.commit()
    return {"id": c.id, "name": c.name, "website": c.website, "description": c.description, "location": c.location,
            "industry": c.industry, "size": c.size, "status": c.status, "verified": bool(c.verified), "blind_mode": bool(c.blind_mode)}


class BlindIn(BaseModel):
    enabled: bool


@router.put("/company/blind")
def set_blind(body: BlindIn, user: User = Depends(rec), db: Session = Depends(get_db)):
    """Blind screening: hide name, photo, email, college and resume file until the applicant is shortlisted."""
    c = my_company(db, user)
    c.blind_mode = body.enabled
    audit(db, user, "company.blind_mode", "company", c.id, {"enabled": body.enabled})
    db.commit()
    return {"blind_mode": c.blind_mode}


@router.put("/company")
def update_company(body: CompanyIn, user: User = Depends(rec), db: Session = Depends(get_db)):
    c = my_company(db, user)
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    db.commit()
    return get_company(user, db)


class JdSections(BaseModel):
    """Structured job description shown to candidates as its own section."""
    about: str = Field(default="", max_length=2000)
    responsibilities: List[str] = Field(default_factory=list, max_length=20)
    requirements: List[str] = Field(default_factory=list, max_length=20)
    nice_to_have: List[str] = Field(default_factory=list, max_length=15)
    education: str = Field(default="", max_length=300)
    process: List[str] = Field(default_factory=list, max_length=8)


JD_LISTS = ("responsibilities", "requirements", "nice_to_have", "process")


JD_FILE_RE = re.compile(r"^jd_(\d+)_[0-9a-f]{32}\.(pdf|docx)$")


def jd_dir() -> str:
    return os.path.join(settings.UPLOAD_DIR, "jd")


def own_jd_file(user_id: int, file_id: str) -> bool:
    """Only the recruiter who uploaded a JD file can attach it to a job."""
    m = JD_FILE_RE.match(file_id or "")
    return bool(m) and int(m.group(1)) == user_id and os.path.exists(os.path.join(jd_dir(), file_id))


def clean_jd(jd: Optional[JdSections]) -> Optional[dict]:
    """Trim the sections, drop blank points and return None when nothing was filled in."""
    if not jd:
        return None
    d = {"about": jd.about.strip(), "education": jd.education.strip()[:300]}
    for k in JD_LISTS:
        d[k] = [x.strip().lstrip("-•* ").strip()[:300] for x in getattr(jd, k) if x.strip().lstrip("-•* ").strip()]
    return d if any(d.values()) else None


class JobIn(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    description: str = Field(default="", max_length=10000)  # extra details; may be empty when the JD sections are filled
    jd: Optional[JdSections] = None
    jd_file_id: Optional[str] = Field(default=None, max_length=80)  # from /parse-jd; "" removes the file, None keeps it
    jd_file_name: Optional[str] = Field(default=None, max_length=200)
    location: str = Field(default="", max_length=100)
    work_mode: str = Field(default="Onsite", pattern="^(Onsite|Remote|Hybrid)$")
    job_type: str = Field(default="Full-time", max_length=30)
    salary_min: Optional[float] = Field(default=None, ge=0, le=1000)
    salary_max: Optional[float] = Field(default=None, ge=0, le=1000)
    exp_min: float = Field(default=0, ge=0, le=50)
    exp_max: float = Field(default=0, ge=0, le=50)
    skills: List[str] = Field(default_factory=list, max_length=40)
    expires_in_days: Optional[int] = Field(default=30, ge=1, le=180)
    # hiring details, pay and benefits
    job_types: List[str] = Field(default_factory=list, max_length=8)
    hiring_timeline: Optional[str] = None
    openings: int = Field(default=1, ge=1, le=500)
    benefits: List[str] = Field(default_factory=list, max_length=20)
    pay_mode: Optional[str] = Field(default=None, pattern="^(range|starting|maximum|exact)$")
    pay_rate: Optional[str] = Field(default=None, pattern="^(hour|day|week|month|year)$")
    pay_min_amount: Optional[float] = Field(default=None, gt=0, le=1000000000)
    pay_max_amount: Optional[float] = Field(default=None, gt=0, le=1000000000)


JOB_TYPES = ["Full-time", "Part-time", "Permanent", "Contractual / Temporary", "Freelance", "Volunteer", "Fresher", "Internship", "Contract"]
TIMELINES = ["1 to 3 days", "3 to 7 days", "1 to 2 weeks", "2 to 4 weeks", "More than 4 weeks"]
PER_YEAR = {"hour": 2080, "day": 260, "week": 52, "month": 12, "year": 1}


def apply_job_in(db: Session, job: Job, b: JobIn):
    jd = clean_jd(b.jd)
    if jd and (len(jd["about"]) < 20 or not jd["responsibilities"] or not jd["requirements"]):
        raise HTTPException(422, "Job description: write About the role (20+ characters) and add at least one responsibility and one requirement")
    if len(b.description.strip()) < 20 and not jd:
        raise HTTPException(422, "Add a job description (at least 20 characters)")
    if len(b.description.strip()) < 20:
        b.description = ai.jd_as_text(jd)  # keeps search, matching and the scam check working from one text field
    job.jd = jd
    if b.jd_file_id == "":
        job.jd_file = job.jd_file_name = None
    elif b.jd_file_id and b.jd_file_id != job.jd_file:
        if not own_jd_file(job.company.owner_id, b.jd_file_id):
            raise HTTPException(400, "The JD file was not found. Please upload it again.")
        job.jd_file, job.jd_file_name = b.jd_file_id, (b.jd_file_name or b.jd_file_id)[:200]
    if any(x not in JOB_TYPES for x in b.job_types):
        raise HTTPException(422, "Unknown job type")
    if b.hiring_timeline and b.hiring_timeline not in TIMELINES:
        raise HTTPException(422, "Unknown recruitment timeline")
    if b.pay_mode and b.pay_rate:  # convert the pay as entered into yearly lakhs (LPA) for search and ranking
        lo, hi = b.pay_min_amount, b.pay_max_amount
        if b.pay_mode == "range" and (lo is None or hi is None):
            raise HTTPException(422, "Enter both the minimum and maximum pay")
        if b.pay_mode in ("starting", "exact") and lo is None:
            raise HTTPException(422, "Enter the pay amount")
        if b.pay_mode == "maximum" and hi is None:
            raise HTTPException(422, "Enter the maximum pay")
        lo = lo if lo is not None else hi
        hi = hi if (b.pay_mode in ("range", "maximum") and hi is not None) else lo
        if lo > hi:
            raise HTTPException(400, "Minimum pay cannot exceed maximum pay")
        b.salary_min, b.salary_max = round(lo * PER_YEAR[b.pay_rate] / 100000, 2), round(hi * PER_YEAR[b.pay_rate] / 100000, 2)
        if b.salary_max > 1000:
            raise HTTPException(422, "That pay looks too high. Check the amount and the pay period.")
    job.job_types, job.hiring_timeline, job.openings = b.job_types, b.hiring_timeline, b.openings
    job.benefits = [x.strip()[:40] for x in b.benefits if x.strip()]
    job.pay_mode, job.pay_rate, job.pay_min_amount, job.pay_max_amount = b.pay_mode, b.pay_rate, b.pay_min_amount, b.pay_max_amount
    if b.job_types:
        b.job_type = "Full-time" if "Full-time" in b.job_types else b.job_types[0]
    if b.salary_min is not None and b.salary_max is not None and b.salary_min > b.salary_max:
        raise HTTPException(400, "Minimum salary cannot exceed maximum salary")
    if b.exp_max and b.exp_min > b.exp_max:
        raise HTTPException(400, "Minimum experience cannot exceed maximum")
    for k in ("title", "description", "location", "work_mode", "job_type", "salary_min", "salary_max", "exp_min", "exp_max"):
        setattr(job, k, getattr(b, k))
    set_job_skills(db, job, b.skills)
    db.flush()
    db.refresh(job)
    refresh_job_embedding(job)


@router.get("/jobs")
def my_jobs(user: User = Depends(rec), db: Session = Depends(get_db)):
    c = my_company(db, user)
    now = datetime.utcnow()
    out = []
    for j in db.query(Job).filter(Job.company_id == c.id, Job.status != "removed").order_by(Job.id.desc()).all():
        if j.status == "published" and j.expires_at and j.expires_at < now:
            j.status = "expired"
        counts = dict(db.query(Application.status, func.count()).filter(Application.job_id == j.id).group_by(Application.status).all())
        d = job_dict(j, full=False)
        d.update({"views": j.views, "applications": sum(counts.values()), "pipeline": counts, "spam_reasons": j.spam_reasons if j.flagged else []})
        out.append(d)
    db.commit()
    return out


@router.post("/jobs")
def create_job(body: JobIn, user: User = Depends(rec), db: Session = Depends(get_db)):
    c = my_company(db, user)
    j = Job(company_id=c.id, title=body.title, description=body.description, status="draft")
    db.add(j)
    db.flush()
    apply_job_in(db, j, body)
    j.expires_at = datetime.utcnow() + timedelta(days=body.expires_in_days or 30)
    db.commit()
    return job_dict(j)


@router.get("/jobs/{job_id}")
def get_job(job_id: int, user: User = Depends(rec), db: Session = Depends(get_db)):
    j = my_job(db, user, job_id)
    return {**job_dict(j), "hiring_timeline": j.hiring_timeline, "sponsor_until": j.sponsor_until, "sponsor_days": j.sponsor_days}


@router.put("/jobs/{job_id}")
def update_job(job_id: int, body: JobIn, user: User = Depends(rec), db: Session = Depends(get_db)):
    j = my_job(db, user, job_id)
    apply_job_in(db, j, body)
    if j.status == "published":  # re-check edits on live jobs
        _screen(j)
    db.commit()
    return job_dict(j)


def _screen(j: Job):
    r = ai.spam_check(j.title, ai.full_description(j), j.company.website, j.salary_max)
    j.spam_score, j.spam_reasons, j.flagged = r["score"], r["reasons"], r["flagged"]
    return r


@router.post("/jobs/{job_id}/publish")
def publish(job_id: int, days: int = Query(30, ge=1, le=180), user: User = Depends(rec), db: Session = Depends(get_db)):
    j = my_job(db, user, job_id)
    if j.company.status == "rejected":
        raise HTTPException(403, "Your company has been blocked by the portal team, so jobs cannot be published")
    if j.salary_min is None or j.salary_max is None or not (j.salary_max > 0):
        raise HTTPException(422, "Salary range is required. Candidates trust jobs that show pay (enter minimum and maximum in LPA).")
    r = _screen(j)
    if r["flagged"]:
        j.status = "draft"
        audit(db, user, "job.blocked_spam", "job", j.id, {"score": r["score"], "reasons": r["reasons"]})
        db.commit()
        raise HTTPException(422, "This posting looks like spam and was held for admin review: " + "; ".join(r["reasons"][:3]))
    j.status = "published"
    j.posted_at = datetime.utcnow()
    j.expires_at = j.posted_at + timedelta(days=days)
    fan_out_job_alerts(db, j)
    db.commit()
    return job_dict(j)


@router.post("/jobs/{job_id}/close")
def close(job_id: int, user: User = Depends(rec), db: Session = Depends(get_db)):
    j = my_job(db, user, job_id)
    j.status = "closed"
    db.commit()
    return {"status": j.status}


@router.post("/jobs/{job_id}/duplicate")
def duplicate(job_id: int, user: User = Depends(rec), db: Session = Depends(get_db)):
    src = my_job(db, user, job_id)
    j = Job(company_id=src.company_id, title=src.title + " (copy)", description=src.description, jd=src.jd, jd_file=src.jd_file, jd_file_name=src.jd_file_name, location=src.location, work_mode=src.work_mode,
            job_type=src.job_type, salary_min=src.salary_min, salary_max=src.salary_max, exp_min=src.exp_min, exp_max=src.exp_max, status="draft")
    db.add(j)
    db.flush()
    set_job_skills(db, j, jskills(src))
    db.flush()
    db.refresh(j)
    refresh_job_embedding(j)
    db.commit()
    return job_dict(j)


@router.delete("/jobs/{job_id}")
def delete_job(job_id: int, user: User = Depends(rec), db: Session = Depends(get_db)):
    j = my_job(db, user, job_id)
    if db.query(Application).filter(Application.job_id == j.id).count():
        j.status = "closed"  # keep history for candidates
    else:
        db.delete(j)
    db.commit()
    return {"ok": True}


class JdIn(BaseModel):
    title: str = Field(min_length=2, max_length=150)
    skills: List[str] = []
    level: str = ""
    location: str = ""
    work_mode: str = "Onsite"


@router.post("/generate-jd")
def generate(body: JdIn, user: User = Depends(rec), db: Session = Depends(get_db)):
    c = my_company(db, user)
    return ai.generate_jd(body.title, body.skills, body.level, c.name, body.location, body.work_mode)


@router.post("/parse-jd")
async def parse_jd_file(file: UploadFile = File(...), user: User = Depends(rec), db: Session = Depends(get_db)):
    """Read a JD file (PDF or DOCX), keep it so it can be attached to the job, and return the JD sections to fill the job form."""
    my_company(db, user)
    data = await file.read(settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    try:
        ext = ai.check_upload(file.filename or "", data)
        text = ai.extract_text(ext, data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception:
        raise HTTPException(400, "Could not read this file. Try another PDF or DOCX.")
    if len(text.strip()) < 40:
        raise HTTPException(400, "No readable text found in this file. Scanned (photo) PDFs cannot be read: upload a text PDF or a Word file.")
    os.makedirs(jd_dir(), exist_ok=True)
    file_id = f"jd_{user.id}_{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(jd_dir(), file_id), "wb") as fh:
        fh.write(data)
    return {**ai.parse_jd(text), "filename": os.path.basename(file.filename or "")[:200], "file_id": file_id}


# ---------- pipeline ----------
def is_masked(a: Application) -> bool:
    """Blind mode hides identity until the recruiter shortlists the applicant."""
    return bool(a.job.company.blind_mode) and a.status in ("Applied", "Viewed")


def interview_brief(db: Session, a: Application):
    iv = db.query(Interview).filter(Interview.application_id == a.id, Interview.status != "cancelled").order_by(Interview.id.desc()).first()
    if not iv:
        return None
    return {"id": iv.id, "status": iv.status, "scheduled_at": iv.scheduled_at, "slots": iv.slots, "mode": iv.mode, "candidate_message": iv.candidate_message}


def app_card(db: Session, a: Application) -> dict:
    p = db.query(CandidateProfile).filter(CandidateProfile.user_id == a.candidate_id).first()
    masked = is_masked(a)
    ref = db.get(User, a.referred_by) if a.referred_by else None
    return {"id": a.id, "status": a.status, "candidate_id": a.candidate_id, "masked": masked,
            "name": f"Candidate #{a.id}" if masked else a.candidate.name, "email": "" if masked else a.candidate.email,
            "headline": p.headline if p else "", "location": p.location if p else "", "experience_years": p.experience_years if p else 0,
            "skills": pskills(p) if p else [], "match_score": a.match_score, "match_reason": a.match_reason, "cover_note": a.cover_note,
            "resume_id": None if masked else a.resume_id, "has_resume": bool(a.resume_id), "applied_at": a.created_at,
            "photo_url": "" if masked or (p and p.hide_photo) else photo_url(p),
            "verified": bool(p and p.github_verified), "verified_skills": (p.verified_skills or []) if p and p.github_verified else [],
            "github_score": p.github_score if p and p.github_verified else None, "projects": (p.projects or [])[:3] if p else [],
            "referred_by": ref.name if ref else None, "reject_reason": a.reject_reason, "feedback": a.feedback, "interview": interview_brief(db, a)}


@router.get("/jobs/{job_id}/applications")
def pipeline(job_id: int, user: User = Depends(rec), db: Session = Depends(get_db)):
    j = my_job(db, user, job_id)
    apps = db.query(Application).filter(Application.job_id == j.id).order_by(Application.match_score.desc()).all()
    cols = {s: [] for s in STATUSES}
    for a in apps:
        cols[a.status].append(app_card(db, a))
    return {"job": job_dict(j, full=False), "columns": cols, "statuses": STATUSES}


class StatusIn(BaseModel):
    status: str
    reason: Optional[str] = None  # required when rejecting: skills | experience | position_filled | other


@router.patch("/applications/{app_id}")
def change_status(app_id: int, body: StatusIn, user: User = Depends(rec), db: Session = Depends(get_db)):
    a = db.get(Application, app_id)
    if not a or a.job.company.owner_id != user.id:
        raise HTTPException(404, "Application not found")
    if body.status not in STATUSES:
        raise HTTPException(400, "Invalid status")
    if body.status == "Rejected" and body.reason not in REASONS:
        raise HTTPException(400, "Choose a reason for rejection: " + ", ".join(REASONS))
    old = a.status
    from app.routers.placements import track, Placement
    placement = db.get(Placement, a.id)
    if placement and (placement.sent or placement.joined) and body.status != old:
        raise HTTPException(409, "Use the placement record to manage this offer or joining.")
    if body.status == "Offer":
        placement = track(db, a)
        placement.employer_offer = True
    set_status(db, a, body.status, user)
    if old != body.status:
        msg = f"Your application at {a.job.company.name} moved to {body.status}."
        if body.status == "Rejected":
            cp = db.query(CandidateProfile).filter(CandidateProfile.user_id == a.candidate_id).first()
            m = ai.match(cp, pskills(cp), a.job, jskills(a.job)) if cp else {"missing": []}
            similar = [x.title for x in public_jobs(db).filter(Job.id != a.job_id).order_by(Job.posted_at.desc(), Job.id.desc()).limit(30).all() if cp and ai.match(cp, pskills(cp), x, jskills(x))["score"] >= 45][:2]
            a.reject_reason = body.reason
            a.feedback = rejection_feedback(body.reason, m, a.job, cp, similar) if cp else None
            msg += f" Reason: {REASONS[body.reason]}." + (f" Tip: {a.feedback}" if a.feedback else "")
        if body.status == "Offer":
            from app.routers.placements import student_message
            student_message(db, placement,
                            "Offer update", "The recruiter marked your application as offered. Please confirm your status.")
        else:
            notify(db, a.candidate_id, f"{a.job.title}: {body.status}", msg, "/applications", "status", email=True)
    db.commit()
    return app_card(db, a)


@router.get("/applications/{app_id}/resume")
def view_resume(app_id: int, user: User = Depends(rec), db: Session = Depends(get_db)):
    from fastapi.responses import FileResponse

    a = db.get(Application, app_id)
    if not a or a.job.company.owner_id != user.id or not a.resume_id:
        raise HTTPException(404, "Resume not found")
    if is_masked(a):
        raise HTTPException(403, "Blind screening is on. The resume shows the candidate's identity, so it opens after you shortlist.")
    r = db.get(Resume, a.resume_id)
    if a.status == "Applied":
        set_status(db, a, "Viewed", user)
        notify(db, a.candidate_id, f"{a.job.title}: Viewed", "A recruiter viewed your application.", "/applications", "status")
        db.commit()
    return FileResponse(r.path, filename=r.filename)


@router.get("/jobs/{job_id}/shortlist")
def shortlist(job_id: int, user: User = Depends(rec), db: Session = Depends(get_db)):
    """AI-ranked applicants for this job with strengths and gaps."""
    j = my_job(db, user, job_id)
    jsk = jskills(j)
    out = []
    for a in db.query(Application).filter(Application.job_id == j.id).all():
        p = db.query(CandidateProfile).filter(CandidateProfile.user_id == a.candidate_id).first()
        if not p:
            continue
        m = ai.match(p, pskills(p), j, jsk)
        a.match_score, a.match_reason = m["score"], m["reason"]
        card = app_card(db, a)
        card.update({"match_score": m["score"], "strengths": m["matched"], "gaps": m["missing"], "summary": m["reason"]})
        out.append(card)
    db.commit()
    out.sort(key=lambda c: -c["match_score"])
    for i, c in enumerate(out):
        c["rank"] = i + 1
        c["recommendation"] = "Strong fit" if c["match_score"] >= 70 else "Possible fit" if c["match_score"] >= 45 else "Weak fit"
    return out


def talent_category(profile, skills):
    from app.assessment_fit import subject_hits
    subjects = set(subject_hits(profile.headline or "", sorted(skills)))
    business = {"sales", "digital-marketing", "accounting", "customer-support", "hr"}
    if subjects - business - {"excel-office", "communication", "aptitude"}:
        return "tech"
    if subjects & business:
        return "non_tech"
    return "other"


def shared_file(db, profile, company):
    if not can_share_resume(profile, company):
        return None
    share = db.get(ResumeShare, (profile.user_id, company.id))
    r = db.get(Resume, share.resume_id) if share else None
    return r if r and r.user_id == profile.user_id and os.path.isfile(r.path) else None


@router.get("/candidates/{candidate_id}/resume")
def shared_resume(candidate_id: int, user: User = Depends(rec), db: Session = Depends(get_db)):
    from fastapi.responses import FileResponse
    profile = db.query(CandidateProfile).filter_by(user_id=candidate_id).first()
    r = shared_file(db, profile, my_company(db, user))
    if not r:
        raise HTTPException(404, "Resume is not shared with your company")
    return FileResponse(r.path, filename=r.filename, headers={"Cache-Control": "private, no-store"})


def talent_details(db, profile, company):
    if company.blind_mode:
        return {}
    # Sharing a document does not separately release private contact fields.
    shared = shared_file(db, profile, company)
    application = (db.query(Application).join(Job).filter(Job.company_id == company.id,
                   Application.candidate_id == profile.user_id, Application.status != "Withdrawn")
                   .order_by(Application.id.desc()).first())
    return {"summary": profile.summary, "experience": profile.experience or [],
            "education": profile.education or [], "projects": profile.projects or [],
            "phone": profile.user.phone if application else "",
            "email": profile.user.email if application else "",
            "shared_resume": shared.filename if shared else None,
            "resume_application": application.id if application and application.resume_id else None}


class LibraryIn(BaseModel):
    shortlist: List[int] = Field(max_length=2000)
    searches: List[dict[str, str]] = Field(max_length=100)


@router.get("/talent-library")
def library(user: User = Depends(rec), db: Session = Depends(get_db)):
    row = db.get(TalentLibrary, user.id)
    return {"shortlist": row.shortlist, "searches": row.searches} if row else {"shortlist": [], "searches": []}


@router.put("/talent-library")
def save_library(body: LibraryIn, user: User = Depends(rec), db: Session = Depends(get_db)):
    fields = {"q","role","skills","location","category","min_exp","max_exp","min_salary","max_salary","job_id"}
    if any(k not in fields or len(v) > 300 for s in body.searches for k,v in s.items()):
        raise HTTPException(422, "Invalid search filters")
    row = db.get(TalentLibrary, user.id) or TalentLibrary(recruiter_id=user.id)
    row.shortlist = list(dict.fromkeys(body.shortlist))
    row.searches = body.searches
    db.add(row)
    db.commit()
    return library(user, db)


@router.get("/candidates")
def search_candidates(shortlisted: bool = False, sort: str = Query("match", pattern="^(match|experience|name|recent)$"),
                      category: str = Query("", pattern="^(|tech|non_tech|other)$"), role: str = "",
                      min_salary: Optional[float] = Query(None, ge=0), max_salary: Optional[float] = Query(None, ge=0),
                      q: str = "", skills: str = "", location: str = "", min_exp: Optional[float] = None, max_exp: Optional[float] = None,
                      job_id: Optional[int] = None, page: int = Query(1, ge=1), user: User = Depends(rec), db: Session = Depends(get_db)):
    """Candidate search. Only profiles with visibility on are returned. Sorted by AI match when job_id is given, else by relevance."""
    comp = my_company(db, user)
    cname = (comp.name or "").strip().lower()
    blind = bool(comp.blind_mode)
    qs = db.query(CandidateProfile).join(User).filter(CandidateProfile.visible.is_(True), User.is_active.is_(True))
    if shortlisted:
        qs = qs.filter(CandidateProfile.user_id.in_(library(user, db)["shortlist"]))
    if min_salary is not None:
        qs = qs.filter(CandidateProfile.expected_ctc >= min_salary)
    if max_salary is not None:
        qs = qs.filter(CandidateProfile.expected_ctc <= max_salary)
    if (min_salary is not None and max_salary is not None and min_salary > max_salary) or (
            min_exp is not None and max_exp is not None and min_exp > max_exp):
        raise HTTPException(422, "Minimum must not exceed maximum.")
    if location:
        qs = qs.filter(func.lower(CandidateProfile.location).like(f"%{location.lower()}%"))
    if min_exp is not None:
        qs = qs.filter(CandidateProfile.experience_years >= min_exp)
    if max_exp is not None:
        qs = qs.filter(CandidateProfile.experience_years <= max_exp)
    want = [ai.norm_skill(s) for s in skills.split(",") if s.strip()]
    job = my_job(db, user, job_id) if job_id else None
    jsk = jskills(job) if job else []
    results = []
    profiles = {}
    locations = set()
    for p in qs.order_by(CandidateProfile.user_id).yield_per(200):
        have = set(pskills(p))
        if cname and (cname in [b.strip().lower() for b in (p.blocked_companies or [])] or cname == (p.current_employer or "").strip().lower()):
            continue  # candidate hid their profile from this company (or their current employer)
        if category and talent_category(p, have) != category:
            continue
        titles = [p.headline or "", *(p.pref_job_titles or [])]
        if role and not any(term.strip().lower() in " ".join(titles).lower() for term in role.split(",") if term.strip()):
            continue
        profiles[p.user_id] = p
        if p.location:
            locations.add(p.location)
        if want and not set(want) <= have:
            continue
        if q:
            hay = f"{p.headline} {p.summary} {p.user.name if not blind else ''}".lower()
            if not all(w in hay or w in have for w in q.lower().split()):
                continue
        if job:
            m = ai.match(p, list(have), job, jsk)
            score, why = m["score"], m["reason"]
        else:
            query_emb = ai.embed(f"{q} {' '.join(want)}")
            score, why = round(max(0, ai.cosine(query_emb, p.embedding or [])) * 100, 1) if (q or want) else 0, ""
        results.append({"id": p.user_id, "name": f"Candidate #{p.user_id}" if blind else p.user.name, "masked": blind, "headline": p.headline, "location": p.location,
                        "experience_years": p.experience_years, "expected_ctc": p.expected_ctc, "photo_url": "" if blind or p.hide_photo else photo_url(p),
                        "skills": sorted(have), "score": score, "reason": why, "verified": bool(p.github_verified),
                        "verified_skills": (p.verified_skills or []) if p.github_verified else [], "github_score": p.github_score if p.github_verified else None,
                        "projects": [{"title": x.get("title","")} for x in (p.projects or [])[:2]], "open_to_messages": p.allow_messages is not False})
    order = {"match": lambda r: -r["score"], "experience": lambda r: -(r["experience_years"] or 0),
             "name": lambda r: r["name"].casefold(), "recent": lambda r: -r["id"]}
    results.sort(key=order[sort])
    per = 20
    items = results[(page - 1) * per: page * per]
    for item in items:
        item.update(talent_details(db, profiles[item["id"]], comp))
    return {"items": items, "locations": sorted(locations), "total": len(results), "page": page, "pages": max(1, -(-len(results) // per))}


@router.get("/analytics")
def analytics(user: User = Depends(rec), db: Session = Depends(get_db)):
    c = my_company(db, user)
    jobs = db.query(Job).filter(Job.company_id == c.id, Job.status != "removed").all()
    ids = [j.id for j in jobs]
    apps = db.query(Application).filter(Application.job_id.in_(ids)).all() if ids else []
    views = sum(j.views for j in jobs)
    stage = {s: 0 for s in STATUSES}
    for a in apps:
        stage[a.status] += 1
    reached = {s: 0 for s in STATUSES}  # applications that ever reached a stage
    for a in apps:
        hist = {h.to_status for h in db.query(ApplicationStatusHistory).filter(ApplicationStatusHistory.application_id == a.id)}
        for s in hist:
            reached[s] += 1
    hires, days = [], []
    for a in apps:
        if a.status == "Offer":
            days.append((a.updated_at - a.created_at).total_seconds() / 86400)
    funnel = [{"stage": s, "count": reached[s], "conversion": round(100 * reached[s] / len(apps), 1) if apps else 0} for s in STATUSES if s != "Rejected"]
    per_job = [{"id": j.id, "title": j.title, "views": j.views, "applications": sum(1 for a in apps if a.job_id == j.id),
                "conversion": round(100 * sum(1 for a in apps if a.job_id == j.id) / j.views, 1) if j.views else 0} for j in jobs]
    return {"totals": {"jobs": len(jobs), "published": sum(j.status == "published" for j in jobs), "views": views, "applications": len(apps),
                       "offers": stage["Offer"], "view_to_apply": round(100 * len(apps) / views, 1) if views else 0},
            "funnel": funnel, "current_stage": stage, "avg_time_to_offer_days": round(sum(days) / len(days), 1) if days else None, "per_job": per_job}
