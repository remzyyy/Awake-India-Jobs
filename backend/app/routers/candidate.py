import logging
import os
import re
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import ai, career
from app.core import get_db, require_role, settings
from app.models import (ResumeShare, Company, can_share_resume, CompanyReview, JobDismissal, Application, ApplicationDraft, MockInterview, ApplicationStatusHistory, CandidateProfile, JobAlert, Message, Notification, Resume,
                        SavedJob, User)
from app.services import (normalize_phone, photo_url, completeness, get_profile, job_dict, jskills, pskills, refresh_profile_embedding, set_profile_skills)

router = APIRouter(prefix="/api/candidate", tags=["candidate"])
cand = require_role("candidate")


class ProfileIn(BaseModel):
    name: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=20)
    headline: Optional[str] = Field(default=None, max_length=150)
    summary: Optional[str] = Field(default=None, max_length=2000)
    location: Optional[str] = Field(default=None, max_length=100)
    experience_years: Optional[float] = Field(default=None, ge=0, le=60)
    current_ctc: Optional[float] = Field(default=None, ge=0, le=1000)
    expected_ctc: Optional[float] = Field(default=None, ge=0, le=1000)
    work_mode_pref: Optional[str] = None
    visible: Optional[bool] = None
    skills: Optional[List[str]] = None
    education: Optional[List[dict]] = None
    experience: Optional[List[dict]] = None
    college: Optional[str] = Field(default=None, max_length=150)
    current_employer: Optional[str] = Field(default=None, max_length=150)
    open_to_refer: Optional[bool] = None
    portfolio_url: Optional[str] = Field(default=None, max_length=300)
    projects: Optional[List[dict]] = Field(default=None, max_length=10)
    blocked_companies: Optional[List[str]] = Field(default=None, max_length=30)
    hide_photo: Optional[bool] = None
    allow_messages: Optional[bool] = None
    whatsapp_opt_in: Optional[bool] = None
    pref_job_titles: Optional[List[str]] = Field(default=None, max_length=10)
    pref_min_pay: Optional[float] = Field(default=None, ge=0, le=1000)
    pref_pay_amount: Optional[float] = Field(default=None, ge=0, le=100000000)
    pref_pay_period: Optional[str] = Field(default=None, pattern="^(hour|day|week|month|year)$")
    pref_locations: Optional[List[str]] = Field(default=None, max_length=10)
    pref_work_modes: Optional[List[str]] = None
    pref_job_types: Optional[List[str]] = None
    pref_schedule: Optional[List[str]] = None


def profile_out(db: Session, user: User, p: CandidateProfile) -> dict:
    has_resume = db.query(Resume).filter(Resume.user_id == user.id).count() > 0
    return {
        "name": user.name, "email": user.email, "phone": user.phone, "photo_url": photo_url(p), "headline": p.headline, "summary": p.summary,
        "location": p.location, "experience_years": p.experience_years, "current_ctc": p.current_ctc,
        "expected_ctc": p.expected_ctc, "work_mode_pref": p.work_mode_pref, "visible": p.visible,
        "skills": pskills(p), "education": p.education or [], "experience": p.experience or [],
        "college": p.college or "", "current_employer": p.current_employer or "", "open_to_refer": bool(p.open_to_refer), "portfolio_url": p.portfolio_url or "",
        "projects": p.projects or [], "github": {"username": p.github_username, "verified": bool(p.github_verified), "score": p.github_score, "breakdown": (p.github_data or {}).get("breakdown"),
        "verified_skills": p.verified_skills or [], "repos": (p.github_data or {}).get("repos")}, "blocked_companies": p.blocked_companies or [], "hide_photo": bool(p.hide_photo),
        "allow_messages": p.allow_messages is not False, "whatsapp_opt_in": bool(p.whatsapp_opt_in),
        "pref_job_titles": p.pref_job_titles or [], "pref_min_pay": p.pref_min_pay, "pref_pay_amount": p.pref_pay_amount, "pref_pay_period": p.pref_pay_period, "pref_locations": p.pref_locations or [],
        "pref_work_modes": p.pref_work_modes or [], "pref_job_types": p.pref_job_types or [], "pref_schedule": p.pref_schedule or [],
        "completeness": completeness(p, user, has_resume),
    }


