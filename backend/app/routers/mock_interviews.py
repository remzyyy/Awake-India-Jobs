"""AI mock interview for candidates: pick a role (or a job), answer the questions one by one, get feedback on each answer
and a final report. See app/mock_interview.py for how questions and feedback are produced."""
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import ai, mock_interview as mi
from app.core import get_db, require_role
from app.models import Application, CandidateProfile, Job, MockInterview, Resume, User
from app.services import get_profile, jskills, pskills

router = APIRouter(prefix="/api/mock-interviews", tags=["mock-interviews"])
cand = require_role("candidate")

MAX_VIOLATIONS = 3  # counted integrity events before the interview is closed
COUNTED = {"tab_switch", "window_blur", "fullscreen_exit", "camera_off", "no_face", "multiple_faces", "paste"}
SOFT = {"looking_away"}  # recorded and shown in the report, but never ends the interview (too many false alarms)
DAILY_LIMIT = 10  # new sessions per rolling 24 hours
MAX_ANSWER_CHARS = 4000


class StartIn(BaseModel):
    role: str = Field(default="", max_length=100)
    level: str = "junior"
    kind: str = "mixed"
    count: int = Field(default=5, ge=3, le=10)
    job_id: Optional[int] = None


class EventIn(BaseModel):
    kind: str = Field(max_length=30)


class AnswerIn(BaseModel):
    index: int = Field(ge=0, le=50)
    text: str = Field(min_length=1, max_length=MAX_ANSWER_CHARS)


def latest_resume(db: Session, user: User):
    return db.query(Resume).filter(Resume.user_id == user.id).order_by(Resume.id.desc()).first()


def mine(db: Session, user: User, mid: int) -> MockInterview:
    m = db.get(MockInterview, mid)
    if not m or m.user_id != user.id:
        raise HTTPException(404, "Mock interview not found")
    return m


def view(m: MockInterview) -> dict:
    answers = m.answers or {}
    return {"id": m.id, "role": m.role, "level": m.level, "kind": m.kind, "job_id": m.job_id, "status": m.status, "score": m.score,
            "source": m.source, "created_at": str(m.created_at), "finished_at": str(m.finished_at) if m.finished_at else None,
            "questions": [{"index": i, **q, "answer": answers.get(str(i))} for i, q in enumerate(m.questions or [])],
            "answered": len(answers), "total": len(m.questions or []), "report": m.report, "resume_used": m.resume_id is not None,
            "violations": m.violations or 0, "max_violations": MAX_VIOLATIONS, "ended_for": m.ended_for}


def integrity_of(m: MockInterview) -> dict:
    kinds = {}
    for e in m.events or []:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    return {"violations": m.violations or 0, "max": MAX_VIOLATIONS, "ended": m.ended_for == "integrity", "events": kinds,
            "clean": not (m.events or []),
            "note": "Checks run in your browser: tab or window switches, leaving fullscreen, camera off, no face or more than one face, and pasting. "
                    "Video is never recorded or uploaded."}


def close(db: Session, m: MockInterview, ended_for: str = None):
    """Build the report and close the session."""
    m.report = {**mi.make_report(m.role, m.level, m.questions, m.answers or {}), "integrity": integrity_of(m)}
    m.score = m.report["overall"]
    m.status, m.finished_at, m.ended_for = "finished", datetime.utcnow(), ended_for or m.ended_for
    m.report["integrity"]["ended"] = m.ended_for == "integrity"
    db.commit()


@router.get("")
def list_sessions(user: User = Depends(cand), db: Session = Depends(get_db)):
    rows = db.query(MockInterview).filter(MockInterview.user_id == user.id).order_by(MockInterview.id.desc()).limit(30).all()
    return [{"id": m.id, "role": m.role, "level": m.level, "kind": m.kind, "status": m.status, "score": m.score,
             "answered": len(m.answers or {}), "total": len(m.questions or []), "created_at": str(m.created_at)} for m in rows]


@router.get("/suggestions")
def suggestions(user: User = Depends(cand), db: Session = Depends(get_db)):
    """Role names to practise: the candidate's headline and the jobs they applied to."""
    p = get_profile(db, user)
    roles = [p.headline.split("|")[0].strip()] if (p.headline or "").strip() else []
    for a in db.query(Application).filter(Application.candidate_id == user.id).order_by(Application.id.desc()).limit(5):
        if a.job and a.job.title not in roles:
            roles.append(a.job.title)
    r = latest_resume(db, user)
    return {"roles": [r_[:100] for r_ in roles if r_][:6], "skills": pskills(p)[:12],
            "resume": {"id": r.id, "filename": r.filename} if r else None}


