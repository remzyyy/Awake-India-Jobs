"""Tailored assessments: pick the questions from the job description (JD) and the candidate's resume.

The skills named in the JD and in the resume are mapped to the subjects of the question bank. Subjects the job needs AND the
resume claims get the most questions (the test checks what the candidate says they can do for this job), subjects the job
needs but the resume does not show come next, and the resume alone decides only when there is no job. When OPENAI_API_KEY
is set, up to a third of the test is written by the LLM from the JD and the resume (projects, tools, experience); without
it, or if the LLM fails, every question comes from the bank.
"""
import re
from typing import Dict, List, Optional

from app import ai
from app.assessment_bank import ROLES, SUBJECTS

# skill (as ai.extract_skills returns it) -> bank subject
SKILL_SUBJECT = {
    "html": "html-css", "css": "html-css", "tailwind": "html-css", "sass": "html-css", "bootstrap": "html-css", "figma": "html-css",
    "ui": "html-css", "ux": "html-css", "ui ux": "html-css",
    "javascript": "javascript", "typescript": "javascript", "node.js": "javascript", "express": "javascript", "nestjs": "javascript",
    "angular": "javascript", "vue": "javascript",
    "react": "react", "redux": "react", "next.js": "react", "react native": "react",
    "python": "python", "django": "python", "flask": "python", "fastapi": "python",
    "java": "java", "spring boot": "java", "kotlin": "java", "android": "java", "scala": "java",
    "sql": "sql", "mysql": "sql", "postgresql": "sql", "oracle": "sql", "sqlite": "sql", "nosql": "sql", "mongodb": "sql", "redis": "sql",
    "git": "git", "github": "git",
    "rest": "rest-api", "api": "rest-api", "graphql": "rest-api", "microservices": "rest-api",
    "linux": "linux", "bash": "linux",
    "docker": "cloud-devops", "kubernetes": "cloud-devops", "aws": "cloud-devops", "azure": "cloud-devops", "gcp": "cloud-devops",
    "terraform": "cloud-devops", "jenkins": "cloud-devops", "ci/cd": "cloud-devops", "devops": "cloud-devops", "mlops": "cloud-devops",
    "selenium": "testing", "testing": "testing", "qa": "testing", "automation": "testing", "manual testing": "testing", "junit": "testing",
    "pytest": "testing", "cypress": "testing", "playwright": "testing",
    "data analysis": "data-analysis", "pandas": "data-analysis", "numpy": "data-analysis", "tableau": "data-analysis",
    "power bi": "data-analysis", "statistics": "data-analysis",
    "machine learning": "machine-learning", "deep learning": "machine-learning", "nlp": "machine-learning", "data science": "machine-learning",
    "computer vision": "machine-learning", "tensorflow": "machine-learning", "pytorch": "machine-learning", "keras": "machine-learning",
    "scikit-learn": "machine-learning",
    "cybersecurity": "networking-security", "networking": "networking-security",
    "c++": "dsa", "c#": "dsa", "go": "dsa",
    "excel": "excel-office",
    "sales": "sales", "marketing": "digital-marketing", "digital marketing": "digital-marketing", "seo": "digital-marketing",
    "content writing": "communication", "communication": "communication",
    "accounting": "accounting", "tally": "accounting", "gst": "accounting", "finance": "accounting",
    "recruitment": "hr", "hr": "hr", "customer support": "customer-support",
}
# phrases ai.extract_skills does not know
EXTRA = [
    (r"data structures?|algorithms?|\bdsa\b|problem[- ]solving|competitive programming|leetcode", "dsa"),
    (r"aptitude|logical reasoning|quantitative|numerical ability", "aptitude"),
    (r"ms office|microsoft office|powerpoint|ms word|google sheets|spreadsheet|data entry|vlookup", "excel-office"),
    (r"\bhttp\b|web services?|postman|\bjson\b", "rest-api"),
    (r"shell scripting|unix", "linux"),
    (r"version control|bitbucket|gitlab", "git"),
    (r"test cases?|bug tracking|regression|sdet", "testing"),
    (r"penetration|vulnerability|firewall|\bsoc\b|tcp/ip|\bdns\b", "networking-security"),
    (r"business development|lead generation|cold calling|telesales|negotiation", "sales"),
    (r"social media|google ads|ppc|\bsem\b", "digital-marketing"),
    (r"bookkeeping|balance sheet|accounts payable|tds", "accounting"),
    (r"talent acquisition|onboarding|payroll|human resources", "hr"),
    (r"customer service|call cent(er|re)|\bbpo\b|helpdesk|voice process|chat process", "customer-support"),
    (r"spoken english|written communication|verbal communication|email writing", "communication"),
]
MAX_SUBJECTS = 5
MIN_PER_SUBJECT = 2