@router.get("/profile")
def get_profile_route(user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    db.commit()
    return profile_out(db, user, p)


@router.put("/profile")
def update_profile(body: ProfileIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        user.name = data.pop("name").strip()
    data.pop("name", None)
    if "phone" in data:
        user.phone = data.pop("phone") or ""
    skills = data.pop("skills", None)
    if data.get("whatsapp_opt_in") and not normalize_phone(user.phone):
        raise HTTPException(422, "Add a valid 10-digit mobile number first, then turn on WhatsApp")
    if data.get("portfolio_url") and not re.match(r"^https?://", data["portfolio_url"]):
        raise HTTPException(422, "Portfolio link must start with http:// or https://")
    if data.get("pref_pay_amount") and not data.get("pref_pay_period"):
        raise HTTPException(422, "Choose a pay period")
    if data.get("pref_pay_amount"):  # keep the annualised value in sync with what was entered
        per_year = {"hour": 2080, "day": 260, "week": 52, "month": 12, "year": 1}[data["pref_pay_period"]]
        data["pref_min_pay"] = round(data["pref_pay_amount"] * per_year / 100000, 2)
    for k, v in data.items():
        setattr(p, k, v)
    if skills is not None:
        set_profile_skills(db, p, skills)
    db.flush()
    db.refresh(p)
    refresh_profile_embedding(p)
    db.commit()
    return profile_out(db, user, p)


@router.post("/resume")
async def upload_resume(file: UploadFile = File(...), user: User = Depends(cand), db: Session = Depends(get_db)):
    data = await file.read(settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    try:
        ext = ai.check_upload(file.filename or "", data)
        text = ai.extract_text(ext, data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception:
        raise HTTPException(400, "Could not read this file. Try another PDF or DOCX.")
    if len(text.strip()) < 30:
        raise HTTPException(400, "No readable text found in the file (scanned image PDFs are not supported)")
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    path = os.path.join(settings.UPLOAD_DIR, f"{uuid.uuid4().hex}.{ext}")
    with open(path, "wb") as fh:
        fh.write(data)
    parsed = ai.parse_resume(text)
    r = Resume(user_id=user.id, filename=os.path.basename(file.filename)[:200], path=path, text=text[:50000], parsed=parsed)
    db.add(r)
    db.commit()
    return {"id": r.id, "filename": r.filename, "parsed": parsed, "career": career.inspect_resume(r)}


@router.put("/resumes/{rid}/goal")
def save_goal(rid: int, body: career.Goal, user: User = Depends(cand), db: Session = Depends(get_db)):
    r = db.query(Resume).filter_by(user_id=user.id).order_by(Resume.id.desc()).first()
    if not r or r.id != rid:
        raise HTTPException(409, "Please refresh and use your latest resume.")
    goal = body.model_dump()
    if any(not value.isprintable() for value in goal.values()):
        raise HTTPException(422, "Use single-line text for each field.")
    r.parsed = {**(r.parsed or {}), "assessment_goal": goal}
    db.commit()
    return {"label": career.plan(r)["label"]}


@router.get("/resumes/{rid}/file")
def resume_file(rid: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    from fastapi.responses import FileResponse

    r = db.get(Resume, rid)
    if not r or r.user_id != user.id or not os.path.exists(r.path):
        raise HTTPException(404, "Resume not found")
    return FileResponse(r.path, filename=r.filename)


@router.get("/resumes")
def list_resumes(user: User = Depends(cand), db: Session = Depends(get_db)):
    rows = db.query(Resume).filter(Resume.user_id == user.id).order_by(Resume.id.desc()).all()
    profile = db.query(CandidateProfile).filter_by(user_id=user.id).first()
    shared = {}
    for link, company in db.query(ResumeShare, Company).join(Company, Company.id == ResumeShare.company_id).filter(
            ResumeShare.candidate_id == user.id).all():
        shared.setdefault(link.resume_id, []).append({"id": company.id, "name": company.name})
    return [{"shared_with": shared.get(r.id, []), "career": career.inspect_resume(r, profile) if r is rows[0] else None,
             "id": r.id, "filename": r.filename, "created_at": r.created_at, "skills": (r.parsed or {}).get("skills", [])[:8],
             "words": len((r.text or "").split())} for r in rows]


@router.get("/resume-companies")
def resume_companies(q: str, user: User = Depends(cand), db: Session = Depends(get_db)):
    if len(q.strip()) < 2:
        return []
    rows = db.query(Company).filter(Company.owner_id.isnot(None), Company.status == "approved",
                                    Company.name.icontains(q.strip(), autoescape=True)).limit(10)
    return [{"id": c.id, "name": c.name, "location": c.location} for c in rows]


@router.put("/resumes/{rid}/share/{company_id}")
def share_resume(rid: int, company_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    r = db.get(Resume, rid)
    if not r or r.user_id != user.id or not os.path.isfile(r.path):
        raise HTTPException(404, "Resume file not found")
    profile = db.query(CandidateProfile).filter_by(user_id=user.id).first()
    if not can_share_resume(profile, db.get(Company, company_id)):
        raise HTTPException(403, "Check profile visibility, blocked companies and company screening settings.")
    link = db.get(ResumeShare, (user.id, company_id)) or ResumeShare(candidate_id=user.id, company_id=company_id)
    link.resume_id = rid
    db.add(link)
    db.commit()
    return {"ok": True}


@router.delete("/resumes/{rid}/share/{company_id}")
def unshare_resume(rid: int, company_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    db.query(ResumeShare).filter_by(candidate_id=user.id, company_id=company_id, resume_id=rid).delete()
    db.commit()
    return {"ok": True}


@router.delete("/resumes/{rid}")
def delete_resume(rid: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    r = db.get(Resume, rid)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "Resume not found")
    # Detach references without deleting applications, drafts or interview history.
    path = r.path
    db.query(ResumeShare).filter_by(resume_id=rid).delete()
    for model in (Application, ApplicationDraft, MockInterview):
        db.query(model).filter(model.resume_id == rid).update({model.resume_id: None})
    db.delete(r)
    db.commit()
    # A failed commit must leave the uploaded document intact.
    if path:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass  # A previous failed delete may already have removed the file.
        except OSError:
            logging.getLogger(__name__).exception("Unable to remove stored resume %s", rid)
    return {"ok": True}


@router.post("/resumes/{rid}/autofill")
def autofill(rid: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    """Copy parsed resume data into the profile (only fills what the user confirms by calling this)."""
    r = db.get(Resume, rid)
    if not r or r.user_id != user.id or not r.parsed:
        raise HTTPException(404, "Resume not found")
    d, p = r.parsed, get_profile(db, user)
    if d.get("name") and not user.name:
        user.name = d["name"]
    for k in ("headline", "summary", "location"):
        if d.get(k):
            setattr(p, k, d[k])
    if d.get("experience_years"):
        p.experience_years = float(d["experience_years"])
    if d.get("education"):
        p.education = d["education"][:10]
    if d.get("experience"):
        p.experience = d["experience"][:10]
    merged = list(dict.fromkeys(pskills(p) + [ai.norm_skill(s) for s in d.get("skills", [])]))
    set_profile_skills(db, p, merged)
    db.flush()
    db.refresh(p)
    refresh_profile_embedding(p)
    db.commit()
    return profile_out(db, user, p)


@router.get("/tips")
def tips(user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    r = db.query(Resume).filter(Resume.user_id == user.id).order_by(Resume.id.desc()).first()
    return {"tips": ai.resume_tips(p, pskills(p), r.text if r else "")}


@router.get("/skill-gap")
def skill_gap(user: User = Depends(cand), db: Session = Depends(get_db)):
    """Skills most requested by published jobs that the candidate does not have yet."""
    from collections import Counter

    from app.models import Job

    p = get_profile(db, user)
    mine = set(pskills(p))
    jobs = db.query(Job).filter(Job.status == "published").all()
    if p.headline:
        words = {w for w in p.headline.lower().split() if len(w) > 3}
        rel = [j for j in jobs if words & set(j.title.lower().split())] or jobs
    else:
        rel = jobs
    cnt = Counter(s for j in rel for s in jskills(j) if s not in mine)
    total = max(len(rel), 1)
    return {"gaps": [{"skill": s, "jobs": c, "percent": round(100 * c / total)} for s, c in cnt.most_common(8)], "based_on": len(rel)}


@router.delete("/me")
def delete_my_data(user: User = Depends(cand), db: Session = Depends(get_db)):
    """Privacy: permanently delete the account and all personal data."""
    for r in db.query(Resume).filter(Resume.user_id == user.id).all():
        try:
            os.remove(r.path)
        except OSError:
            pass
        db.delete(r)
    apps = db.query(Application).filter(Application.candidate_id == user.id).all()
    for a in apps:
        db.query(ApplicationStatusHistory).filter(ApplicationStatusHistory.application_id == a.id).delete()
        db.delete(a)
    db.query(SavedJob).filter(SavedJob.user_id == user.id).delete()
    db.query(JobDismissal).filter(JobDismissal.user_id == user.id).delete()
    db.query(CompanyReview).filter(CompanyReview.user_id == user.id).delete()
    db.query(JobAlert).filter(JobAlert.user_id == user.id).delete()
    db.query(Notification).filter(Notification.user_id == user.id).delete()
    from app.models import ConversationPin, Passkey, Payment, ResumeDraft

    db.query(Passkey).filter(Passkey.user_id == user.id).delete()
    db.query(ResumeDraft).filter(ResumeDraft.user_id == user.id).delete()
    # payment records are kept for accounts and tax, but no longer point to the person
    db.query(Payment).filter(Payment.user_id == user.id).update({Payment.user_id: None})
    mine = (Message.sender_id == user.id) | (Message.recipient_id == user.id)
    for (path,) in db.query(Message.attachment_path).filter(mine, Message.attachment_path.isnot(None)):
        try:
            os.remove(path)
        except OSError:
            pass
    db.query(Message).filter(mine).delete()
    db.query(ConversationPin).filter((ConversationPin.user_id == user.id) | (ConversationPin.other_id == user.id)).delete()
    p = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if p:
        if p.photo:
            try:
                os.remove(os.path.join(AVATAR_DIR, p.photo))
            except OSError:
                pass
        db.delete(p)
    db.delete(user)
    db.commit()
    return {"ok": True}


AVATAR_DIR = os.path.join(settings.UPLOAD_DIR, "avatars")
photos = APIRouter(prefix="/api", tags=["photos"])


@router.post("/photo")
async def upload_photo(file: UploadFile = File(...), user: User = Depends(cand), db: Session = Depends(get_db)):
    """Profile photo: JPG/PNG/WEBP up to 3 MB. Re-encoded to a 400x400 JPEG (strips metadata, removes active content)."""
    import io

    from PIL import Image, ImageOps

    data = await file.read(3 * 1024 * 1024 + 1)
    if len(data) > 3 * 1024 * 1024:
        raise HTTPException(400, "Photo is too large (max 3 MB)")
    try:
        img = Image.open(io.BytesIO(data))
        if img.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (400, 400), Image.LANCZOS)
    except Exception:
        raise HTTPException(400, "Please upload a valid JPG, PNG or WEBP image")
    os.makedirs(AVATAR_DIR, exist_ok=True)
    p = get_profile(db, user)
    if p.photo:
        try:
            os.remove(os.path.join(AVATAR_DIR, p.photo))
        except OSError:
            pass
    name = f"{uuid.uuid4().hex}.jpg"
    img.save(os.path.join(AVATAR_DIR, name), "JPEG", quality=88, optimize=True)
    p.photo = name
    db.commit()
    return {"photo_url": photo_url(p)}


@router.delete("/photo")
def delete_photo(user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    if p.photo:
        try:
            os.remove(os.path.join(AVATAR_DIR, p.photo))
        except OSError:
            pass
        p.photo = None
        db.commit()
    return {"photo_url": ""}


@photos.get("/photos/{name}")
def serve_photo(name: str):
    """Public avatar. File names are random, so the URL is not guessable."""
    import re

    from fastapi.responses import FileResponse

    if not re.fullmatch(r"[0-9a-f]{32}\.jpg", name):
        raise HTTPException(404, "Not found")
    path = os.path.join(AVATAR_DIR, name)
    if not os.path.exists(path):
        raise HTTPException(404, "Not found")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
