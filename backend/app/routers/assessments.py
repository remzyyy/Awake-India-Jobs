"""Skill assessments for candidates: answer 15 timed questions (one minute each), then see the result (score, strong and weak
topics, answer review) and download a certificate when the score reaches the pass mark.

The main test is tailored: its questions are chosen from the job description (JD) of a job the candidate targets and from the
candidate's own resume (see app/assessment_fit.py). Without a job, the resume alone decides. Practice by role and subject is
still available.

The correct answers stay on the server until the attempt is submitted. Answers are saved as the candidate goes, so a refresh
or a closed tab does not lose them, and an attempt left open past its time is graded with what was saved.
"""
import io
import random
import secrets
from datetime import datetime, timedelta
from typing import Dict
import math
from app.core import settings
from app import experience_test as experience

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import ai, career, assessment_fit as fit
from app.assessment_bank import QUESTIONS, ROLE_BY_ID, ROLES, SUBJECTS, subject_question_ids
from app.certificate import build_certificate
from app.assessment_voice import narrate
from app.core import get_db, require_role, settings
from app.models import Application, AssessmentAttempt, CandidateProfile, Job, SavedJob, User
from app.services import jskills, notify

router = APIRouter(prefix="/api/assessments", tags=["assessments"])
router.post("/voice")(narrate)
cand = require_role("candidate")

PASS_PERCENT = 60
SECONDS_PER_QUESTION = 60  # 15 questions = 15 minutes
MINUTES = 15  # shown in the catalogue; every subject has 15 questions
GRACE = timedelta(minutes=2)  # network delay after the timer ends
DAILY_LIMIT = 3  # attempts per subject in a rolling 24 hours
QUESTIONS_PER_TEST = 15
MAX_VIOLATIONS = 3  # tab switches allowed before the test is ended
LLM_SHARE = 1 / 3  # at most this part of a tailored test is written by the LLM from the JD and resume; the rest comes from the bank
TAILORED_NAMES = {"job": "Job-fit assessment (JD + resume)", "resume": "Resume-based assessment"}


def grade_of(pct: int) -> str:
    if pct >= 85:
        return "Distinction"
    if pct >= 70:
        return "Merit"
    if pct >= PASS_PERCENT:
        return "Pass"
    return "Not passed"


def tailored(a: AssessmentAttempt) -> bool:
    return a.role in TAILORED_NAMES


def names(a: AssessmentAttempt) -> dict:
    if tailored(a):
        return {"role": a.role, "role_name": a.label or "Your profile", "subject": a.subject, "subject_name": TAILORED_NAMES[a.role],
                "job_id": a.job_id, "tailored": True}
    role = ROLE_BY_ID.get(a.role, {"name": a.role})
    subj = SUBJECTS.get(a.subject, {"name": a.subject})
    return {"role": a.role, "role_name": role["name"], "subject": a.subject, "subject_name": subj["name"], "job_id": None, "tailored": False}


def q_of(it: dict) -> dict:
    """The question behind an attempt item: written for this attempt (stored in the item) or from the bank."""
    return it.get("data") or QUESTIONS[it["q"]]


def topic_of(a: AssessmentAttempt, q: dict) -> str:
    """What the result page groups by: the topic inside a one-subject test, the subject (or the JD skill) in a tailored one."""
    if q.get("topic_name"):
        return q["topic_name"]
    if tailored(a):
        return SUBJECTS[q["subject"]]["name"]
    return SUBJECTS[q["subject"]]["topics"][q["topic"]]


def finish(db: Session, a: AssessmentAttempt, timed_out: bool = False):
    """Grade the saved answers and close the attempt."""
    answers = a.answers or {}
    score = sum(1 for it in a.items if answers.get(it["q"]) == q_of(it)["answer"])
    a.score, a.total = score, len(a.items)
    a.percent = round(100 * score / a.total) if a.total else 0
    a.status, a.submitted_at, a.timed_out = "submitted", datetime.utcnow(), timed_out
    if a.percent >= PASS_PERCENT and not a.cert_code:
        a.cert_code = "AIT-" + secrets.token_hex(5).upper()
    n = names(a)
    if a.cert_code:
        notify(db, a.user_id, "Assessment passed, certificate ready",
               f"You scored {a.percent}% in {n['subject_name']} for {n['role_name']}. Download your certificate from the result page.", f"/assessments/{a.id}/result")
    db.commit()