@router.post("")
def start(body: StartIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    level, kind = body.level.lower(), body.kind.lower()
    if level not in mi.LEVELS:
        raise HTTPException(422, "Level must be one of: " + ", ".join(mi.LEVELS))
    if kind not in mi.KINDS:
        raise HTTPException(422, "Type must be one of: " + ", ".join(mi.KINDS))
    since = datetime.utcnow() - timedelta(hours=24)
    if db.query(MockInterview).filter(MockInterview.user_id == user.id, MockInterview.created_at > since).count() >= DAILY_LIMIT:
        raise HTTPException(429, f"You can start {DAILY_LIMIT} mock interviews in 24 hours. Try again later.")

    role, jd_text, skills, job_id = body.role.strip(), "", [], None
    profile: CandidateProfile = get_profile(db, user)
    if body.job_id:
        j = db.get(Job, body.job_id)
        applied = j is not None and db.query(Application).filter(Application.job_id == j.id, Application.candidate_id == user.id).count() > 0
        if not j or (j.status != "published" and not applied):
            raise HTTPException(404, "Job not found")
        job_id, role = j.id, role or j.title
        skills, jd_text = jskills(j), ai.full_description(j)
    if not role:
        raise HTTPException(422, "Enter the role you are preparing for")
    if not skills:
        skills = pskills(profile)
    skills = list(dict.fromkeys(skills))[:12]

    # one open session at a time per role: continue it instead of making another
    open_one = (db.query(MockInterview).filter(MockInterview.user_id == user.id, MockInterview.status == "in_progress",
                                               MockInterview.role == role, MockInterview.job_id == job_id).first())
    if open_one:
        return {**view(open_one), "resumed": True}

    resume = latest_resume(db, user)
    made = mi.make_questions(role, level, kind, skills, jd_text, body.count, resume.text if resume else "", resume.parsed if resume else None)
    m = MockInterview(user_id=user.id, job_id=job_id, role=role, level=level, kind=kind, questions=made["questions"], answers={},
                      source=made["source"], resume_id=resume.id if resume else None, events=[])
    db.add(m)
    db.commit()
    db.refresh(m)
    return view(m)


@router.get("/{mid}")
def get_session(mid: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    return view(mine(db, user, mid))


@router.post("/{mid}/answer")
def answer(mid: int, body: AnswerIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    m = mine(db, user, mid)
    if m.status != "in_progress":
        raise HTTPException(409, "This mock interview is already finished")
    if body.index >= len(m.questions or []):
        raise HTTPException(422, "No such question")
    if str(body.index) in (m.answers or {}):
        raise HTTPException(409, "You already answered this question")
    text = body.text.strip()
    if len(text) < 2:
        raise HTTPException(422, "Write or speak your answer first")
    fb = mi.evaluate(m.questions[body.index], text, m.role, m.level)
    m.answers = {**(m.answers or {}), str(body.index): {"text": text, **fb}}  # new dict so SQLAlchemy sees the change
    db.commit()
    return {"index": body.index, "feedback": m.answers[str(body.index)], "answered": len(m.answers), "total": len(m.questions)}


@router.post("/{mid}/finish")
def finish(mid: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    m = mine(db, user, mid)
    if m.status == "finished":
        return view(m)
    if not m.answers:
        raise HTTPException(422, "Answer at least one question before finishing")
    close(db, m)
    return view(m)


@router.post("/{mid}/event")
def event(mid: int, body: EventIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    """The browser reports an integrity event. Only the kind and time are stored. After MAX_VIOLATIONS counted events
    the interview is closed and graded with the answers given so far."""
    m = mine(db, user, mid)
    if m.status != "in_progress":
        return {"count": m.violations or 0, "max": MAX_VIOLATIONS, "ended": m.ended_for == "integrity"}
    kind = body.kind.strip().lower()
    if kind not in COUNTED | SOFT:
        raise HTTPException(422, "Unknown event")
    now = datetime.utcnow()
    events = list(m.events or [])
    last = next((e for e in reversed(events) if e["kind"] == kind), None)
    if last and (now - datetime.fromisoformat(last["at"])).total_seconds() < 4:  # the same cause fires several browser events
        return {"count": m.violations or 0, "max": MAX_VIOLATIONS, "ended": False, "kind": kind, "counted": False}
    counted = kind in COUNTED
    events.append({"kind": kind, "at": now.isoformat(), "counted": counted})
    m.events = events[-60:]
    if counted:
        m.violations = (m.violations or 0) + 1
    ended = (m.violations or 0) >= MAX_VIOLATIONS
    if ended:
        m.ended_for = "integrity"
        if m.answers:
            close(db, m, "integrity")
        else:
            m.report = {"overall": 0, "band": "Interview ended", "areas": [], "summary": "The interview was closed for integrity violations before any question was answered.",
                        "next_steps": ["Close other tabs and apps, keep your face in the camera, stay in fullscreen and try again."], "answered": 0,
                        "total": len(m.questions or []), "integrity": integrity_of(m), "note": ""}
            m.status, m.finished_at, m.score = "finished", now, 0
            db.commit()
    else:
        db.commit()
    return {"count": m.violations or 0, "max": MAX_VIOLATIONS, "ended": ended, "kind": kind, "counted": counted}


@router.delete("/{mid}")
def delete(mid: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    db.delete(mine(db, user, mid))
    db.commit()
    return {"ok": True}
