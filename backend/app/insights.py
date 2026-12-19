"""Trust and career features: employer response stats, rejection tips, match explainer + gap plan,
roadmap, Hinglish voice profile, GitHub project score. Everything works offline; an optional LLM only polishes text."""
import io
import math
import re
import time
from collections import Counter
from datetime import datetime, timedelta
from typing import Optional

import httpx
from sqlalchemy import func

from app import ai
from app.core import SessionLocal, settings
from app.models import Application, ApplicationStatusHistory, Job


def now_ist() -> datetime:
    """Interview times are stored as naive IST."""
    return datetime.utcnow() + timedelta(hours=5, minutes=30)


# ---------------------------------------------------------------------------------------------
# 1. Employer response score / ghosting tracker
# ---------------------------------------------------------------------------------------------
_RS = {"at": 0.0, "data": {}}
MIN_SAMPLE = 3  # applications needed before we show a score


def invalidate_response_stats():
    _RS["at"] = 0.0


def response_stats() -> dict:
    """company_id -> {avg_reply_days, response_rate, sample, ghosted, slow}.
    An application counts once it got any reply, or is 3+ days old. Ghosted = no reply after 14 days."""
    if time.time() - _RS["at"] < 30:
        return _RS["data"]
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        first_reply = {
            aid: ts for aid, ts in db.query(ApplicationStatusHistory.application_id, func.min(ApplicationStatusHistory.changed_at))
            .filter(ApplicationStatusHistory.from_status.isnot(None)).group_by(ApplicationStatusHistory.application_id).all()
        }
        per = {}
        rows = db.query(Application.id, Application.created_at, Job.company_id).join(Job, Job.id == Application.job_id).all()
        for aid, created, cid in rows:
            s = per.setdefault(cid, {"eligible": 0, "replied": 0, "days": [], "ghosted": 0})
            age = (now - created).total_seconds() / 86400
            if aid in first_reply:
                s["eligible"] += 1
                s["replied"] += 1
                s["days"].append(max(0.0, (first_reply[aid] - created).total_seconds() / 86400))
            elif age >= 3:
                s["eligible"] += 1
                if age >= 14:
                    s["ghosted"] += 1
        out = {}
        for cid, s in per.items():
            if s["eligible"] < MIN_SAMPLE:
                continue
            rate = round(100 * s["replied"] / s["eligible"])
            avg = round(sum(s["days"]) / len(s["days"]), 1) if s["days"] else None
            out[cid] = {"avg_reply_days": avg, "response_rate": rate, "sample": s["eligible"], "ghosted": s["ghosted"],
                        "slow": s["eligible"] >= 5 and (rate < 50 or (avg is not None and avg > 10))}
        _RS["data"], _RS["at"] = out, time.time()
        return out
    finally:
        db.close()


def stats_for(company_id: int) -> Optional[dict]:
    return response_stats().get(company_id)


def slow_company_ids() -> list:
    return [cid for cid, s in response_stats().items() if s["slow"]]


