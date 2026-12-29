import json
import re
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app import ai
from app.core import get_db, optional_user, require_role
from app.core import settings
from app.models import (Application, ApplicationDraft, ApplicationStatusHistory, CandidateProfile, Job, JobDismissal, JobSkill, ReferralRequest, Resume, SavedJob, Skill, User)
from app.services import audit, get_profile, job_dict, jskills, notify, pskills, refresh_profile_embedding, set_status

router = APIRouter(prefix="/api", tags=["jobs"])
cand = require_role("candidate")


# Old and new names of the same city: a search for one finds jobs posted under the other. The first name is shown.
CITY_SYNONYMS = [{"bangalore", "bengaluru"}, {"gurgaon", "gurugram"}, {"mumbai", "bombay"}, {"chennai", "madras"},
                 {"kolkata", "calcutta"}, {"mysore", "mysuru"}, {"pune", "poona"}, {"thiruvananthapuram", "trivandrum"}]
CITY_DISPLAY = {"bengaluru": "Bangalore", "gurugram": "Gurgaon", "bombay": "Mumbai", "madras": "Chennai", "calcutta": "Kolkata",
                "mysuru": "Mysore", "poona": "Pune", "trivandrum": "Thiruvananthapuram", "new delhi": "Delhi"}


def city_of(location: str) -> str:
    """'Hybrid in Bengaluru, Karnataka' -> 'Bangalore'. Empty for remote or unknown."""
    c = re.sub(r"^(hybrid|remote|onsite|on-site)\s+(in\s+)?", "", (location or "").split(",")[0].strip(), flags=re.I).strip()
    if c.lower() in ("", "remote", "anywhere", "india", "multiple locations", "pan india"):
        return ""
    return CITY_DISPLAY.get(c.lower(), c[:1].upper() + c[1:])


def public_jobs(db: Session):
    now = datetime.utcnow()
    return (db.query(Job).join(Job.company).options(joinedload(Job.company), joinedload(Job.skills).joinedload(JobSkill.skill))
            .filter(Job.status == "published", Job.company.has(status="approved"))
            .filter(or_(Job.expires_at == None, Job.expires_at > now)))  # noqa: E711


def apply_filters(q, db: Session, f: dict):
    if f.get("q"):
        for w in f["q"].lower().split()[:6]:
            like = f"%{w}%"
            from app.models import Company

            q = q.filter(or_(func.lower(Job.title).like(like), func.lower(Job.description).like(like), Job.company.has(func.lower(Company.name).like(like)),
                             Job.skills.any(JobSkill.skill.has(Skill.name.like(like)))))
    if f.get("location"):
        city = f["location"].split(",")[0].strip().lower()  # "Noida, Uttar Pradesh" -> "noida"
        if city == "remote":
            q = q.filter(Job.work_mode == "Remote")
        else:
            names = next((g for g in CITY_SYNONYMS if city in g), {city})  # "bangalore" also finds "Bengaluru"
            q = q.filter(or_(*[func.lower(Job.location).like(f"%{n}%") for n in names], Job.work_mode == "Remote"))
    if f.get("work_mode"):
        q = q.filter(Job.work_mode == f["work_mode"])
    if f.get("category"):
        q = q.filter(Job.category == f["category"])
    if f.get("exclude_category"):  # used by Ask AI for "non-IT jobs"
        q = q.filter(or_(Job.category.is_(None), Job.category != f["exclude_category"]))
    if f.get("job_type"):
        from sqlalchemy import String, cast

        q = q.filter(or_(Job.job_type == f["job_type"], cast(Job.job_types, String).like(f'%"{f["job_type"]}"%')))
    if f.get("min_salary") is not None:
        q = q.filter(Job.salary_max >= f["min_salary"])
    if f.get("experience") is not None:
        q = q.filter(Job.exp_min <= f["experience"])
    if f.get("skills"):
        for s in f["skills"][:8]:
            q = q.filter(Job.skills.any(JobSkill.skill.has(Skill.name == ai.norm_skill(s))))
    if f.get("posted_within"):
        q = q.filter(Job.posted_at >= datetime.utcnow() - timedelta(days=int(f["posted_within"])))
    return q