def subject_hits(text: str, skills=()) -> Dict[str, List[str]]:
    """subject id -> the skills (or phrases) in the text that point to it."""
    found = list(dict.fromkeys([ai.norm_skill(s) for s in skills if s] + ai.extract_skills(text or "")))
    out: Dict[str, List[str]] = {}
    for s in found:
        sid = SKILL_SUBJECT.get(s)
        if sid and s not in out.setdefault(sid, []):
            out[sid].append(s)
    low = (text or "").lower()
    for pat, sid in EXTRA:
        m = re.search(pat, low)
        if m and m.group(0) not in out.setdefault(sid, []):
            out[sid].append(m.group(0))
    return {k: v for k, v in out.items() if v}


def role_subjects(title: str) -> List[str]:
    """Subjects of the bank role whose name or keywords best match a job title or headline (used when no skill is found)."""
    words = [w for w in re.sub(r"[^a-z0-9+# ]", " ", (title or "").lower()).split() if len(w) > 1]
    best, score = None, 0
    for r in ROLES:
        hay = f" {r['name'].lower()} {r.get('keywords', '').lower()} "
        s = sum(1 for w in words if f" {w} " in hay)
        if s > score:
            best, score = r, s
    return list((best or next(r for r in ROLES if r["id"] == "general"))["subjects"])


def resume_text(profile, resume) -> str:
    parts = []
    if profile is not None:
        parts += [profile.headline or "", profile.summary or ""]
        parts += [f"{e.get('title', '')} {e.get('description', '')}" for e in (profile.experience or [])]
        parts += [f"{p.get('title', '')} {p.get('description', '')} {p.get('language', '')}" for p in (profile.projects or [])]
    if resume is not None:
        parts.append(resume.text or "")
    return "\n".join(p for p in parts if p)


def resume_skills(profile, resume) -> List[str]:
    skills = [cs.skill.name for cs in profile.skills] if profile is not None else []
    if resume is not None and isinstance(resume.parsed, dict):
        skills += [s for s in (resume.parsed.get("skills") or []) if isinstance(s, str)]
    return skills


def plan(job=None, jd_text: str = "", job_skills=(), cv_text: str = "", cv_skills=()) -> dict:
    """Which subjects the test covers and how many questions each gets.

    Returns {"subjects": [{id, name, count, why, jd, resume}], "jd_skills": [...], "resume_skills": [...]}.
    """
    jd = subject_hits(jd_text, job_skills) if job is not None else {}
    cv = subject_hits(cv_text, cv_skills)
    weights: Dict[str, float] = {}
    if jd:
        for sid, hits in jd.items():
            weights[sid] = 2 + min(len(hits), 3) + (3 if sid in cv else 0)  # the job needs it; more if the resume claims it too
    elif job is not None:
        for i, sid in enumerate(role_subjects(job.title)):  # no skill in the JD: use the bank role closest to the job title
            weights[sid] = 3 - i * 0.3 + (2 if sid in cv else 0)
    elif cv:
        for sid, hits in cv.items():
            weights[sid] = 2 + min(len(hits), 3)
    else:
        title = cv_text.strip().split("\n")[0] if cv_text else ""
        for i, sid in enumerate(role_subjects(title)):
            weights[sid] = 3 - i * 0.3
    top = sorted(weights.items(), key=lambda kv: -kv[1])[:MAX_SUBJECTS]
    subjects = []
    for sid, w in top:
        in_jd, in_cv = jd.get(sid, []), cv.get(sid, [])
        why = ("In the job and on your resume" if in_jd and in_cv else "Needed for the job" if in_jd or job is not None
               else "On your resume")
        subjects.append({"id": sid, "name": SUBJECTS[sid]["name"], "weight": w, "why": why, "jd": in_jd, "resume": in_cv})
    return {"subjects": subjects, "jd_skills": sorted({s for v in jd.values() for s in v}), "resume_skills": sorted({s for v in cv.values() for s in v})}