# ---------------------------------------------------------------------------------------------
# 2. Learning links, gap plan, explainer
# ---------------------------------------------------------------------------------------------
DOCS = {
    "python": ("Python official tutorial", "https://docs.python.org/3/tutorial/"),
    "javascript": ("The Modern JavaScript Tutorial", "https://javascript.info/"),
    "typescript": ("TypeScript Handbook", "https://www.typescriptlang.org/docs/handbook/intro.html"),
    "react": ("React: Learn", "https://react.dev/learn"),
    "node.js": ("Node.js: Learn", "https://nodejs.org/en/learn"),
    "docker": ("Docker: Get started", "https://docs.docker.com/get-started/"),
    "kubernetes": ("Kubernetes Basics", "https://kubernetes.io/docs/tutorials/kubernetes-basics/"),
    "git": ("Pro Git book (free)", "https://git-scm.com/book/en/v2"),
    "sql": ("SQLBolt interactive lessons", "https://sqlbolt.com/"),
    "postgresql": ("PostgreSQL Tutorial", "https://www.postgresqltutorial.com/"),
    "mysql": ("MySQL Tutorial", "https://www.mysqltutorial.org/"),
    "mongodb": ("MongoDB University (free)", "https://learn.mongodb.com/"),
    "redis": ("Redis University (free)", "https://university.redis.io/"),
    "fastapi": ("FastAPI tutorial", "https://fastapi.tiangolo.com/tutorial/"),
    "django": ("Django: Write your first app", "https://docs.djangoproject.com/en/stable/intro/tutorial01/"),
    "flask": ("Flask quickstart", "https://flask.palletsprojects.com/en/stable/quickstart/"),
    "html": ("MDN: Learn web development", "https://developer.mozilla.org/en-US/docs/Learn"),
    "css": ("MDN: Learn CSS", "https://developer.mozilla.org/en-US/docs/Learn/CSS"),
    "java": ("Learn Java (dev.java)", "https://dev.java/learn/"),
    "spring boot": ("Spring guides", "https://spring.io/guides"),
    "machine learning": ("Kaggle Learn (free)", "https://www.kaggle.com/learn"),
    "pandas": ("Kaggle: Pandas", "https://www.kaggle.com/learn/pandas"),
    "tensorflow": ("TensorFlow tutorials", "https://www.tensorflow.org/tutorials"),
    "pytorch": ("PyTorch tutorials", "https://pytorch.org/tutorials/"),
    "linux": ("Linux Journey", "https://linuxjourney.com/"),
    "terraform": ("HashiCorp Terraform tutorials", "https://developer.hashicorp.com/terraform/tutorials"),
    "aws": ("AWS Skill Builder (free tier)", "https://skillbuilder.aws/"),
    "flutter": ("Flutter codelabs", "https://docs.flutter.dev/codelabs"),
    "kotlin": ("Kotlin docs", "https://kotlinlang.org/docs/getting-started.html"),
    "angular": ("Angular tutorials", "https://angular.dev/tutorials"),
    "vue": ("Vue tutorial", "https://vuejs.org/tutorial/"),
    "graphql": ("Learn GraphQL", "https://graphql.org/learn/"),
    "excel": ("Microsoft Excel training", "https://support.microsoft.com/en-us/excel"),
    "tableau": ("Tableau free training videos", "https://www.tableau.com/learn/training"),
    "power bi": ("Microsoft Learn: Power BI", "https://learn.microsoft.com/en-us/training/powerplatform/power-bi"),
    "selenium": ("Selenium documentation", "https://www.selenium.dev/documentation/"),
    "pytest": ("pytest docs", "https://docs.pytest.org/en/stable/getting-started.html"),
    "jenkins": ("Jenkins tutorials", "https://www.jenkins.io/doc/tutorials/"),
    "figma": ("Figma learn design", "https://www.figma.com/resources/learn-design/"),
    "seo": ("Google SEO starter guide", "https://developers.google.com/search/docs/fundamentals/seo-starter-guide"),
    "rest": ("RESTful API tutorial", "https://restfulapi.net/"),
    "microservices": ("microservices.io patterns", "https://microservices.io/patterns/index.html"),
    "kafka": ("Apache Kafka quickstart", "https://kafka.apache.org/quickstart"),
}


def resources(skill: str) -> list:
    """Free resources: an official doc/course when we know one, plus a YouTube search as a fallback."""
    out = []
    if skill in DOCS:
        t, u = DOCS[skill]
        out.append({"title": t, "url": u, "free": True})
    q = skill.replace(" ", "+")
    out.append({"title": f"Free {skill} tutorials on YouTube", "url": f"https://www.youtube.com/results?search_query=learn+{q}+full+course+for+beginners", "free": True})
    return out


def gap_plan(profile, cand_skills: list, job, job_skills: list) -> dict:
    base = ai.match(profile, cand_skills, job, job_skills)
    cur, score, steps = list(cand_skills), base["score"], []
    for skill in base["missing"][:3]:
        cur.append(skill)
        m = ai.match(profile, cur, job, job_skills)
        after = max(m["score"], score)
        steps.append({"skill": skill, "score_after": after, "gain": round(after - score, 1), "resources": resources(skill)})
        score = after
    return {"score": base["score"], "projected": score, "matched": base["matched"], "missing": base["missing"], "breakdown": base["breakdown"],
            "reason": base["reason"], "steps": steps}


# ---------------------------------------------------------------------------------------------
# 3. Rejection feedback
# ---------------------------------------------------------------------------------------------
REASONS = {"skills": "Skills did not match", "experience": "Not enough experience", "position_filled": "Position already filled", "other": "Other"}


