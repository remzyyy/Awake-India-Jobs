import hashlib
import hmac
import json
import os
import re
import secrets
import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import ai, insights, salary_model
from app.core import current_user, get_db, require_role, settings
from app.models import (Application, CandidateProfile, Interview, Job, JobAlert, Message, Notification, ReferralRequest, Resume, SalaryReport,
                        SavedJob, User)
from app.routers.candidate import profile_out
from app.routers.jobs import do_apply, public_jobs, run_search
from app.services import (get_profile, job_dict, jskills, normalize_phone, notify, photo_url, pskills, refresh_profile_embedding, send_whatsapp,
                          set_profile_skills)

router = APIRouter(prefix="/api", tags=["features"])
cand = require_role("candidate")


# ======================================================================= voice / Hinglish profile
class VoiceIn(BaseModel):
    transcript: str = Field(min_length=10, max_length=4000)


@router.post("/candidate/voice/draft")
def voice_draft(body: VoiceIn, user: User = Depends(cand)):
    """Turn what the candidate said (Hindi, Hinglish or English text from speech recognition) into a draft profile to review."""
    return insights.parse_voice(body.transcript)


class VoiceDraft(BaseModel):
    name: str = Field(default="", max_length=100)
    headline: str = Field(default="", max_length=150)
    summary: str = Field(default="", max_length=2000)
    location: str = Field(default="", max_length=100)
    experience_years: float = Field(default=0, ge=0, le=60)
    skills: List[str] = Field(default_factory=list, max_length=40)
    education: List[dict] = Field(default_factory=list, max_length=10)
    experience: List[dict] = Field(default_factory=list, max_length=10)
    projects: List[dict] = Field(default_factory=list, max_length=10)
    college: str = Field(default="", max_length=150)
    create_resume: bool = True