def user_flags(db: Session, user):
    if user and user.role == "candidate":
        saved = {r[0] for r in db.query(SavedJob.job_id).filter(SavedJob.user_id == user.id)}
        applied = {r[0] for r in db.query(Application.job_id).filter(Application.candidate_id == user.id)}
        return saved, applied
    return set(), set()


FRESH_DAYS = 7  # how long a recruiter's new post is pinned above imported jobs in the default order


def run_search(db, user, f: dict, sort: str, page: int, per_page: int):
    q = apply_filters(public_jobs(db), db, f)
    if user and user.role == "candidate":
        q = q.filter(~Job.id.in_(db.query(JobDismissal.job_id).filter(JobDismissal.user_id == user.id)))
    total = q.count()
    if sort == "salary":
        q = q.order_by(Job.salary_max.desc().nullslast())
    else:  # newest first, but companies that rarely reply sink below responsive ones
        from sqlalchemy import case

        from app.insights import slow_company_ids

        from sqlalchemy import and_

        slow = slow_company_ids()
        now = datetime.utcnow()
        live = and_(Job.sponsor_plan.isnot(None), or_(Job.sponsor_until.is_(None), Job.sponsor_until > now))
        if slow:
            live = and_(live, ~Job.company_id.in_(slow))  # slow-to-reply companies cannot buy their way to the top
        tier = case((and_(live, Job.sponsor_plan == "premium"), 3), (and_(live, Job.sponsor_plan == "standard"), 2), (and_(live, Job.sponsor_plan == "basic"), 1), else_=0)
        # jobs posted on this portal by a recruiter stay above imported jobs for their first FRESH_DAYS days
        fresh = case((and_(or_(Job.source == "platform", Job.source.is_(None)), Job.posted_at >= now - timedelta(days=FRESH_DAYS)), 1), else_=0)
        q = q.order_by(case((Job.company_id.in_(slow), 1), else_=0) if slow else case((Job.id < 0, 1), else_=0), tier.desc(), fresh.desc(), Job.posted_at.desc())
    jobs = q.offset((page - 1) * per_page).limit(per_page).all()
    saved, applied = user_flags(db, user)
    prof = get_profile(db, user) if user and user.role == "candidate" else None
    items = []
    for j in jobs:
        m = ai.match(prof, pskills(prof), j, jskills(j)) if prof and prof.skills else None
        items.append(job_dict(j, j.id in saved, j.id in applied, m, full=False))
    return {"items": items, "total": total, "page": page, "per_page": per_page, "pages": max(1, -(-total // per_page))}


@router.get("/jobs")
def search_jobs(q: str = "", location: str = "", work_mode: str = "", job_type: str = "", min_salary: Optional[float] = Query(None, ge=0),
                experience: Optional[float] = Query(None, ge=0), skills: str = "", posted_within: Optional[int] = Query(None, ge=1, le=365),
                sort: str = "recent", page: int = Query(1, ge=1), per_page: int = Query(10, ge=1, le=50), category: str = Query("", max_length=60),
                user=Depends(optional_user), db: Session = Depends(get_db)):
    f = {"q": q.strip(), "location": location.strip(), "work_mode": work_mode, "job_type": job_type, "min_salary": min_salary,
         "experience": experience, "skills": [s for s in skills.split(",") if s.strip()], "posted_within": posted_within, "category": category.strip()}
    res = run_search(db, user, f, sort, page, per_page)
    res["filters"] = f
    if res["total"] == 0 and page == 1 and (f["q"] or f["location"] or f["skills"]):
        res["related"] = related_jobs(db, user, f, sort)
    return res


@router.get("/jobs/categories")
def job_categories(db: Session = Depends(get_db)):
    """Role families (tech and non-tech) with how many open jobs each has, for the category filter."""
    from app.job_categories import NAMES

    counts = dict(public_jobs(db).with_entities(Job.category, func.count(Job.id)).group_by(Job.category).all())
    return [{"name": n, "count": counts.get(n, 0)} for n in NAMES]


@router.get("/jobs/home-stats")
def home_stats(db: Session = Depends(get_db)):
    """Live numbers and browse lists for the home page: open jobs, hiring companies, top cities and top companies."""
    from app.models import Company

    rows = public_jobs(db).with_entities(Job.location, Job.company_id, Job.source).all()
    cities, per_company, employers = {}, {}, set()
    for loc, cid, source in rows:
        if source != "adzuna":
            employers.add(cid)  # posted here or on the company's own careers page: a real employer, not an agency feed
        city = city_of(loc)
        if city:
            name, n = cities.get(city.lower(), (city, 0))
            cities[city.lower()] = (name, n + 1)
        per_company[cid] = per_company.get(cid, 0) + 1
    top_ids = sorted(employers, key=per_company.get, reverse=True)[:8]
    names = {c.id: c for c in db.query(Company).filter(Company.id.in_(top_ids)).all()} if top_ids else {}
    return {
        "jobs": len(rows),
        "companies": len(per_company),
        "cities": len(cities),
        "top_cities": [{"name": n, "count": c} for n, c in sorted(cities.values(), key=lambda x: -x[1])[:8]],
        "top_companies": [{"id": i, "name": names[i].name, "industry": names[i].industry or "", "verified": bool(names[i].verified), "jobs": per_company[i]}
                          for i in top_ids if i in names],
    }


def related_jobs(db, user, f: dict, sort: str) -> Optional[dict]:
    """No exact match: show the closest real jobs instead of an empty page, and say how the search was widened."""
    q, loc = f["q"], f["location"]
    tries = []
    if q and loc:
        tries.append((dict(f, location=""), f"No {q} jobs in {loc} yet. Showing {q} jobs in other cities."))
    words = [w for w in re.findall(r"[a-zA-Z+#.]{3,}", q) if w.lower() not in {"job", "jobs", "and", "the", "for", "developer", "engineer", "executive"}]
    if len(words) > 1 or (words and words[0].lower() != q.lower()):
        for w in words:
            tries.append((dict(f, q=w, location=""), f"No exact match for \"{q}\". Showing jobs for \"{w}\"."))
    if loc and (q or f["skills"]):
        tries.append((dict(f, q="", skills=[]), f"No exact match. Showing other jobs in {loc}."))
    tries.append(({k: (None if k in ("min_salary", "experience", "posted_within") else [] if k == "skills" else "") for k in f},
                  f"No jobs match \"{q or loc or ', '.join(f['skills'])}\" yet. Here are the latest jobs; turn on a job alert to hear when one is posted."))
    for g, note in tries:
        r = run_search(db, user, g, sort, 1, 10)
        if r["total"]:
            return {"note": note, "items": r["items"], "total": r["total"], "filters": g}
    return None


def pref_bonus(p, j) -> float:
    """Private candidate preferences nudge ranking (max +10)."""
    b = 0.0
    titles = [x.lower() for x in (p.pref_job_titles or [])]
    if titles and any(x in j.title.lower() for x in titles):
        b += 4
    if p.pref_work_modes and j.work_mode in p.pref_work_modes:
        b += 2
    if p.pref_job_types and j.job_type in p.pref_job_types:
        b += 1
    if p.pref_min_pay and (j.salary_max or 0) >= p.pref_min_pay:
        b += 2
    if p.pref_locations and any(l.lower() in (j.location or "").lower() for l in p.pref_locations):
        b += 1
    return b


DOMAINS = {
    "IT": r"software|developer|programm\w*|b\.?tech|m\.?tech|bca|mca|computer|cse|information technology|data (?:scien\w+|analy\w+|engineer\w*)|python|java|javascript|react|node|sql|web|front-?end|back-?end|full[- ]?stack|devops|cloud|aws|azure|android|ios|mobile app|qa|tester|testing|cyber|network|machine learning|coding|c\+\+|golang|php|django|flask|angular|ui/?ux|sde",
    "Finance": r"financ\w*|account\w*|audit\w*|tax\w*|banking|bank|b\.?com|m\.?com|\bca\b|cfa|mba finance|investment|equity|credit|loan|insurance|treasury|payroll|tally|gst|bookkeep\w*|economics",
    "Sales & Marketing": r"sales|marketing|marketer|digital marketer|seo|sem|brand\w*|digital marketing|content (?:writer|writing|marketing)|copywrit\w*|social media|business development|bdm?|bba|mba marketing|advertis\w*|growth|e-?commerce",
    "HR": r"\bhr\b|human resources?|recruit\w*|talent|payroll|people operations|hrbp|mba hr|staffing|onboarding",
    "Healthcare": r"nurs\w*|doctor|medical|pharma\w*|mbbs|bds|b\.?pharm|m\.?pharm|clinical|hospital|health\w*|physiotherap\w*|lab technician|dental",
    "Education": r"teach\w*|tutor|lecturer|professor|b\.?ed|m\.?ed|trainer|faculty|academic|curriculum|school",
    "Engineering": r"mechanical|civil|electrical|electronics|automobile|manufactur\w*|production|site engineer|cad|autocad|plant|maintenance|quality engineer|diploma in engineering|b\.?e\b",
    "Design & Media": r"graphic|designer|photoshop|illustrat\w*|video edit\w*|animation|journalis\w*|creative|fashion|interior",
    "Operations & Logistics": r"logistics|supply chain|warehouse|operations|procurement|inventory|dispatch|delivery|fleet|store manager",
    "Customer Support": r"customer (?:support|service|care)|call cent(?:er|re)|bpo|helpdesk|help desk|telecaller|back office",
    "Legal": r"legal|law|llb|llm|advocate|compliance|paralegal",
}
_DOMAIN_RE = {k: re.compile(r"\b(?:" + v + r")(?:\b|\s)", re.I) for k, v in DOMAINS.items()}


def domain_scores(*weighted) -> dict:
    """weighted = (text, weight) pairs. Returns {domain: score} for domains that matched."""
    out = {}
    for text, w in weighted:
        for name, rx in _DOMAIN_RE.items():
            hits = len({m.lower() for m in rx.findall(text or "")}) if text else 0
            if hits:
                out[name] = out.get(name, 0) + w * min(hits, 3)
    return out


def best_domain(scores: dict, min_score: int = 3) -> Optional[str]:
    if not scores:
        return None
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    if ranked[0][1] < min_score or (len(ranked) > 1 and ranked[0][1] == ranked[1][1]):
        return None
    return ranked[0][0]


def candidate_domain(p, skills) -> Optional[str]:
    """Main field of the candidate from roles, headline, degree and skills (roles weigh most)."""
    roles = " ".join([p.headline or "", " ".join(p.pref_job_titles or []),
                      " ".join(e.get("title", "") for e in (p.experience or []) if isinstance(e, dict))])
    edu = " ".join(f"{e.get('degree', '')} {e.get('institution', '')}" for e in (p.education or []) if isinstance(e, dict))
    return best_domain(domain_scores((roles, 3), (edu, 2), (" ".join(skills), 1), (p.summary or "", 1)))


def job_domain(j, job_skill_names) -> Optional[str]:
    co = j.company
    scores = domain_scores((j.title, 4), (" ".join(job_skill_names), 1), (getattr(co, "industry", "") or "", 1))
    if getattr(co, "sector", "") == "IT":
        scores["IT"] = scores.get("IT", 0) + 2
    return best_domain(scores, 2)


def domain_bonus(cand_domain: Optional[str], j, job_skill_names) -> float:
    """Same field as the candidate ranks first; a clearly different field is pushed down (not hidden)."""
    if not cand_domain:
        return 0.0
    jd = job_domain(j, job_skill_names)
    if jd is None:
        return 0.0
    return 12.0 if jd == cand_domain else -20.0

@router.get("/jobs/recommended")
def recommended(user: User = Depends(cand), db: Session = Depends(get_db)):
    p = get_profile(db, user)
    if not p.embedding:
        refresh_profile_embedding(p)
        db.commit()
    skills = pskills(p)
    saved, applied = user_flags(db, user)
    from app.insights import slow_company_ids

    slow_ids = set(slow_company_ids())
    hidden = {r[0] for r in db.query(JobDismissal.job_id).filter(JobDismissal.user_id == user.id)}
    out = []
    cand_dom = candidate_domain(p, skills)
    # Score the newest jobs, not the first rows in the table: recruiters' own posts on this portal always, plus the latest imported jobs.
    newest = (Job.posted_at.desc(), Job.id.desc())
    pool = {j.id: j for j in public_jobs(db).filter(or_(Job.source == "platform", Job.source == None)).order_by(*newest).limit(300).all()}  # noqa: E711
    for j in public_jobs(db).order_by(*newest).limit(400).all():
        pool.setdefault(j.id, j)
    for j in pool.values():
        if j.id in applied or j.id in hidden:
            continue
        js = jskills(j)
        m = ai.match(p, skills, j, js)
        slow = (j.company_id in slow_ids)
        m["score"] = round(max(1.0, min(99.0, m["score"] + pref_bonus(p, j) + domain_bonus(cand_dom, j, js) - (8 if slow else 0))), 1)
        out.append(job_dict(j, j.id in saved, False, m, full=False))
    out.sort(key=lambda d: -d["match"]["score"])
    return out[:12]


# Skills and roles people search for that are not tech (the AI vocabulary covers tech skills).
EXTRA_SKILLS = sorted({
    s.strip() for s in """accounting,tally,gst,excel,ms office,data entry,typing,bookkeeping,taxation,audit,payroll,banking,finance,insurance,sales,telecalling,
telesales,customer support,customer service,bpo,voice process,non voice process,retail,field sales,business development,marketing,digital marketing,
seo,sem,social media marketing,content writing,copywriting,email marketing,performance marketing,branding,hr,recruitment,talent acquisition,
human resources,training,communication,spoken english,graphic design,photoshop,illustrator,canva,video editing,premiere pro,after effects,animation,
ui design,ux design,figma,teaching,tutoring,nursing,pharmacy,lab technician,medical coding,front office,receptionist,hospitality,hotel management,
logistics,supply chain,warehouse,inventory,procurement,purchase,delivery,driving,mechanical engineering,civil engineering,electrical engineering,
electronics,autocad,solidworks,catia,quality control,production,maintenance,electrician,plumber,welding,fitter,cnc operator,machine operator,
technician,site engineer,project management,operations,administration,office assistant,back office,event management,interior design,
fashion design,cybersecurity,networking,ccna,system administration,technical support,cloud computing,salesforce,sap,erp,tableau,power bi""".split(",") if s.strip()})


@router.get("/jobs/suggest")
def suggest(q: str = Query("", max_length=50), db: Session = Depends(get_db)):
    """Autocomplete for the 'skill, job title or company' box: live job titles, then any known skill (tech and non-tech)."""
    q = q.strip().lower()
    if len(q) < 2:
        return []
    titles = [r[0] for r in db.query(Job.title).filter(Job.status == "published", func.lower(Job.title).like(f"%{q}%")).distinct().limit(4)]
    seen = {t.lower() for t in titles}
    skills = []
    pool = [r[0] for r in db.query(Skill.name).filter(Skill.name.like(f"%{q}%")).limit(20)] + list(ai.SKILL_LIST) + list(EXTRA_SKILLS)
    for name in sorted(set(pool), key=lambda n: (0 if n.startswith(q) else 1 if re.search(r"\b" + re.escape(q), n) else 2, len(n), n)):
        if q in name and name not in seen:
            seen.add(name)
            skills.append(name[:1].upper() + name[1:] if not name.isupper() else name)
        if len(skills) >= 8 - len(titles):
            break
    return [{"type": "title", "value": t} for t in titles] + [{"type": "skill", "value": s} for s in skills]


# Every Indian city/town + states/UTs (app/data/india_locations.json), most populous first. "Remote" is first.
INDIA_CITIES = json.loads((Path(__file__).resolve().parent.parent / "data" / "india_locations.json").read_text(encoding="utf-8"))


@router.get("/jobs/locations")
def location_suggest(q: str = Query("", max_length=50), db: Session = Depends(get_db)):
    """Location autocomplete: cities that have published jobs first (most jobs first), then well-known Indian cities."""
    q = q.strip().lower()
    rows = (db.query(Job.location, func.count(Job.id)).filter(Job.status == "published", Job.location != "")
            .group_by(func.lower(Job.location)).order_by(func.count(Job.id).desc()).all())
    seen, out = set(), []

    def add(name):
        name = name.strip()
        key = name.lower()
        if not name or key in seen or (q and q not in key):
            return
        seen.add(key)
        out.append(name[:1].upper() + name[1:])

    for loc, _ in rows:  # cities that already have jobs on the portal
        city = loc.strip().lower()
        add(next((c for c in INDIA_CITIES if c.split(",")[0].lower() == city), loc))
    for c in INDIA_CITIES:
        add(c)
    if q:  # "del" -> Delhi first, then words starting with it (New Delhi), then the rest
        out.sort(key=lambda n: 0 if n.lower().startswith(q) else 1 if re.search(r"\b" + re.escape(q), n.lower()) else 2)
    return out[:10]


@router.get("/jobs/{job_id}/jd-file")
def jd_file(job_id: int, download: bool = False, db: Session = Depends(get_db)):
    """The JD file the recruiter uploaded, for anyone who can see the published job. PDFs open in the browser."""
    import os

    from fastapi.responses import FileResponse

    from app.core import settings

    j = db.get(Job, job_id)
    if not j or not j.jd_file or j.status != "published" or j.company.status != "approved":
        raise HTTPException(404, "No JD file for this job")
    path = os.path.join(settings.UPLOAD_DIR, "jd", os.path.basename(j.jd_file))
    if not os.path.exists(path):
        raise HTTPException(404, "No JD file for this job")
    pdf = path.endswith(".pdf")
    name = j.jd_file_name or f"JD-{j.id}.{'pdf' if pdf else 'docx'}"
    r = FileResponse(path, filename=name, content_disposition_type="inline" if pdf and not download else "attachment",
                     media_type="application/pdf" if pdf else "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    r.headers["X-Frame-Options"] = "SAMEORIGIN"  # lets the job page show the PDF in a frame
    r.headers["Cache-Control"] = "public, max-age=300"
    return r


@router.get("/jobs/{job_id}")
def job_detail(job_id: int, user=Depends(optional_user), db: Session = Depends(get_db)):
    j = db.get(Job, job_id)
    owner = user and (user.role == "admin" or (user.role == "recruiter" and j and j.company.owner_id == user.id))
    visible = j and j.status == "published" and j.company.status == "approved"
    if not j or not (visible or owner):
        raise HTTPException(404, "Job not found")
    if not owner:
        j.views += 1
        db.commit()
    saved, applied = user_flags(db, user)
    m = None
    if user and user.role == "candidate":
        p = get_profile(db, user)
        if p.skills:
            m = ai.match(p, pskills(p), j, jskills(j))
    d = job_dict(j, j.id in saved, j.id in applied, m)
    similar = (public_jobs(db).filter(Job.id != j.id).filter(or_(Job.title.like(f"%{j.title.split()[0]}%"), Job.company_id == j.company_id)).order_by(Job.posted_at.desc(), Job.id.desc()).limit(4).all())
    d["similar"] = [job_dict(s, full=False) for s in similar]
    return d


class ApplyIn(BaseModel):
    resume_id: Optional[int] = None
    cover_note: str = Field(default="", max_length=2000)


def apply_quota(db: Session, user: User) -> dict:
    """Quality gate + daily cap. Keeps spam applications down and gives recruiters better applicants."""
    from app.services import completeness

    p = get_profile(db, user)
    has_resume = db.query(Resume).filter(Resume.user_id == user.id).count() > 0
    pct = completeness(p, user, has_resume)["percent"]
    reasons = []
    if pct < settings.MIN_PROFILE_TO_APPLY:
        reasons.append(f"Complete at least {settings.MIN_PROFILE_TO_APPLY}% of your profile (now {pct}%)")
    if len(p.skills) < 3:
        reasons.append("Add at least 3 skills")
    used = db.query(Application).filter(Application.candidate_id == user.id, Application.created_at >= datetime.utcnow() - timedelta(hours=24)).count()
    limit = settings.DAILY_APPLY_LIMIT
    return {"limit": limit, "used": used, "remaining": max(0, limit - used), "profile_percent": pct,
            "can_apply": not reasons and used < limit, "gate_reasons": reasons}


def do_apply(db: Session, user: User, job_id: int, resume_id: Optional[int] = None, cover_note: str = "") -> Application:
    j = db.get(Job, job_id)
    if not j or j.status != "published" or j.company.status != "approved":
        raise HTTPException(404, "Job not found or no longer accepting applications")
    if (j.source or "platform") != "platform":
        raise HTTPException(400, f"Apply for this job on {j.company.name}'s careers page using the 'Apply on company site' button.")
    if j.expires_at and j.expires_at < datetime.utcnow():
        raise HTTPException(400, "This job has expired")
    if db.query(Application).filter(Application.job_id == job_id, Application.candidate_id == user.id).first():
        raise HTTPException(409, "You have already applied to this job")
    q = apply_quota(db, user)
    if q["gate_reasons"]:
        raise HTTPException(403, "Before applying: " + "; ".join(q["gate_reasons"]))
    if q["used"] >= q["limit"]:
        raise HTTPException(429, f"Daily limit reached ({q['limit']} applications per 24 hours). Pick the jobs you like most and try again tomorrow.")
    rid = resume_id
    if rid:
        r = db.get(Resume, rid)
        if not r or r.user_id != user.id:
            raise HTTPException(400, "Invalid resume")
    else:
        r = db.query(Resume).filter(Resume.user_id == user.id).order_by(Resume.id.desc()).first()
        rid = r.id if r else None
    p = get_profile(db, user)
    m = ai.match(p, pskills(p), j, jskills(j))
    ref = (db.query(ReferralRequest).filter(ReferralRequest.job_id == job_id, ReferralRequest.requester_id == user.id, ReferralRequest.status == "accepted").first())
    a = Application(job_id=job_id, candidate_id=user.id, resume_id=rid, cover_note=cover_note, match_score=m["score"], match_reason=m["reason"],
                    referred_by=ref.referrer_id if ref else None)
    db.add(a)
    db.flush()
    db.add(ApplicationStatusHistory(application_id=a.id, from_status=None, to_status="Applied", changed_by=user.id))
    notify(db, j.company.owner_id, f"New application: {j.title}", f"{user.name} applied ({m['score']}% match)", f"/recruiter/jobs/{j.id}/pipeline", "application", email=True)
    notify(db, user.id, f"Applied to {j.title}", f"at {j.company.name}", "/applications", "application")
    return a


@router.get("/applications/quota")
def quota(user: User = Depends(cand), db: Session = Depends(get_db)):
    return apply_quota(db, user)


@router.get("/jobs/{job_id}/gap-plan")
def job_gap_plan(job_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    """Why this match score, and what adding the missing skills would do, with free learning links."""
    from app.insights import gap_plan

    j = db.get(Job, job_id)
    if not j or j.status != "published":
        raise HTTPException(404, "Job not found")
    p = get_profile(db, user)
    return gap_plan(p, pskills(p), j, jskills(j))


@router.post("/jobs/{job_id}/apply")
def apply(job_id: int, body: ApplyIn = ApplyIn(), user: User = Depends(cand), db: Session = Depends(get_db)):
    a = do_apply(db, user, job_id, body.resume_id, body.cover_note)
    db.query(ApplicationDraft).filter(ApplicationDraft.user_id == user.id, ApplicationDraft.job_id == job_id).delete()
    j = a.job
    db.commit()
    return {"id": a.id, "status": a.status, "match_score": a.match_score}




@router.post("/jobs/{job_id}/save")
def save_job(job_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    if not db.get(Job, job_id):
        raise HTTPException(404, "Job not found")
    if not db.query(SavedJob).filter(SavedJob.user_id == user.id, SavedJob.job_id == job_id).first():
        db.add(SavedJob(user_id=user.id, job_id=job_id))
        db.commit()
    return {"saved": True}


@router.delete("/jobs/{job_id}/save")
def unsave_job(job_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    db.query(SavedJob).filter(SavedJob.user_id == user.id, SavedJob.job_id == job_id).delete()
    db.commit()
    return {"saved": False}


@router.get("/saved")
def saved_jobs(user: User = Depends(cand), db: Session = Depends(get_db)):
    rows = db.query(SavedJob).filter(SavedJob.user_id == user.id).order_by(SavedJob.id.desc()).all()
    return [job_dict(r.job, True, False, full=False) for r in rows]


@router.get("/applications")
def my_applications(user: User = Depends(cand), db: Session = Depends(get_db)):
    rows = db.query(Application).filter(Application.candidate_id == user.id).order_by(Application.id.desc()).all()
    out = []
    for a in rows:
        hist = db.query(ApplicationStatusHistory).filter(ApplicationStatusHistory.application_id == a.id).order_by(ApplicationStatusHistory.id).all()
        out.append({"id": a.id, "status": a.status, "applied_at": a.created_at, "updated_at": a.updated_at, "match_score": a.match_score,
                    "match_reason": a.match_reason, "reject_reason": a.reject_reason, "feedback": a.feedback, "referred": bool(a.referred_by), "job": job_dict(a.job, full=False),
                    "history": [{"status": h.to_status, "at": h.changed_at} for h in hist]})
    return out


class DraftIn(BaseModel):
    cover_note: str = Field(default="", max_length=2000)
    resume_id: Optional[int] = None


@router.get("/drafts")
def my_drafts(user: User = Depends(cand), db: Session = Depends(get_db)):
    rows = db.query(ApplicationDraft).filter(ApplicationDraft.user_id == user.id).order_by(ApplicationDraft.updated_at.desc()).all()
    return [{"id": d.id, "cover_note": d.cover_note, "updated_at": d.updated_at, "job": job_dict(d.job, full=False)}
            for d in rows if d.job and d.job.status == "published"]


@router.get("/jobs/{job_id}/draft")
def get_draft(job_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    d = db.query(ApplicationDraft).filter(ApplicationDraft.user_id == user.id, ApplicationDraft.job_id == job_id).first()
    return {"draft": {"cover_note": d.cover_note, "resume_id": d.resume_id, "updated_at": d.updated_at} if d else None}


@router.put("/jobs/{job_id}/draft")
def save_draft(job_id: int, body: DraftIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    j = db.get(Job, job_id)
    if not j or j.status != "published":
        raise HTTPException(404, "Job not found")
    if db.query(Application).filter(Application.job_id == job_id, Application.candidate_id == user.id).first():
        raise HTTPException(409, "You have already applied to this job")
    if not body.cover_note.strip():
        raise HTTPException(400, "Write something before saving a draft")
    d = db.query(ApplicationDraft).filter(ApplicationDraft.user_id == user.id, ApplicationDraft.job_id == job_id).first()
    if not d:
        d = ApplicationDraft(user_id=user.id, job_id=job_id)
        db.add(d)
    d.cover_note, d.resume_id, d.updated_at = body.cover_note, body.resume_id, datetime.utcnow()
    db.commit()
    return {"ok": True}


@router.delete("/jobs/{job_id}/draft")
def delete_draft(job_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    db.query(ApplicationDraft).filter(ApplicationDraft.user_id == user.id, ApplicationDraft.job_id == job_id).delete()
    db.commit()
    return {"ok": True}


@router.delete("/applications/{app_id}")
def withdraw(app_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    a = db.get(Application, app_id)
    if not a or a.candidate_id != user.id:
        raise HTTPException(404, "Application not found")
    if a.status not in ("Applied", "Viewed"):
        raise HTTPException(400, "You can only withdraw before shortlisting")
    from app.routers.placements import Placement
    if db.get(Placement, a.id):
        raise HTTPException(409, "Contact support to withdraw an application with a placement record.")
    db.query(ApplicationStatusHistory).filter(ApplicationStatusHistory.application_id == a.id).delete()
    db.delete(a)
    db.commit()
    return {"ok": True}


@router.post("/jobs/{job_id}/dismiss")
def dismiss_job(job_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    """"Not interested": hide this job from search and recommendations."""
    if not db.get(Job, job_id):
        raise HTTPException(404, "Job not found")
    if not db.query(JobDismissal).filter(JobDismissal.user_id == user.id, JobDismissal.job_id == job_id).first():
        db.add(JobDismissal(user_id=user.id, job_id=job_id))
        db.commit()
    return {"dismissed": True}


@router.delete("/jobs/{job_id}/dismiss")
def undismiss_job(job_id: int, user: User = Depends(cand), db: Session = Depends(get_db)):
    db.query(JobDismissal).filter(JobDismissal.user_id == user.id, JobDismissal.job_id == job_id).delete()
    db.commit()
    return {"dismissed": False}