def rejection_feedback(reason: str, m: dict, job, profile, similar_titles: list) -> str:
    missing = m.get("missing", [])[:3]
    if reason == "skills":
        if missing:
            tip = (f"This role asked for {', '.join(missing)}, which are not on your profile yet. Build one small project using {missing[0]}, "
                   f"put it on GitHub and add it to your resume. Then apply again to similar roles.")
        else:
            tip = "Your skills list looked close, but the recruiter wanted stronger proof. Add 1-2 projects with results (numbers, links) to your resume."
    elif reason == "experience":
        have = profile.experience_years or 0
        tip = (f"This job needs {job.exp_min:g}+ years and your profile shows {have:g}. Look at roles asking for up to {max(have + 1, 1):g} years, "
               f"and use internships or projects to show real work.")
    elif reason == "position_filled":
        tip = "The position was filled. This is not a comment on your profile. "
        tip += f"Similar open roles: {', '.join(similar_titles[:2])}." if similar_titles else "Keep your alert on so you hear first about new openings."
    else:
        tip = "The recruiter chose to move ahead with other profiles. Keep your resume updated and apply to roles with a higher match score."
    llm = ai._llm_json("Rewrite as a kind, specific 2-3 sentence improvement tip for a job candidate. Return JSON {tip: string}.", tip)
    return (llm or {}).get("tip") or tip


# ---------------------------------------------------------------------------------------------
# 4. Career roadmap (6 months)
# ---------------------------------------------------------------------------------------------
_LEVEL = [("lead", 8), ("principal", 8), ("senior", 5), ("sr", 5), ("mid", 3), ("junior", 1), ("jr", 1), ("intern", 0), ("fresher", 0)]


def roadmap_keys(target: str) -> list:
    """Title words that identify jobs for a roadmap target (also used to pre-filter jobs in SQL)."""
    words = [w for w in re.findall(r"[a-z+#.]+", target.lower()) if w not in {w for w, _ in _LEVEL} and w not in {"engineer", "developer", "of", "the"}]
    return words or re.findall(r"[a-z]+", target.lower())


def build_roadmap(profile, cand_skills: list, target: str, jobs: list, jskills_fn, ctx: dict) -> dict:
    key = roadmap_keys(target)
    related = [j for j in jobs if any(k in j.title.lower() for k in key)] or jobs[:10]
    cnt = Counter(s for j in related for s in jskills_fn(j))
    need = [s for s, _ in cnt.most_common(12)]
    have = {ai.norm_skill(s) for s in cand_skills}
    missing = [s for s in need if s not in have]
    level_years = next((y for w, y in _LEVEL if w in target.lower()), None)
    if level_years is None and related:
        level_years = round(sum(j.exp_min or 0 for j in related) / len(related))
    years = profile.experience_years or 0
    gap_years = max(0.0, (level_years or 0) - years)
    avg_match = round(sum(ai.match(profile, list(have), j, jskills_fn(j))["score"] for j in related[:8]) / max(1, len(related[:8])), 1)
    ms = missing[:4] + [None] * (4 - len(missing[:4]))
    months = []

    def add(n, title, tasks, res=None):
        months.append({"month": n, "title": title, "tasks": tasks, "resources": res or []})

    if ms[0]:
        add(1, f"Learn {ms[0]}", [f"Finish a beginner course in {ms[0]} (about 6-8 hours a week)", f"Build a tiny practice project with {ms[0]}", "Update your headline to mention your target role"], resources(ms[0]))
    else:
        add(1, "Sharpen the basics", ["Revise your strongest skill and write 3 short notes on what you learned", "Update your headline to mention your target role"])
    if ms[1]:
        add(2, f"Add {ms[1]}", [f"Learn {ms[1]} and use it in your project from month 1", "Push the code to GitHub with a clear README"], resources(ms[1]))
    else:
        add(2, "Go deeper", ["Pick one real problem and build a complete app for it", "Push the code to GitHub with a clear README"])
    add(3, "Build a portfolio project" + (f" with {', '.join(s for s in ms[:3] if s)}" if any(ms[:3]) else ""),
        ["Build one project a recruiter can open and try (deployed link)", "Connect GitHub on your Awake profile to get the Verified skills badge",
         "Add the project, with results, to your resume"], resources(ms[2]) if ms[2] else [])
    add(4, "Interview preparation", ["Practise 3 coding or role problems a week", "Do 2 mock interviews with friends or seniors", f"Learn the basics of {ms[3]}" if ms[3] else "Prepare short stories of your best work"],
        resources(ms[3]) if ms[3] else [])
    add(5, "Apply with referrals", [f"Apply to {settings.DAILY_APPLY_LIMIT} well-matched jobs a week (aim for 70%+ match)", "Ask alumni at your target companies for referrals", "Set a job alert for your target role"])
    add(6, "Interviews and offer", ["Schedule interviews and confirm slots quickly", "Check the salary benchmark before negotiating", "Compare offers on growth, not only pay"])
    note = None
    if gap_years > 0:
        note = (f"{target} usually needs {level_years:g}+ years and you have {years:g}. Six months of learning will lift your skills, "
                f"but plan to apply for roles one level below first (up to {max(years + 1, 1):g} years) and grow into it.")
    return {"target": target, "level_years": level_years, "your_years": years, "avg_match": avg_match, "needed_skills": need[:8], "missing_skills": missing[:6],
            "have_skills": [s for s in need if s in have], "note": note, "months": months, "jobs_considered": len(related), **ctx}