def timed(a):
    return bool(a.items and a.items[0].get("per_question"))


def clock(a):
    # Advancing early removes unused seconds from the final deadline.
    seconds = max(0, math.ceil((a.expires_at - datetime.utcnow()).total_seconds()))
    index = len(a.items) - math.ceil(seconds / SECONDS_PER_QUESTION)
    return index, seconds


def close_if_over(db: Session, a: AssessmentAttempt):
    if a.status == "in_progress" and datetime.utcnow() > a.expires_at + (timedelta() if timed(a) else GRACE):
        finish(db, a, timed_out=True)


def mine(db: Session, user: User, attempt_id: int) -> AssessmentAttempt:
    a = db.get(AssessmentAttempt, attempt_id, with_for_update=True)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Assessment not found")
    close_if_over(db, a)
    return a


# ---------------------------------------------------------------------------------------------
# catalogue and history
# ---------------------------------------------------------------------------------------------
@router.get("/catalog")
def catalog(user: User = Depends(cand), db: Session = Depends(get_db)):
    done = db.query(AssessmentAttempt).filter(AssessmentAttempt.user_id == user.id, AssessmentAttempt.status == "submitted").all()
    best = {}
    for a in done:
        k = f"{a.role}/{a.subject}"
        if k not in best or a.percent > best[k]["percent"]:
            best[k] = {"percent": a.percent, "passed": a.percent >= PASS_PERCENT, "attempt_id": a.id}
    roles = [{"id": r["id"], "name": r["name"], "keywords": r.get("keywords", ""),
              "subjects": [{"id": s, "name": SUBJECTS[s]["name"], "topics": list(SUBJECTS[s]["topics"].values()),
                            "questions": len(SUBJECTS[s]["questions"]), "best": best.get(f"{r['id']}/{s}")} for s in r["subjects"]]}
             for r in ROLES]
    return {"roles": roles, "minutes": MINUTES, "pass_percent": PASS_PERCENT, "daily_limit": DAILY_LIMIT}


@router.get("/history")
def history(user: User = Depends(cand), db: Session = Depends(get_db)):
    rows = db.query(AssessmentAttempt).filter(AssessmentAttempt.user_id == user.id).order_by(AssessmentAttempt.id.desc()).limit(50).all()
    for a in rows:
        close_if_over(db, a)
    return [{"id": a.id, **names(a), "status": a.status, "percent": a.percent, "score": a.score, "total": a.total, "grade": grade_of(a.percent),
             "passed": bool(a.cert_code), "started_at": str(a.started_at), "submitted_at": str(a.submitted_at) if a.submitted_at else None} for a in rows]


@router.get("/for-me")
def for_me(user: User = Depends(cand), db: Session = Depends(get_db)):
    """The tailored tests on offer: one per job the candidate applied to or saved (JD + resume), and one from the resume alone."""
    p, r, cv_text, cv_skills = candidate_cv(db, user)
    jobs, seen = [], set()
    rows = [(a.job, True) for a in db.query(Application).filter(Application.candidate_id == user.id).order_by(Application.id.desc()).limit(20)]
    rows += [(s.job, False) for s in db.query(SavedJob).filter(SavedJob.user_id == user.id).order_by(SavedJob.id.desc()).limit(20)]
    done = db.query(AssessmentAttempt).filter(AssessmentAttempt.user_id == user.id, AssessmentAttempt.status == "submitted",
                                              AssessmentAttempt.role.in_(list(TAILORED_NAMES))).all()
    best = {}
    for a in done:
        if a.subject not in best or a.percent > best[a.subject]["percent"]:
            best[a.subject] = {"percent": a.percent, "passed": bool(a.cert_code), "attempt_id": a.id}
    for j, applied in rows:
        if not j or j.id in seen or (j.status != "published" and not applied) or len(jobs) >= 10:
            continue
        seen.add(j.id)
        pl = job_plan(j, cv_text, cv_skills)
        jobs.append({"id": j.id, "title": j.title, "company": j.company.name if j.company else "", "applied": applied,
                     "subjects": [{k: x[k] for k in ("name", "why", "jd", "resume")} for x in pl["subjects"]], "best": best.get(f"job-{j.id}")})
    pl = fit.plan(None, "", (), cv_text, cv_skills)
    goal = career.plan(r)
    if goal:
        pl["subjects"] = goal["subjects"]
    has_cv = bool(cv_text.strip() or cv_skills)
    return {"has_resume": r is not None, "resume_skills": pl["resume_skills"], "jobs": jobs, "minutes": MINUTES, "pass_percent": PASS_PERCENT,
            "resume_test": {"available": has_cv, "count": int(settings.RESUME_QUESTIONS), **experience.profile(p, r), "goal": goal and {k: goal[k] for k in ("label","role","level","focus")}, "subjects": [{k: x[k] for k in ("name", "why", "resume")} for x in pl["subjects"]] if has_cv else [],
                            "best": best.get(goal["subject"] if goal else "resume")}}