@router.post("/candidate/voice/apply")
def voice_apply(d: VoiceDraft, user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    if d.name.strip() and not user.name.strip():
        user.name = d.name.strip()
    for k in ("headline", "summary", "location", "college"):
        v = getattr(d, k).strip()
        if v:
            setattr(p, k, v)
    if d.experience_years:
        p.experience_years = d.experience_years
    if d.education:
        p.education = d.education[:10]
    if d.experience:
        p.experience = d.experience[:10]
    if d.projects:
        p.projects = (d.projects + (p.projects or []))[:10]
    set_profile_skills(db, p, list(dict.fromkeys(pskills(p) + [ai.norm_skill(s) for s in d.skills])))
    db.flush()
    db.refresh(p)
    refresh_profile_embedding(p)
    rid = None
    if d.create_resume:
        data = insights.build_resume_docx(user.name, user.email, user.phone, d.model_dump())
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        path = os.path.join(settings.UPLOAD_DIR, f"{uuid.uuid4().hex}.docx")
        with open(path, "wb") as fh:
            fh.write(data)
        text = ai.extract_text("docx", data)
        r = Resume(user_id=user.id, filename=f"{(user.name or 'My').split()[0]}_Resume_AI.docx", path=path, text=text[:50000],
                   parsed={"skills": d.skills, "experience_years": d.experience_years, "source": "voice"})
        db.add(r)
        db.flush()
        rid = r.id
    db.commit()
    return {"profile": profile_out(db, user, p), "resume_id": rid}


# ======================================================================= GitHub verification
@router.post("/candidate/github/start")
def github_start(user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    if not p.github_code:
        p.github_code = "awake-verify-" + secrets.token_hex(4)
        db.commit()
    return {"code": p.github_code, "instructions": "Add this code to your GitHub profile bio (github.com/settings/profile), then press Verify. You can remove it afterwards."}


class GithubIn(BaseModel):
    username: str = Field(min_length=1, max_length=39)


@router.post("/candidate/github/verify")
def github_verify(body: GithubIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    if not p.github_code:
        raise HTTPException(400, "Press Get code first")
    try:
        gh = insights.fetch_github(body.username.strip())
    except ValueError as e:
        raise HTTPException(400, str(e))
    bio = " ".join(str(gh["user"].get(k) or "") for k in ("bio", "name", "blog", "company"))
    if p.github_code not in bio:
        raise HTTPException(400, f"We could not find {p.github_code} in the GitHub bio of {body.username}. Add it, save, and try again.")
    res = insights.score_github(gh["user"], gh["repos"])
    p.github_username, p.github_verified = gh["user"]["login"], True
    p.github_score, p.github_data = res["score"], {"breakdown": res["breakdown"], "repos": res["repos"], "followers": res["followers"], "checked_at": datetime.utcnow().isoformat()}
    p.verified_skills = res["verified_skills"]
    mine = [x for x in (p.projects or []) if not x.get("url", "").startswith("https://github.com/")]
    p.projects = (res["projects"] + mine)[:10]
    set_profile_skills(db, p, list(dict.fromkeys(pskills(p) + res["verified_skills"])))
    db.flush()
    db.refresh(p)
    refresh_profile_embedding(p)
    db.commit()
    return profile_out(db, user, p)


@router.delete("/candidate/github")
def github_disconnect(user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    p.github_username, p.github_verified, p.github_score, p.github_data, p.verified_skills, p.github_code = None, False, None, None, [], None
    p.projects = [x for x in (p.projects or []) if not x.get("url", "").startswith("https://github.com/")]
    db.commit()
    return profile_out(db, user, p)


# ======================================================================= career roadmap
@router.get("/candidate/roadmap")
def roadmap(target: str = Query("", max_length=80), user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    from sqlalchemy import func, or_

    target = target.strip()
    base = public_jobs(db)  # thousands of imported jobs: load only the ones the roadmap needs
    newest = (Job.posted_at.desc(), Job.id.desc())
    if not target:
        if p.pref_job_titles:
            target = p.pref_job_titles[0]
        else:
            pool = base.order_by(*newest).limit(400).all()
            if pool:
                skills = pskills(p)
                target = max(pool, key=lambda j: ai.match(p, skills, j, jskills(j))["score"]).title
            else:
                target = "Software Developer"
    keys = insights.roadmap_keys(target)
    jobs = base.filter(or_(*[func.lower(Job.title).like(f"%{k}%") for k in keys])).all() if keys else []
    if not jobs:
        jobs = base.order_by(*newest).limit(10).all()
    titles = sorted({t for (t,) in public_jobs(db).with_entities(Job.title).distinct()})[:12]
    return insights.build_roadmap(p, pskills(p), target, jobs, jskills, {"suggested_targets": titles})


# ======================================================================= privacy: export my data
@router.get("/candidate/export")
def export_data(user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    apps = db.query(Application).filter(Application.candidate_id == user.id).all()
    data = {
        "exported_at": datetime.utcnow().isoformat(), "account": {"email": user.email, "name": user.name, "phone": user.phone, "created_at": str(user.created_at)},
        "profile": profile_out(db, user, p),
        "resumes": [{"filename": r.filename, "uploaded": str(r.created_at), "text": r.text} for r in db.query(Resume).filter(Resume.user_id == user.id)],
        "applications": [{"job": a.job.title, "company": a.job.company.name, "status": a.status, "applied": str(a.created_at), "match": a.match_score, "feedback": a.feedback} for a in apps],
        "saved_jobs": [s.job.title for s in db.query(SavedJob).filter(SavedJob.user_id == user.id)],
        "job_alerts": [{"keywords": a.keywords, "location": a.location} for a in db.query(JobAlert).filter(JobAlert.user_id == user.id)],
        "messages": [{"from_me": m.sender_id == user.id, "body": m.body, "at": str(m.created_at)} for m in db.query(Message).filter((Message.sender_id == user.id) | (Message.recipient_id == user.id))],
        "salary_reports": [{"title": s.title, "city": s.city, "ctc_lpa": s.ctc_lpa} for s in db.query(SalaryReport).filter(SalaryReport.user_id == user.id)],
    }
    return JSONResponse(data, headers={"Content-Disposition": 'attachment; filename="my-awake-data.json"'})


# ======================================================================= salary benchmark
def _pct(vals, q):
    vals = sorted(vals)
    k = (len(vals) - 1) * q
    f, c = int(k), min(int(k) + 1, len(vals) - 1)
    return round(vals[f] + (vals[c] - vals[f]) * (k - f), 1)


def benchmark(db: Session, title: str, city: str = "", experience: Optional[float] = None) -> dict:
    """Realistic estimate: market model for the role, experience and city, blended with user reports and advertised jobs (see app/salary_model.py)."""
    reports = db.query(SalaryReport).all()
    ads = [(j.title, j.location, j.exp_min, j.salary_min, j.salary_max)
           for j in public_jobs(db).with_entities(Job.title, Job.location, Job.exp_min, Job.salary_min, Job.salary_max).filter(Job.salary_min != None, Job.salary_max != None).all()]  # noqa: E711
    return salary_model.estimate(title, city, experience, reports, ads)


@router.get("/salaries/benchmark")
def salary_benchmark(title: str = Query(min_length=2, max_length=80), city: str = "", experience: Optional[float] = Query(None, ge=0, le=50), db: Session = Depends(get_db)):
    return benchmark(db, title, city.strip(), experience)


@router.get("/jobs/{job_id}/benchmark")
def job_benchmark(job_id: int, db: Session = Depends(get_db)):
    j = db.get(Job, job_id)
    if not j:
        raise HTTPException(404, "Job not found")
    city = (j.location or "").split(",")[0]
    b = benchmark(db, j.title, city, j.exp_min)
    if not b["enough"]:  # fall back to all cities
        b = benchmark(db, j.title, "", j.exp_min)
    return b


class ReportIn(BaseModel):
    title: str = Field(min_length=2, max_length=80)
    city: str = Field(default="", max_length=60)
    experience_years: float = Field(default=0, ge=0, le=50)
    ctc_lpa: float = Field(gt=0.5, le=500)


@router.post("/salaries/report")
def add_report(body: ReportIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    """Anonymous: other users only see aggregates (percentiles), never who reported."""
    r = db.query(SalaryReport).filter(SalaryReport.user_id == user.id, SalaryReport.title == body.title.strip().title()).first()
    if not r:
        r = SalaryReport(user_id=user.id, title=body.title.strip().title())
        db.add(r)
    r.city, r.experience_years, r.ctc_lpa = body.city.strip().title(), body.experience_years, body.ctc_lpa
    db.commit()
    return {"ok": True}


# ======================================================================= alumni referrals
def _college_key(s: str) -> str:
    s = re.sub(r"\b(college|university|institute|of|the|engineering|technology|and|&)\b", " ", (s or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _alumni(db: Session, requester: User, job: Job) -> list:
    mine = _college_key(get_profile(db, requester).college)
    if len(mine) < 2:
        return []
    cname = job.company.name.strip().lower()
    out = []
    for p in db.query(CandidateProfile).filter(CandidateProfile.open_to_refer == True, CandidateProfile.user_id != requester.id).all():  # noqa: E712
        theirs = _college_key(p.college)
        if (p.current_employer or "").strip().lower() == cname and theirs and (theirs == mine or mine in theirs or theirs in mine):
            out.append(p)
    return out


@router.get("/jobs/{job_id}/alumni")
def job_alumni(job_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    j = db.get(Job, job_id)
    if not j:
        raise HTTPException(404, "Job not found")
    mine = get_profile(db, user)
    asked = {r.referrer_id: r.status for r in db.query(ReferralRequest).filter(ReferralRequest.job_id == job_id, ReferralRequest.requester_id == user.id)}
    return {"college": mine.college, "company": j.company.name,
            "alumni": [{"user_id": p.user_id, "name": p.user.name, "headline": p.headline, "photo_url": photo_url(p) if not p.hide_photo else "", "request": asked.get(p.user_id)} for p in _alumni(db, user, j)]}


class ReferralIn(BaseModel):
    job_id: int
    referrer_id: int
    message: str = Field(default="", max_length=1000)


@router.post("/referrals")
def ask_referral(body: ReferralIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    j = db.get(Job, body.job_id)
    if not j or j.status != "published":
        raise HTTPException(404, "Job not found")
    ok = {p.user_id for p in _alumni(db, user, j)}
    if body.referrer_id not in ok:
        raise HTTPException(403, "You can only ask alumni of your college who work at this company and have offered referrals")
    if db.query(ReferralRequest).filter(ReferralRequest.job_id == j.id, ReferralRequest.requester_id == user.id, ReferralRequest.referrer_id == body.referrer_id).first():
        raise HTTPException(409, "You already asked this person")
    if db.query(ReferralRequest).filter(ReferralRequest.requester_id == user.id, ReferralRequest.created_at >= datetime.utcnow().replace(hour=0, minute=0, second=0)).count() >= 5:
        raise HTTPException(429, "You can send up to 5 referral requests a day")
    db.add(ReferralRequest(job_id=j.id, requester_id=user.id, referrer_id=body.referrer_id, message=body.message.strip()))
    notify(db, body.referrer_id, f"{user.name} asked for a referral", f"For {j.title} at {j.company.name}", "/referrals", "referral", email=True)
    db.commit()
    return {"ok": True}


def _ref_out(r: ReferralRequest, me: int) -> dict:
    other = r.referrer if r.requester_id == me else r.requester
    return {"id": r.id, "job": {"id": r.job.id, "title": r.job.title, "company": r.job.company.name}, "message": r.message, "status": r.status,
            "mine": r.requester_id == me, "other": {"id": other.id, "name": other.name}, "at": r.created_at}


@router.get("/referrals")
def my_referrals(user: User = Depends(cand), db: Session = Depends(get_db)):
    rows = db.query(ReferralRequest).filter((ReferralRequest.requester_id == user.id) | (ReferralRequest.referrer_id == user.id)).order_by(ReferralRequest.id.desc()).all()
    return [_ref_out(r, user.id) for r in rows]


class RespondIn(BaseModel):
    accept: bool


@router.post("/referrals/{rid}/respond")
def respond_referral(rid: int, body: RespondIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    r = db.get(ReferralRequest, rid)
    if not r or r.referrer_id != user.id:
        raise HTTPException(404, "Request not found")
    r.status = "accepted" if body.accept else "declined"
    notify(db, r.requester_id, f"Referral {r.status}", f"{user.name} {r.status} your referral request for {r.job.title}." + (" Apply now and the recruiter will see the referral." if body.accept else ""),
           f"/jobs/{r.job_id}", "referral", email=True)
    db.commit()
    return _ref_out(r, user.id)


# ======================================================================= WhatsApp (webhook, simulator)
HELP = "Awake India Jobs on WhatsApp\nJOBS python pune  - search jobs\nAPPLY 12  - apply to job 12\nSTATUS  - your latest applications\nSTOP  - turn off WhatsApp messages"


def wa_handle(db: Session, user: User, text: str) -> str:
    t = (text or "").strip()
    cmd = t.split(" ", 1)[0].upper() if t else ""
    arg = t.split(" ", 1)[1].strip() if " " in t else ""
    if cmd == "JOBS" or (cmd and cmd not in ("APPLY", "STATUS", "STOP", "HELP", "HI", "HELLO") and len(t) > 3):
        f = ai.parse_query(t[5:] if cmd == "JOBS" else t)
        res = run_search(db, user, f, "recent", 1, 3)
        if not res["items"]:
            return "No jobs found. Try for example: JOBS python remote"
        lines = [f"{i}) {j['title']} - {j['company']['name']} ({j['location']}) {('Rs ' + str(j['salary_min']) + '-' + str(j['salary_max']) + ' LPA') if j['salary_max'] else ''}\n   Reply APPLY {j['id']}"
                 for i, j in enumerate(res["items"], 1)]
        return "Top jobs for you:\n" + "\n".join(lines)
    if cmd == "APPLY":
        m = re.search(r"\d+", arg)
        if not m:
            return "Send APPLY and the job number, for example: APPLY 12"
        try:
            a = do_apply(db, user, int(m.group(0)))
            db.commit()
            return f"Applied to {a.job.title} at {a.job.company.name}. Match: {round(a.match_score)}%. We will message you when the status changes."
        except HTTPException as e:
            db.rollback()
            return f"Could not apply: {e.detail}"
    if cmd == "STATUS":
        apps = db.query(Application).filter(Application.candidate_id == user.id).order_by(Application.id.desc()).limit(5).all()
        return "\n".join(f"{a.job.title} ({a.job.company.name}): {a.status}" for a in apps) or "You have not applied to any job yet."
    if cmd == "STOP":
        get_profile(db, user).whatsapp_opt_in = False
        db.commit()
        return "WhatsApp messages are off. You can turn them on again in Settings."
    return HELP


@router.get("/whatsapp/webhook")
def wa_verify(request: Request):
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == settings.WHATSAPP_VERIFY_TOKEN:
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403, "Verification failed")


@router.post("/whatsapp/webhook")
async def wa_inbound(request: Request, db: Session = Depends(get_db)):
    raw = await request.body()
    if settings.WHATSAPP_TOKEN and not settings.WHATSAPP_APP_SECRET:
        raise HTTPException(403, "WhatsApp webhook signing is not configured")
    if settings.WHATSAPP_APP_SECRET:
        sig = request.headers.get("X-Hub-Signature-256", "")
        good = "sha256=" + hmac.new(settings.WHATSAPP_APP_SECRET.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good):
            raise HTTPException(403, "Bad signature")
    try:
        data = json.loads(raw or b"{}")
        msgs = [m for e in data.get("entry", []) for c in e.get("changes", []) for m in c.get("value", {}).get("messages", [])]
    except Exception:
        return {"ok": True}
    for m in msgs:
        if m.get("type") != "text":
            continue
        last10 = "".join(ch for ch in m.get("from", "") if ch.isdigit())[-10:]
        user = next((u for u in db.query(User).filter(User.role == "candidate", User.phone != "").all() if normalize_phone(u.phone) == "91" + last10), None)
        reply = wa_handle(db, user, m["text"]["body"]) if user else "We could not find an Awake India Jobs account with this number. Add your mobile number in Settings first."
        if user:
            p = get_profile(db, user)
            was = p.whatsapp_opt_in
            p.whatsapp_opt_in = True  # they messaged us, so replying is allowed
            send_whatsapp(db, user, reply)
            p.whatsapp_opt_in = was if was is not None else False
        db.commit()
    return {"ok": True}


class SimIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)


@router.post("/whatsapp/simulate")
def wa_simulate(body: SimIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    """Developer simulator: runs the same command handler as the real webhook, without WhatsApp credentials."""
    if not settings.DEV_OTP_IN_RESPONSE:
        raise HTTPException(404, "Not found")
    return {"reply": wa_handle(db, user, body.text)}