def allocate(subjects: list, n: int) -> Dict[str, int]:
    """Split n questions over the subjects by weight, at least MIN_PER_SUBJECT each (fewer subjects if n is too small)."""
    subjects = subjects[: max(1, n // MIN_PER_SUBJECT)]
    alloc = {s["id"]: MIN_PER_SUBJECT for s in subjects}
    w = {s["id"]: s["weight"] for s in subjects}
    while sum(alloc.values()) > n:
        sid = min((k for k in alloc if alloc[k] > 1), key=lambda k: w[k] / alloc[k])
        alloc[sid] -= 1
    while sum(alloc.values()) < n:
        sid = max(alloc, key=lambda k: w[k] / alloc[k])
        alloc[sid] += 1
    return alloc


def llm_questions(job_title: str, jd_text: str, cv_text: str, skills: list, n: int) -> List[dict]:
    """Questions written for this job and this resume. [] when no LLM is set up or the answer does not validate."""
    if n <= 0 or not skills:
        return []
    data = ai._llm_json(
        "You write fair multiple-choice skill-test questions for job candidates. Return JSON {\"questions\": [{\"skill\", \"text\", "
        "\"options\" (exactly 4 short strings), \"answer\" (index 0-3 of the one correct option), \"explain\" (2-3 short sentences under 400 characters explaining the rule, why the correct answer fits, and a concrete example or common mistake. Refer to answers by content, never option letters)}]}. "
        "Each question tests practical knowledge of one skill that the job needs, set in the kind of work the candidate's resume "
        "describes (their projects, tools and experience). Exactly one option is correct. Never ask about the candidate's personal "
        "details, employer names or anything only they could know; never reveal the answer in the question.",
        f"Write {n} questions.\nSkills to test: {', '.join(skills[:12])}\n\nJOB: {job_title}\n{(jd_text or '')[:4000]}\n\n"
        f"CANDIDATE RESUME:\n{(cv_text or '')[:5000]}",
    )
    out, seen = [], set()
    for q in (data or {}).get("questions") or []:
        try:
            text, opts, ans = str(q["text"]).strip(), [str(o).strip() for o in q["options"]], int(q["answer"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (10 <= len(text) <= 400) or len(opts) != 4 or len(set(o.lower() for o in opts)) != 4 or not all(0 < len(o) <= 200 for o in opts):
            continue
        if not 0 <= ans < 4 or text.lower() in seen:
            continue
        seen.add(text.lower())
        skill = str(q.get("skill") or "").strip()[:40] or "Job skills"
        out.append({"id": f"gen-{len(out) + 1}", "subject": None, "topic": skill.lower(), "topic_name": skill[:1].upper() + skill[1:],
                    "text": text, "options": opts, "answer": ans, "explain": str(q.get("explain") or "").strip()[:400]})
        if len(out) >= n:
            break
    return out


def job_label(job) -> str:
    company = getattr(getattr(job, "company", None), "name", "") or ""
    return f"{job.title} at {company}" if company else job.title


def find_resume(db, user_id: int) -> Optional[object]:
    from app.models import Resume

    return db.query(Resume).filter(Resume.user_id == user_id).order_by(Resume.id.desc()).first()