# ---------------------------------------------------------------------------------------------
# 5. Hinglish voice profile
# ---------------------------------------------------------------------------------------------
NUMWORDS = {"ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "three": 3, "char": 4, "chaar": 4, "four": 4, "paanch": 5, "panch": 5, "five": 5,
            "chhe": 6, "che": 6, "chah": 6, "six": 6, "saat": 7, "seven": 7, "aath": 8, "eight": 8, "nau": 9, "nine": 9, "das": 10, "ten": 10,
            "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10}
HI_SKILL = {"पाइथन": "python", "पायथन": "python", "पाईथन": "python", "जावा": "java", "जावास्क्रिप्ट": "javascript", "रिएक्ट": "react", "एसक्यूएल": "sql",
            "एचटीएमएल": "html", "सीएसएस": "css", "डॉकर": "docker", "एक्सेल": "excel", "टैली": "tally", "एमएस ऑफिस": "ms office", "नोड": "node.js",
            "मशीन लर्निंग": "machine learning", "डेटा साइंस": "data science", "टाइपिंग": "typing"}
EXTRA_SKILLS = {"ms office": r"ms\s*office|microsoft office|\bword\b|powerpoint", "typing": r"\btyping\b", "tally": r"\btally\b",
                "communication": r"communication|baat\s*cheet"}
HI_CITY = {"दिल्ली": "Delhi", "नई दिल्ली": "New Delhi", "मुंबई": "Mumbai", "पुणे": "Pune", "लखनऊ": "Lucknow", "जयपुर": "Jaipur", "इंदौर": "Indore",
           "पटना": "Patna", "भोपाल": "Bhopal", "नोएडा": "Noida", "गाजियाबाद": "Ghaziabad", "कानपुर": "Kanpur", "बेंगलुरु": "Bengaluru",
           "हैदराबाद": "Hyderabad", "चेन्नई": "Chennai", "कोलकाता": "Kolkata", "अहमदाबाद": "Ahmedabad", "नागपुर": "Nagpur", "रांची": "Ranchi",
           "वाराणसी": "Varanasi", "आगरा": "Agra", "गुड़गांव": "Gurugram", "चंडीगढ़": "Chandigarh"}
EXTRA_CITIES = ["ghaziabad", "lucknow", "kanpur", "patna", "bhopal", "ranchi", "varanasi", "agra", "surat", "vadodara", "dehradun", "bhubaneswar", "guwahati"]
HI_WORDS = {"mera", "meri", "main", "hoon", "hu", "hai", "hain", "se", "ka", "ki", "ke", "mein", "me", "kiya", "kaam", "saal", "sal", "naam", "padhai", "aur", "nahi", "abhi",
            "bana", "banaya", "mujhe", "karta", "karti", "tha", "thi", "wala", "pass", "out", "kar", "raha", "rahi", "bhi", "pe", "par", "liye", "mahine"}
DEGREES = [(r"b\.?\s?tech|btech|b\.?e\b|बीटेक", "B.Tech"), (r"m\.?\s?tech|mtech|एमटेक", "M.Tech"), (r"\bbca\b|बीसीए", "BCA"), (r"\bmca\b|एमसीए", "MCA"),
           (r"b\.?\s?sc|bsc", "B.Sc"), (r"m\.?\s?sc|msc", "M.Sc"), (r"b\.?\s?com|bcom|बीकॉम", "B.Com"), (r"\bmba\b", "MBA"), (r"\bba\b|बीए", "BA"),
           (r"diploma|polytechnic|डिप्लोमा", "Diploma"), (r"\biti\b", "ITI"), (r"12th|twelfth|बारहवीं|intermediate", "12th"), (r"10th|tenth|दसवीं", "10th"),
           (r"graduation|graduate", "Graduate")]
ROLE_BY_SKILL = [({"react", "html", "css", "angular", "vue", "javascript"}, "Frontend Developer"), ({"python", "java", "node.js", "django", "fastapi", "spring boot", "php"}, "Software Developer"),
                 ({"sql", "tableau", "power bi", "pandas", "data analysis"}, "Data Analyst"), ({"machine learning", "tensorflow", "pytorch", "data science"}, "ML Engineer"),
                 ({"seo", "digital marketing", "content writing"}, "Digital Marketing Executive"), ({"excel", "tally", "gst", "accounting"}, "Accounts Executive"),
                 ({"selenium", "testing", "qa", "manual testing"}, "QA Engineer"), ({"sales", "customer support", "communication"}, "Customer Support Executive"),
                 ({"ms office", "typing", "excel"}, "Office Assistant")]


def _num(tok: str):
    tok = tok.strip().lower()
    return float(tok) if re.fullmatch(r"\d+(\.\d+)?", tok) else NUMWORDS.get(tok)


def _years(t: str) -> float:
    low = t.lower()
    if re.search(r"fresher|experience nahi|koi experience nahi|no experience|abhi padh|pass\s*out hone|फ्रेशर|अनुभव नहीं", low):
        return 0.0
    total = 0.0
    for m in re.finditer(r"(\d+(?:\.\d+)?|[a-zA-Z\u0900-\u097F]+)\s*(?:saal|sal|years?|yrs?|वर्ष|साल)", low):
        n = _num(m.group(1))
        if n is not None and n <= 40:
            total = max(total, n)
    for m in re.finditer(r"(\d+|[a-zA-Z\u0900-\u097F]+)\s*(?:mahine|mahina|months?|महीने|महीना)", low):
        n = _num(m.group(1))
        if n is not None and n <= 24:
            total = max(total, round(n / 12, 1))
    return total


def parse_voice(text: str) -> dict:
    text = re.sub(r"\s+", " ", text or "").strip()
    low = text.lower()
    skills = ai.extract_skills(text)
    for hi, sk in HI_SKILL.items():
        if hi in text and sk not in skills:
            skills.append(sk)
    for sk, pat in EXTRA_SKILLS.items():
        if re.search(pat, low) and sk not in skills:
            skills.append(sk)
    years = _years(text)
    name = ""
    m = (re.search(r"(?:mera naam|my name is|naam hai|i am|i'm)\s+([A-Za-z]+(?:\s[A-Za-z]+){0,2})", text, re.I)
         or re.search(r"मेरा नाम\s+([^\s,।]+(?:\s[^\s,।]+)?)", text) or re.search(r"(?:main|mai)\s+([A-Za-z]+(?:\s[A-Za-z]+)?)\s+(?:hoon|hu|bol raha|bol rahi)", text, re.I))
    if m:
        name = re.sub(r"\s+(hai|hoon|hu|from|se|and|aur|\u0939\u0948|\u0939\u0942\u0901|\u0939\u0942\u0902|\u0938\u0947)$", "", m.group(1).strip(), flags=re.I).title()
    city = ""
    for hi, en in HI_CITY.items():
        if hi in text:
            city = en
            break
    if not city:
        for c in ai.CITIES + EXTRA_CITIES:
            if c != "remote" and re.search(r"\b" + c + r"\b", low):
                city = {"bangalore": "Bengaluru", "gurgaon": "Gurugram"}.get(c, c.title())
                break
    edu, seen = [], set()
    year = re.search(r"\b(19|20)\d{2}\b", text)
    for pat, label in DEGREES:
        if re.search(pat, low) and label not in seen:
            seen.add(label)
            edu.append({"degree": label, "institution": "", "year": year.group(0) if year else ""})
    college = ""
    cm = re.search(r"((?:[A-Za-z.]+\s){1,3}(?:college|university|institute|vidyalaya|polytechnic))", text, re.I)
    if cm:
        college = cm.group(1).strip()
        while True:  # drop leading Hinglish filler words such as "mein", "se", "ka"
            new = re.sub(r"^(?:mera|meri|my|from|ek|a|the|at|in|mein|me|se|ka|ki|ke|hai|kiya|tha|thi|pass|out|aur|and|of)\s+", "", college, flags=re.I)
            if new == college:
                break
            college = new
        college = college.title()
    if college and edu:
        edu[0]["institution"] = college
    sentences = [s.strip() for s in re.split(r"[.!?।\n]+", text) if s.strip()]
    proj = [s for s in sentences if re.search(r"project|banaya|bana\s|banai|built|made|developed|प्रोजेक्ट|बनाया", s, re.I)]
    work = [s for s in sentences if re.search(r"internship|intern\b|job|company|worked|kaam kiya|kaam karta|kaam karti|नौकरी|काम", s, re.I)]
    role = "Fresher"
    sset = set(skills)
    for need, label in ROLE_BY_SKILL:
        if sset & need:
            role = label
            break
    if years == 0 and role != "Fresher":
        role = f"{role} (Fresher)"
    headline = f"{role} | {', '.join(skills[:3])}" if skills else role
    parts = [f"{role} with {years:g} year{'s' if years != 1 else ''} of experience." if years else f"{role} looking for the first opportunity."]
    if skills:
        parts.append(f"Skilled in {', '.join(skills[:6])}.")
    if proj:
        parts.append("Built practical projects to learn by doing.")
    experience = [{"title": role.replace(" (Fresher)", ""), "company": "", "years": f"{years:g}", "description": work[0][:300]}] if years and work else []
    projects = [{"title": (p[:60] + "…") if len(p) > 60 else p, "description": p[:300], "url": "", "language": "", "stars": 0} for p in proj[:3]]
    devan = sum(1 for ch in text if "\u0900" <= ch <= "\u097F")
    hi_hits = sum(1 for w in re.findall(r"[a-z]+", low) if w in HI_WORDS)
    lang = "Hindi" if devan > len(text) * 0.3 else "Hinglish" if hi_hits >= 3 else "English"
    return {"transcript": text, "language": lang, "name": name, "headline": headline[:150], "summary": " ".join(parts), "location": city, "experience_years": years,
            "skills": skills[:30], "education": edu, "experience": experience, "projects": projects, "college": college}


def build_resume_docx(name: str, email: str, phone: str, d: dict) -> bytes:
    import docx
    from docx.shared import Pt

    doc = docx.Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(name or "Candidate", 0)
    doc.add_paragraph(" | ".join(x for x in [d.get("location"), phone, email] if x))
    if d.get("headline"):
        doc.add_paragraph(d["headline"]).runs[0].bold = True
    if d.get("summary"):
        doc.add_heading("Summary", 2)
        doc.add_paragraph(d["summary"])
    if d.get("skills"):
        doc.add_heading("Skills", 2)
        doc.add_paragraph(", ".join(d["skills"]))
    if d.get("experience"):
        doc.add_heading("Experience", 2)
        for e in d["experience"]:
            p = doc.add_paragraph()
            p.add_run(f"{e.get('title', '')} {('at ' + e['company']) if e.get('company') else ''}").bold = True
            if e.get("years"):
                p.add_run(f"  ({e['years']} yrs)")
            if e.get("description"):
                doc.add_paragraph(e["description"])
    if d.get("projects"):
        doc.add_heading("Projects", 2)
        for p in d["projects"]:
            doc.add_paragraph(f"{p.get('title', '')}: {p.get('description', '')} {p.get('url', '')}".strip(), style="List Bullet")
    if d.get("education"):
        doc.add_heading("Education", 2)
        for e in d["education"]:
            doc.add_paragraph(" - ".join(x for x in [e.get("degree"), e.get("institution"), str(e.get("year") or "")] if x), style="List Bullet")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------------------------
# 6. GitHub verification and project score
# ---------------------------------------------------------------------------------------------
LANG_SKILL = {"Python": "python", "JavaScript": "javascript", "TypeScript": "typescript", "Java": "java", "C++": "c++", "C#": "c#", "Go": "go", "Rust": "rust",
              "PHP": "php", "Ruby": "ruby", "Kotlin": "kotlin", "Swift": "swift", "HTML": "html", "CSS": "css", "SCSS": "sass", "Shell": "bash",
              "Jupyter Notebook": "python", "Vue": "vue", "Dockerfile": "docker", "HCL": "terraform", "Scala": "scala", "R": "r"}


def _gh(path: str):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "awake-india-tech"}
    if settings.GITHUB_TOKEN:
        headers["Authorization"] = "Bearer " + settings.GITHUB_TOKEN
    try:
        r = httpx.get("https://api.github.com" + path, headers=headers, timeout=12)
    except httpx.HTTPError:
        raise ValueError("Could not reach GitHub. Try again in a minute.")
    if r.status_code == 404:
        raise ValueError("GitHub user not found")
    if r.status_code in (403, 429):
        raise ValueError("GitHub is rate-limiting requests right now. Try again later.")
    if r.status_code != 200:
        raise ValueError("GitHub returned an error. Try again later.")
    return r.json()