@router.get("/for-job/{job_id}")
def for_job(job_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    """What a test for this job would cover, from its JD and the candidate's resume."""
    j = visible_job(db, user, job_id)
    _, r, cv_text, cv_skills = candidate_cv(db, user)
    pl = job_plan(j, cv_text, cv_skills)
    return {"job_id": j.id, "label": fit.job_label(j), "has_resume": r is not None, "jd_skills": pl["jd_skills"], "resume_skills": pl["resume_skills"],
            "subjects": [{k: x[k] for k in ("name", "why", "jd", "resume")} for x in pl["subjects"]], "minutes": MINUTES, "pass_percent": PASS_PERCENT}


# ---------------------------------------------------------------------------------------------
# taking the test
# ---------------------------------------------------------------------------------------------
class StartIn(BaseModel):
    role: str = Field("", max_length=40)
    subject: str = Field("", max_length=40)
    job_id: int | None = None  # tailored to this job's JD and the candidate's resume
    mode: str = Field("", max_length=10)  # "resume": tailored to the resume alone


def seen_counts(db: Session, user: User, subject: str | None = None) -> Dict[str, int]:
    """How often this candidate has already had each question (all tests, or one subject's tests)."""
    qry = db.query(AssessmentAttempt).filter(AssessmentAttempt.user_id == user.id)
    if subject:
        qry = qry.filter(AssessmentAttempt.subject == subject)
    seen: Dict[str, int] = {}
    for prev in qry.all():
        for it in prev.items or []:
            seen[it["q"]] = seen.get(it["q"], 0) + 1
    return seen


def pick(subject: str, n: int, seen: Dict[str, int]) -> list:
    """n questions of one subject: the ones this candidate has seen least, spread round robin over the subject's topics."""
    ids = subject_question_ids(subject)
    random.shuffle(ids)
    if len(ids) <= n:
        return ids
    ids.sort(key=lambda q: seen.get(q, 0))  # stable: ties stay in random order
    by_topic: Dict[str, list] = {}
    for q in ids:
        by_topic.setdefault(QUESTIONS[q]["topic"], []).append(q)
    topics = list(by_topic)
    random.shuffle(topics)  # which topics get the extra question when n does not divide evenly
    picked = []
    while len(picked) < n:  # round robin keeps every topic in the test, so strong and weak topics stay meaningful
        for t in topics:
            if by_topic[t] and len(picked) < n:
                picked.append(by_topic[t].pop(0))
    return picked


def check_limit(db: Session, user: User, subject: str, name: str):
    since = datetime.utcnow() - timedelta(hours=24)
    recent = db.query(AssessmentAttempt).filter(AssessmentAttempt.user_id == user.id, AssessmentAttempt.subject == subject,
                                                AssessmentAttempt.started_at >= since).count()
    if recent >= DAILY_LIMIT:
        raise HTTPException(429, f"You can take the {name} {DAILY_LIMIT} times in 24 hours. Please try again tomorrow.")


def open_attempt(db: Session, user: User, role: str, subject: str):
    for a in db.query(AssessmentAttempt).filter(AssessmentAttempt.user_id == user.id, AssessmentAttempt.status == "in_progress").all():
        close_if_over(db, a)
        if a.status == "in_progress" and a.role == role and a.subject == subject:
            return a  # carry on with the open attempt instead of starting another
    return None


def create(db: Session, user: User, role: str, subject: str, items: list, job_id: int | None = None, label: str | None = None) -> dict:
    random.shuffle(items)
    now = datetime.utcnow()
    a = AssessmentAttempt(user_id=user.id, role=role, subject=subject, job_id=job_id, label=label, items=items, answers={}, started_at=now,
                          expires_at=now + timedelta(seconds=SECONDS_PER_QUESTION * len(items)), total=len(items))
    db.add(a)
    db.commit()
    return {"id": a.id, "resumed": False}


def candidate_cv(db: Session, user: User):
    """(profile, latest resume, resume text, resume skills) of the candidate."""
    p = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    r = fit.find_resume(db, user.id)
    return p, r, fit.resume_text(p, r), fit.resume_skills(p, r)


def visible_job(db: Session, user: User, job_id: int) -> Job:
    j = db.get(Job, job_id)
    applied = j is not None and db.query(Application).filter(Application.job_id == j.id, Application.candidate_id == user.id).count() > 0
    if not j or (j.status != "published" and not applied):
        raise HTTPException(404, "Job not found")
    return j


def job_plan(job: Job, cv_text: str, cv_skills: list) -> dict:
    return fit.plan(job, ai.full_description(job), jskills(job), cv_text, cv_skills)


def start_tailored(db: Session, user: User, body: StartIn) -> dict:
    profile, resume, cv_text, cv_skills = candidate_cv(db, user)
    goal = career.plan(resume) if not body.job_id else None
    if body.job_id:
        job = visible_job(db, user, body.job_id)
        role, subject, label = "job", f"job-{job.id}", fit.job_label(job)
        pl, jd_text, title = job_plan(job, cv_text, cv_skills), ai.full_description(job), job.title
    else:
        if not cv_text.strip() and not cv_skills:
            raise HTTPException(422, "Upload your resume or add skills to your profile first, so the questions can match it.")
        job, role, subject, label = None, "resume", "resume", "Based on your resume"
        pl, jd_text, title = fit.plan(None, "", (), cv_text, cv_skills), "", "the candidate's target role"
    if goal:
        subject = goal["subject"]
        label = goal["label"] + " - " + goal["role"]
        title = goal["role"]
        jd_text = (f"Create {goal['level']} practical scenarios combining {goal['background']} and {goal['target']} "
                   f"in every question. Focus on {goal['focus'] or title}.")
        pl["subjects"] = goal["subjects"]
    a = open_attempt(db, user, role, subject)
    if a:
        return {"id": a.id, "resumed": True}
    if role == "job":
        check_limit(db, user, subject, f"assessment for {label}")
    # LLM questions on skills that the job needs and the resume claims (or, without a job, the resume's skills)
    focus = [s for x in pl["subjects"] for s in (([t for t in x["jd"] if t in x["resume"]] or x["jd"]) if job else x["resume"])]
    if goal:
        focus = [goal["target"], goal["role"], goal["background"], goal["focus"], *goal["keywords"]]
    size = QUESTIONS_PER_TEST if job else int(settings.RESUME_QUESTIONS)
    difficulty = experience.profile(profile, resume) if not job else None
    if difficulty:
        if goal and goal["background"] == goal["target"] and difficulty["years"] >= 1:
            jd_text = jd_text.replace(goal["level"], difficulty["difficulty"], 1)
        jd_text = experience.prompt(difficulty, goal) + jd_text
    gen = fit.llm_questions(title, jd_text, cv_text, list(dict.fromkeys(focus)), int(size * LLM_SHARE))
    if goal:
        scenarios = career.scenarios(goal)
        # Reserve domain-specific cases even if a generated batch is available.
        count = 10 if goal["target"] == "AI" else 5
        if goal["background"] == goal["target"] and difficulty["years"] >= 3:
            count = 0
        if goal["level"] == "Beginner":
            scenarios = [q for q in scenarios if "leak the answer" not in q["text"] and "Recall" not in q["options"]]
        elif goal["level"] == "Advanced":
            scenarios = [q for q in scenarios if "120 " not in q["text"]]
        fixed = 0
        if goal["target"] == "AI":
            fixed = 5 if goal["background"] in ("Accounts", "Digital Marketing") else 1
        gen = gen[:3]
        count = min(count, len(scenarios), max(0, size - len(gen) - 1))
        fixed = min(count, fixed)
        pool = scenarios[fixed:]
        random.shuffle(pool)
        pool.sort(key=lambda q: q["priority"], reverse=True)
        gen += scenarios[:fixed] + pool[:count-fixed]
    alloc = fit.allocate(pl["subjects"], size - len(gen))
    if goal:
        # Keep every selected subject represented, even when only a few slots remain.
        alloc = {s["id"]: 1 for s in goal["subjects"][:size-len(gen)]}
        while sum(alloc.values()) < size - len(gen):
            sid = max(goal["subjects"], key=lambda s: s["weight"] / alloc[s["id"]])["id"]
            alloc[sid] += 1
    seen = seen_counts(db, user)
    ids = []
    for sid, n in alloc.items():
        if difficulty and difficulty["years"] >= 1:
            cases = experience.cases(sid, n, difficulty, cv_text, seen)
            gen.extend(cases)
            n -= len(cases)
            if n:
                ids.extend(experience.ranked(sid, n, cv_text, seen, difficulty))
        else:
            ids.extend(pick(sid, n, seen))

    items = [{"q": q, "order": random.sample(range(4), 4)} for q in ids]
    items += [{"q": g["id"], "order": random.sample(range(4), 4), "data": g} for g in gen]
    if not job:
        for item in items:
            item["per_question"] = True
    return create(db, user, role, subject, items, job.id if job else None, label)


@router.post("/start")
def start(body: StartIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    if body.job_id or body.mode == "resume":
        return start_tailored(db, user, body)
    role = ROLE_BY_ID.get(body.role)
    if not role:
        raise HTTPException(422, "Choose your role")
    if body.subject not in role["subjects"]:
        raise HTTPException(422, "Choose a subject for this role")
    a = open_attempt(db, user, body.role, body.subject)
    if a:
        return {"id": a.id, "resumed": True}
    check_limit(db, user, body.subject, f"{SUBJECTS[body.subject]['name']} assessment")
    ids = pick(body.subject, QUESTIONS_PER_TEST, seen_counts(db, user, body.subject))
    return create(db, user, body.role, body.subject, [{"q": q, "order": random.sample(range(4), 4)} for q in ids])


@router.get("/{attempt_id}")
def get_attempt(attempt_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    a = mine(db, user, attempt_id)
    out = {"id": a.id, **names(a), "status": a.status, "pass_percent": PASS_PERCENT}
    if a.status != "in_progress":
        return {**out, "percent": a.percent, "score": a.score, "total": a.total, "grade": grade_of(a.percent), "passed": bool(a.cert_code),
                "timed_out": a.timed_out, "violations": a.violations or 0, "ended_for": a.ended_for}
    answers = a.answers or {}
    qs = []
    for it in a.items:
        q = q_of(it)
        picked = answers.get(it["q"])
        qs.append({"id": q["id"], "text": q["text"], "options": [q["options"][i] for i in it["order"]],
                   "selected": it["order"].index(picked) if picked is not None else None})
    _, left = clock(a)
    out["per_question"] = timed(a)
    return {**out, "violations": a.violations or 0, "max_violations": MAX_VIOLATIONS, "questions": qs, "seconds_left": left, "minutes": len(a.items) * SECONDS_PER_QUESTION // 60}


class AnswersIn(BaseModel):
    # question id -> index of the option as shown on screen (or null to clear)
    answers: Dict[str, int | None] = Field(default_factory=dict, max_length=60)


def save(a: AssessmentAttempt, shown: Dict[str, int | None]):
    items = a.items
    if timed(a):
        index, _ = clock(a)
        items = items[index:index+1]
    order = {it["q"]: it["order"] for it in items}
    answers = dict(a.answers or {})  # new dict so SQLAlchemy sees the change
    for qid, idx in shown.items():
        if qid not in order:
            continue
        if idx is None:
            answers.pop(qid, None)
        elif 0 <= idx < 4:
            answers[qid] = order[qid][idx]
    a.answers = answers


class AdvanceIn(AnswersIn):
    index: int = Field(ge=0)


@router.post("/{attempt_id}/advance")
def advance(attempt_id: int, body: AdvanceIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    a = mine(db, user, attempt_id)
    if a.status != "in_progress" or not timed(a):
        raise HTTPException(409, "Test unavailable")
    index, left = clock(a)
    if body.index == index and index < len(a.items) - 1:
        save(a, body.answers)
        left = (len(a.items) - index - 1) * SECONDS_PER_QUESTION
        a.expires_at = datetime.utcnow() + timedelta(seconds=left)
        db.commit()
    return {"seconds_left": left}


@router.post("/{attempt_id}/violation")
def violation(attempt_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    """The browser reports that the candidate left the test tab or window. After MAX_VIOLATIONS the test is graded and closed."""
    a = mine(db, user, attempt_id)
    if a.status != "in_progress":
        return {"count": a.violations or 0, "max": MAX_VIOLATIONS, "ended": True}
    a.violations = (a.violations or 0) + 1
    if a.violations >= MAX_VIOLATIONS:
        a.ended_for = "cheating"
        finish(db, a)
        return {"count": a.violations, "max": MAX_VIOLATIONS, "ended": True}
    db.commit()
    return {"count": a.violations, "max": MAX_VIOLATIONS, "ended": False}


@router.put("/{attempt_id}/answers")
def save_answers(attempt_id: int, body: AnswersIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    a = mine(db, user, attempt_id)
    if a.status != "in_progress":
        raise HTTPException(409, "This assessment is already finished")
    save(a, body.answers)
    db.commit()
    return {"ok": True, "answered": len(a.answers)}


@router.post("/{attempt_id}/submit")
def submit(attempt_id: int, body: AnswersIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    a = mine(db, user, attempt_id)
    if a.status != "in_progress":
        raise HTTPException(409, "This assessment is already finished")
    save(a, body.answers)
    finish(db, a)
    return {"id": a.id, "percent": a.percent, "score": a.score, "total": a.total, "grade": grade_of(a.percent), "passed": bool(a.cert_code)}


# ---------------------------------------------------------------------------------------------
# result
# ---------------------------------------------------------------------------------------------
TIPS = {
    "strong": "You know this well. Mention it on your profile and resume.",
    "average": "Good base. Revise the questions you missed to make it strong.",
    "weak": "Needs practice. Study this topic and take the assessment again.",
}


def level(pct: int) -> str:
    return "strong" if pct >= 70 else "weak" if pct < 50 else "average"


@router.get("/{attempt_id}/result")
def result(attempt_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    a = mine(db, user, attempt_id)
    if a.status != "submitted":
        raise HTTPException(409, "Finish the assessment to see the result")
    answers = a.answers or {}
    per: Dict[str, dict] = {}
    if not tailored(a):  # keep the subject's topic order, and list a topic even when the draw missed it
        per = {SUBJECTS[a.subject]["topics"][t]: {"correct": 0, "total": 0, "subject": a.subject} for t in SUBJECTS[a.subject]["topics"]}
    review = []
    for it in a.items:
        q = q_of(it)
        picked = answers.get(it["q"])
        ok = picked == q["answer"]
        t = topic_of(a, q)
        v = per.setdefault(t, {"correct": 0, "total": 0, "subject": q.get("subject")})
        v["total"] += 1
        v["correct"] += ok
        concept = q.get("topic_name") or SUBJECTS[q["subject"]]["topics"][q["topic"]]
        review.append({"id": q["id"], "topic": t, "concept": concept, "text": q["text"], "options": q["options"], "your_answer": picked,
                       "correct_answer": q["answer"], "correct": ok, "explain": q["explain"]})
    topics = []
    for t, v in per.items():
        if not v["total"]:
            continue
        pct = round(100 * v["correct"] / v["total"])
        lv = level(pct)
        topics.append({"topic": t, "correct": v["correct"], "total": v["total"], "percent": pct, "level": lv, "tip": TIPS[lv], "subject": v["subject"]})
    topics.sort(key=lambda x: -x["percent"])
    # study link: the subject's own, or in a tailored test the weakest bank subject's
    learn = SUBJECTS[a.subject]["learn"] if a.subject in SUBJECTS else next(
        (SUBJECTS[t["subject"]]["learn"] for t in sorted(topics, key=lambda x: x["percent"]) if t["subject"] in SUBJECTS), "")
    taken = int(((a.submitted_at or a.expires_at) - a.started_at).total_seconds())
    return {"id": a.id, **names(a), "score": a.score, "total": a.total, "percent": a.percent, "grade": grade_of(a.percent),
            "passed": bool(a.cert_code), "pass_percent": PASS_PERCENT, "timed_out": a.timed_out, "violations": a.violations or 0, "ended_for": a.ended_for, "time_taken_seconds": min(taken, a.total * SECONDS_PER_QUESTION),
            "unanswered": sum(1 for it in a.items if it["q"] not in answers), "submitted_at": str(a.submitted_at),
            "topics": topics, "strong": [t["topic"] for t in topics if t["level"] == "strong"], "weak": [t["topic"] for t in topics if t["level"] == "weak"],
            "average": [t["topic"] for t in topics if t["level"] == "average"], "learn_url": learn, "review": review,
            "certificate_code": a.cert_code}


# ---------------------------------------------------------------------------------------------
# certificate
# ---------------------------------------------------------------------------------------------
def pdf_safe(s: str) -> str:
    """The built-in PDF fonts cover Latin-1 only; anything else would print as boxes."""
    return (s or "").encode("latin-1", "replace").decode("latin-1").replace("?", "").strip() or "Candidate"


@router.get("/{attempt_id}/certificate")
def certificate(attempt_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    a = mine(db, user, attempt_id)
    if not a.cert_code:
        raise HTTPException(403, f"Score {PASS_PERCENT}% or more to get the certificate. Practise your weak topics and try again.")
    n = names(a)
    r = result(attempt_id, user, db)  # topic breakdown and time taken
    base = db.query(AssessmentAttempt).filter(AssessmentAttempt.status == "submitted", AssessmentAttempt.role == a.role,
                                              AssessmentAttempt.subject == a.subject, AssessmentAttempt.id != a.id)
    others = base.count()
    better = None
    if others >= 20:  # a ranking from a handful of people would mean nothing
        pct = round(100 * base.filter(AssessmentAttempt.percent < a.percent).count() / others)
        better = pct if pct >= 50 else None
    pdf = build_certificate(
        name=pdf_safe(user.name or user.email.split("@")[0]), role=pdf_safe(n["role_name"]), subject=pdf_safe(n["subject_name"]),
        pct=a.percent, grade=grade_of(a.percent), when=a.submitted_at or datetime.utcnow(), code=a.cert_code,
        verify_url=f"{settings.PUBLIC_URL.rstrip('/')}/certificate/{a.cert_code}",
        topics=[{"topic": pdf_safe(t["topic"]), "percent": t["percent"]} for t in r["topics"]],
        correct=a.score, total=a.total, seconds=r["time_taken_seconds"], better_than=better)
    fname = "".join(ch for ch in f"Certificate_{n['subject_name']}_{n['role_name']}".replace(" ", "_") if ch.isalnum() or ch in "_-")
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{fname}.pdf"'})

@router.get("/verify/{code}")
def verify(code: str, db: Session = Depends(get_db)):
    """Public: lets an employer check a certificate ID."""
    a = db.query(AssessmentAttempt).filter(AssessmentAttempt.cert_code == code.strip().upper()[:20]).first()
    if not a:
        raise HTTPException(404, "No certificate has this ID")
    n = names(a)
    return {"valid": True, "code": a.cert_code, "name": (a.user.name if a.user else "") or "Candidate", "role_name": n["role_name"],
            "subject_name": n["subject_name"], "percent": a.percent, "grade": grade_of(a.percent), "issued_at": str(a.submitted_at)}