def fetch_github(username: str) -> dict:
    """Returns {"user": {...}, "repos": [...]} from the public GitHub API."""
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", username or ""):
        raise ValueError("That does not look like a GitHub username")
    return {"user": _gh(f"/users/{username}"), "repos": _gh(f"/users/{username}/repos?per_page=100&sort=pushed")}


def score_github(user: dict, repos: list) -> dict:
    """Heuristic project quality score (0-100) from public repo signals. It is NOT a code review."""
    own = [r for r in repos if not r.get("fork") and not r.get("archived")]
    now = datetime.utcnow()

    def age_days(r):
        try:
            return (now - datetime.strptime(r["pushed_at"], "%Y-%m-%dT%H:%M:%SZ")).days
        except Exception:
            return 9999

    recent = [r for r in own if age_days(r) <= 180]
    described = [r for r in own if (r.get("description") or "").strip()]
    substantial = [r for r in own if (r.get("size") or 0) >= 200]
    stars = sum(r.get("stargazers_count", 0) + r.get("forks_count", 0) for r in own)
    langs = {r["language"] for r in own if r.get("language")}
    extras = [r for r in own if r.get("license") or r.get("topics")]
    parts = {
        "Projects": round(20 * min(len(own), 8) / 8),
        "Recent activity": round(20 * min(len(recent), 4) / 4),
        "Documentation": round(15 * len(described) / max(len(own), 1)),
        "Substance": round(15 * min(len(substantial), 5) / 5),
        "Community": round(10 * min(math.log2(stars + 1), 4) / 4),
        "Variety": round(10 * min(len(langs), 4) / 4),
        "Licence / topics": round(10 * len(extras) / max(len(own), 1)),
    }
    by_lang = Counter(r["language"] for r in own if r.get("language"))
    verified = []
    for lang, n in by_lang.items():
        sk = LANG_SKILL.get(lang)
        if not sk:
            continue
        rs = [r for r in own if r.get("language") == lang]
        if n >= 2 or any((r.get("size") or 0) >= 300 or r.get("stargazers_count", 0) >= 2 for r in rs):
            verified.append(sk)
    known = set(ai.SKILL_LIST)
    for r in own:
        for tp in r.get("topics") or []:
            t = ai.norm_skill(tp.replace("-", " "))
            if t in known and t not in verified:
                verified.append(t)
    top = sorted(own, key=lambda r: (r.get("stargazers_count", 0), (r.get("size") or 0), -age_days(r)), reverse=True)[:5]
    projects = [{"title": r["name"], "description": (r.get("description") or "")[:200], "url": r["html_url"], "language": r.get("language") or "", "stars": r.get("stargazers_count", 0)} for r in top]
    return {"score": float(sum(parts.values())), "breakdown": parts, "verified_skills": verified[:15], "projects": projects, "repos": len(own), "followers": user.get("followers", 0)}
