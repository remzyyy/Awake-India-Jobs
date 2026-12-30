"""AI features. Every feature works offline with heuristics; if OPENAI_API_KEY is set,
parsing, JD generation and match explanations use the LLM and fall back to heuristics on failure."""
import io
import json
import math
import re
from typing import Optional

from app.core import settings

SKILLS = """python java javascript typescript c++ c# go golang rust php ruby kotlin swift scala r sql nosql mysql postgresql postgres mongodb redis
elasticsearch sqlite oracle react reactjs angular vue nextjs next.js nodejs node.js express nestjs django flask fastapi spring springboot laravel
html css tailwind sass bootstrap redux graphql rest api microservices docker kubernetes aws azure gcp terraform jenkins ci/cd git github linux
bash devops mlops machine learning deep learning nlp computer vision tensorflow pytorch keras pandas numpy scikit-learn spark hadoop kafka airflow
data analysis data science data engineering tableau power bi excel statistics etl android ios flutter react native figma ui ux photoshop
selenium testing qa automation manual testing junit pytest cypress playwright agile scrum jira sales marketing seo content writing digital marketing
accounting tally gst finance recruitment hr communication leadership customer support operations project management product management
blockchain solidity cybersecurity networking embedded iot""".split("\n")

# Build phrase list properly (multi-word skills are listed explicitly)
MULTI = ["machine learning", "deep learning", "computer vision", "data analysis", "data science", "data engineering", "power bi",
         "react native", "ui ux", "manual testing", "digital marketing", "content writing", "customer support", "project management",
         "product management", "next.js", "node.js", "ci/cd", "scikit-learn", "spring boot"]
SINGLE = {w for line in SKILLS for w in line.split()} - {"learning", "analysis", "science", "engineering", "bi", "native", "ux", "ui",
                                                         "testing", "marketing", "writing", "support", "management", "machine", "deep",
                                                         "computer", "vision", "data", "power", "react", "manual", "digital", "content",
                                                         "customer", "project", "product", "spring", "boot", "next.js", "node.js"}
SKILL_LIST = sorted(set(MULTI) | SINGLE | {"react", "ui", "ux", "next.js", "node.js"}, key=lambda s: (-len(s), s))
ALIASES = {"reactjs": "react", "nextjs": "next.js", "nodejs": "node.js", "golang": "go", "postgres": "postgresql", "springboot": "spring boot"}

CITIES = ["bengaluru", "bangalore", "mumbai", "delhi", "new delhi", "gurgaon", "gurugram", "noida", "hyderabad", "chennai", "pune",
          "kolkata", "ahmedabad", "jaipur", "kochi", "indore", "chandigarh", "lucknow", "nagpur", "coimbatore", "remote"]


def norm_skill(s: str) -> str:
    s = s.strip().lower()
    return ALIASES.get(s, s)


def extract_skills(text: str) -> list:
    low = " " + re.sub(r"[^a-z0-9+#./ ]", " ", text.lower()) + " "
    found = []
    for s in SKILL_LIST:
        if s in ("r", "go", "c++", "c#") or len(s) <= 2:
            pat = r"(?<![a-z0-9+#])" + re.escape(s) + r"(?![a-z0-9+#])"
        else:
            pat = r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])"
        if re.search(pat, low):
            found.append(norm_skill(s))
    seen, out = set(), []
    for s in found:
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out


# ---------- text extraction & file safety ----------
def check_upload(filename: str, data: bytes):
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext not in ("pdf", "docx"):
        raise ValueError("Only PDF or DOCX files are allowed")
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise ValueError(f"File too large (max {settings.MAX_UPLOAD_MB} MB)")
    if ext == "pdf" and not data.startswith(b"%PDF"):
        raise ValueError("File content is not a valid PDF")
    if ext == "docx" and not data.startswith(b"PK"):
        raise ValueError("File content is not a valid DOCX")
    if ext == "pdf" and (b"/JavaScript" in data or b"/JS " in data or b"/Launch" in data):
        raise ValueError("PDF contains active content and was rejected")
    return ext


def extract_text(ext: str, data: bytes) -> str:
    if ext == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    import docx

    d = docx.Document(io.BytesIO(data))
    return "\n".join(p.text for p in d.paragraphs)


# ---------- LLM helper ----------
def provider():
    if settings.AI_PROVIDER == "gemini":
        return settings.GEMINI_API_KEY, settings.GEMINI_MODEL, "https://generativelanguage.googleapis.com/v1beta/openai/"
    return settings.OPENAI_API_KEY, settings.OPENAI_MODEL, settings.OPENAI_BASE_URL or None


def _llm_json(system: str, user: str) -> Optional[dict]:
    key, model, url = provider()
    if not key:
        return None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=key, base_url=url, timeout=30)
        r = client.chat.completions.create(
            model=model,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return json.loads(r.choices[0].message.content)
    except Exception:
        return None


# ---------- resume parser ----------
# Names of icon-font glyphs (Font Awesome and similar) that PDF text extraction copies out of resume templates.
_ICON_WORDS = re.compile(r"(?:^|[\s/|])(?:phone(?:-alt|-square)?|mobile(?:-alt)?|envelope|map-marker(?:-alt)?|linkedin(?:-in)?|github(?:-alt)?|"
                         r"globe|code|link|home|twitter|gitlab|stack-overflow|location-dot|at)(?=$|[\s/|])", re.I)


def _contact_line(line: str) -> bool:
    """True for the contact row under a resume's name: email, phone, links, or icon-font names."""
    low = line.lower()
    if "@" in line or re.search(r"https?://|www\.|linkedin|github|leetcode|portfolio", low):
        return True
    if re.search(r"(?:\+?\d[\d\s-]{8,}\d)", line):
        return True
    return len(_ICON_WORDS.findall(line)) >= 1 and len(line.split()) <= 12


def parse_resume(text: str) -> dict:
    llm = _llm_json(
        "Extract resume data as JSON with keys: name, email, phone, headline, summary, location, experience_years (number), "
        "skills (list of strings), education (list of {degree, institution, year}), experience (list of {title, company, years, description}).",
        text[:12000],
    )
    if llm and isinstance(llm.get("skills"), list):
        llm["skills"] = [norm_skill(str(s)) for s in llm["skills"]][:60]
        llm["source"] = "llm"
        return llm
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
    phone = re.search(r"(?:\+?91[\s-]?)?[6-9]\d{9}", text.replace(" ", ""))
    years = 0.0
    m = re.search(r"(\d+(?:\.\d+)?)\+?\s*(?:years|yrs)", text.lower())
    if m:
        years = min(float(m.group(1)), 50)
    edu = []
    for l in lines:
        if re.search(r"\b(b\.?tech|b\.?e\.?|m\.?tech|mba|bca|mca|b\.?sc|m\.?sc|bachelor|master|diploma|ph\.?d)\b", l.lower()):
            y = re.search(r"(19|20)\d{2}", l)
            edu.append({"degree": l[:120], "institution": "", "year": y.group(0) if y else ""})
    edu = edu[:5]
    loc = next((c.title() for c in CITIES if c != "remote" and re.search(r"\b" + c + r"\b", text.lower())), "")
    name = lines[0][:60] if lines and len(lines[0].split()) <= 5 and "@" not in lines[0] else ""
    body = [l for l in lines[1:] if not _contact_line(l)]  # skip the contact row(s) under the name
    headline = next((l for l in body[:3] if 3 <= len(l) < 120 and not l.endswith(":")), "")
    rest = [l for l in body if l != headline]
    return {
        "name": name,
        "email": email.group(0) if email else "",
        "phone": phone.group(0) if phone else "",
        "headline": headline,
        "summary": " ".join(rest[:3])[:400],
        "location": loc,
        "experience_years": years,
        "skills": extract_skills(text)[:40],
        "education": edu,
        "experience": [],
        "source": "heuristic",
    }


# ---------- embeddings & matching ----------
DIM = 384
_STOP = set("the and for with you are our will have from that this your their about work team role job experience years year looking".split())


def _tokens(text: str):
    toks = re.findall(r"[a-z0-9+#.]{2,}", text.lower())
    toks = [t for t in toks if t not in _STOP]
    out = list(toks)
    out += [a + "_" + b for a, b in zip(toks, toks[1:])]
    for s in extract_skills(text):  # upweight real skills
        out += ["SKILL_" + s] * 3
    return out


def embed(text: str) -> list:
    """Hashing-trick bag-of-words embedding (offline). Swap for an embedding API in production."""
    vec = [0.0] * DIM
    for t in _tokens(text or ""):
        h = hash_str(t)
        vec[h % DIM] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 5) for v in vec]


def hash_str(s: str) -> int:
    h = 5381
    for ch in s:
        h = ((h * 33) ^ ord(ch)) & 0xFFFFFFFF
    return h


def cosine(a, b) -> float:
    if not a or not b:
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def profile_text(profile, skills) -> str:
    exp = " ".join(f"{e.get('title','')} {e.get('description','')}" for e in (profile.experience or []))
    return f"{profile.headline} {profile.summary} {' '.join(skills)} {' '.join(skills)} {exp}"


JD_TITLES = {"responsibilities": "Key responsibilities", "requirements": "Requirements", "nice_to_have": "Nice to have", "process": "Hiring process"}


def jd_as_text(jd) -> str:
    """Plain text version of a structured JD (used for search, matching, ATS and the scam check)."""
    if not jd:
        return ""
    parts = []
    if jd.get("about"):
        parts.append("About the role\n" + jd["about"])
    for k in ("responsibilities", "requirements", "nice_to_have"):
        if jd.get(k):
            parts.append(JD_TITLES[k] + "\n" + "\n".join("- " + x for x in jd[k]))
    if jd.get("education"):
        parts.append("Qualification\n" + jd["education"])
    if jd.get("process"):
        parts.append(JD_TITLES["process"] + "\n" + "\n".join("- " + x for x in jd["process"]))
    return "\n\n".join(parts)


def full_description(job) -> str:
    """The free-text description plus the JD sections, without repeating them when the description was built from the JD."""
    t = jd_as_text(getattr(job, "jd", None))
    d = job.description or ""
    return d if not t or t == d else f"{t}\n\n{d}"


def job_text(job, skills) -> str:
    return f"{job.title} {job.title} {full_description(job)} {' '.join(skills)} {' '.join(skills)} {job.location}"


def match(profile, cand_skills: list, job, job_skills: list) -> dict:
    """Return match % and a short explanation. Blend of semantic similarity, skill overlap and fit."""
    cs, js = {norm_skill(s) for s in cand_skills}, {norm_skill(s) for s in job_skills}
    matched, missing = sorted(cs & js), sorted(js - cs)
    skill_score = len(matched) / len(js) if js else 0.5
    sem = max(0.0, cosine(profile.embedding or embed(profile_text(profile, cand_skills)), job.embedding or embed(job_text(job, job_skills))))
    sem = min(1.0, sem * 1.8)
    exp = profile.experience_years or 0
    if exp < (job.exp_min or 0):
        exp_fit, exp_note = max(0.0, 1 - ((job.exp_min - exp) / max(job.exp_min, 1))), f"needs {job.exp_min:g}+ yrs (you have {exp:g})"
    elif job.exp_max and exp > job.exp_max + 3:
        exp_fit, exp_note = 0.7, "more experienced than the range"
    else:
        exp_fit, exp_note = 1.0, "experience fits"
    loc_ok = job.work_mode == "Remote" or not profile.location or profile.location.lower() in (job.location or "").lower()
    score = 100 * (0.5 * skill_score + 0.25 * sem + 0.15 * exp_fit + 0.10 * (1 if loc_ok else 0.4))
    score = round(min(99.0, max(1.0, score)), 1)
    breakdown = [
        {"label": "Skills", "weight": 50, "score": round(skill_score * 100), "note": f"{len(matched)} of {len(js)} required skills" if js else "No specific skills listed"},
        {"label": "Profile similarity", "weight": 25, "score": round(sem * 100), "note": "How close your headline, summary and experience are to the job text"},
        {"label": "Experience", "weight": 15, "score": round(exp_fit * 100), "note": exp_note},
        {"label": "Location", "weight": 10, "score": 100 if loc_ok else 40, "note": "Works for you" if loc_ok else f"Job is in {job.location}"},
    ]
    parts = []
    if matched:
        parts.append("Matches " + ", ".join(matched[:5]))
    if missing:
        parts.append("missing " + ", ".join(missing[:4]))
    parts.append(exp_note)
    if not loc_ok:
        parts.append(f"location differs ({job.location})")
    return {"score": score, "matched": matched, "missing": missing, "reason": "; ".join(parts).capitalize() + ".", "breakdown": breakdown}


# ---------- JD generator ----------
def generate_jd(title: str, skills: list, level: str, company: str, location: str, work_mode: str) -> dict:
    """Returns {jd: structured sections, description: the same as text, source}."""
    keys = ("about", "responsibilities", "requirements", "nice_to_have", "education", "process")
    llm = _llm_json(
        "Write a job description for an Indian job portal as JSON with keys: about (2-3 sentence string), responsibilities (5-7 short strings), "
        "requirements (4-6 short strings), nice_to_have (2-4 short strings), education (one short string), process (3-4 hiring steps as short strings). "
        "Plain text only, no markdown, no salary figures, never ask candidates for money.",
        json.dumps({"title": title, "skills": skills, "level": level, "company": company, "location": location, "work_mode": work_mode}),
    )
    if llm and isinstance(llm.get("responsibilities"), list) and llm.get("about"):
        jd = {k: llm.get(k) or ([] if k not in ("about", "education") else "") for k in keys}
        jd = {k: ([str(x)[:300] for x in v][:20] if isinstance(v, list) else str(v)[:2000]) for k, v in jd.items()}
        return {"jd": jd, "description": jd_as_text(jd), "source": "llm"}
    sk = ", ".join(skills) or "relevant tools and technologies"
    years = {"entry": "0-2", "junior": "0-2", "mid": "3-5", "senior": "5-8", "lead": "8+"}.get(level.lower(), "2-5")
    where = f"{work_mode}{', ' + location if location else ''}"
    jd = {
        "about": f"{company or 'We'} {'is' if company else 'are'} hiring a {level + ' ' if level else ''}{title} ({where}). "
                 f"You will own meaningful work from day one, work closely with a friendly team and grow quickly.",
        "responsibilities": [
            f"Plan, build and deliver high-quality {title.lower()} work end to end",
            "Work with product, design and business teams to understand requirements",
            "Write clean, tested and maintainable work and review your peers' work",
            "Find and fix problems, and keep improving quality and performance",
            "Share progress clearly and document what you build",
        ],
        "requirements": [
            f"{years} years of relevant experience",
            f"Hands-on skills in {sk}",
            "Good communication and problem-solving skills",
            "Ability to work independently and meet deadlines",
        ],
        "nice_to_have": ["Experience in a fast-moving product team", "Portfolio, GitHub or open-source work you can show"],
        "education": "Graduate in any relevant discipline (B.Tech, B.E., BCA, MCA, B.Sc or equivalent)",
        "process": ["Profile screening", "Technical or skills interview", "HR discussion and offer"],
    }
    return {"jd": jd, "description": jd_as_text(jd), "source": "template"}


# ---------- JD file parser (recruiter uploads a JD as PDF / DOCX) ----------
JD_HEADINGS = [  # (section, heading phrases); checked in order, longest phrases first within the scan
    ("nice_to_have", ["nice to have", "good to have", "preferred qualifications", "preferred skills", "preferred", "bonus points", "added advantage", "plus points"]),
    ("process", ["hiring process", "interview process", "selection process", "recruitment process", "interview rounds", "selection procedure"]),
    ("education", ["educational qualifications", "educational qualification", "education qualification", "education", "academic qualification", "academic qualifications"]),
    ("responsibilities", ["key responsibilities", "roles and responsibilities", "roles & responsibilities", "role and responsibilities", "job responsibilities",
                          "responsibilities", "what you will do", "what you'll do", "what you will be doing", "your responsibilities", "duties and responsibilities",
                          "job duties", "duties", "key result areas", "kras", "day to day", "your role", "the role involves"]),
    ("requirements", ["requirements", "job requirements", "key requirements", "required skills", "skills required", "skills and qualifications", "skills & qualifications",
                      "required qualifications", "qualifications", "must have", "must-have", "who you are", "what we are looking for", "what we're looking for",
                      "what you bring", "what you will bring", "eligibility", "eligibility criteria", "desired profile", "candidate profile", "desired candidate profile",
                      "technical skills", "key skills", "skills", "experience required", "who can apply", "you should have"]),
    ("about", ["about the role", "about the job", "about this role", "about the position", "job summary", "role summary", "position summary", "role overview",
               "job overview", "overview", "job description", "summary", "job purpose", "purpose of the role", "the role", "the opportunity", "position overview"]),
    ("skip", ["about us", "about the company", "company overview", "who we are", "benefits", "perks", "perks and benefits", "what we offer", "why join us",
              "why work with us", "compensation", "salary", "ctc", "how to apply", "to apply", "equal opportunity", "disclaimer", "contact", "location",
              "job location", "work location", "employment type", "job type"]),
]
# bullets as typed, plus what PDF text extraction turns Word/Symbol-font bullets into (\uf0b7 and friends, \x7f, ?)
_BULLET = re.compile(
    r"^\s*(?:[-–—•●▪◦■□➢➤►▸‣⁃✓✔✗*·\x7f\uf0a7\uf0b7\uf076\uf0d8\uf0fc\uf0e8\uf06e\uf071]\s*(?=\S)"  # symbol bullets, space optional
    r"|(?:o|\?|\(?[a-z][.)])\s+"                                                       # "o", "?" and "a)" need a space after
    r"|\(?\d{1,2}[.)](?!\d)\s*(?=\S))", re.I)                                              # "1." / "2)" but not "2.5 years"


def _heading(line: str):
    """Returns (section, rest_of_line) when the line is a JD heading, else None."""
    raw = line.strip()
    if not raw or len(raw) > 70:
        return None
    t = _BULLET.sub("", raw).strip()
    head, sep, rest = t.partition(":")
    h = re.sub(r"[^a-z&' ]", " ", head.lower())
    h = re.sub(r"\s+", " ", h).strip()
    if not h or len(h.split()) > 6:
        return None
    for sec, phrases in JD_HEADINGS:
        for ph in phrases:
            if h == ph or (h.startswith(ph + " ") and len(h) - len(ph) <= 12) or (h.endswith(" " + ph) and len(h) - len(ph) <= 10):
                if not sep and raw[-1:] not in (":",) and not (raw.isupper() or raw.istitle() or len(h.split()) <= 3):
                    return None  # a normal sentence that happens to start with a heading word
                return sec, rest.strip()
    return None


def _items(lines: list) -> list:
    """Join wrapped PDF lines into whole points.
    With bullets: a plain line continues the bullet above it. Without bullets: each line is a point, unless it starts
    lower-case or the line above was long and did not end a sentence (the PDF wrapped it)."""
    rows = [l.strip() for l in lines if l.strip()]
    bulleted = any(_BULLET.match(r) for r in rows)
    out, prev_raw = [], ""
    for r in rows:
        is_b = bool(_BULLET.match(r))
        t = _BULLET.sub("", r).strip()
        if not t:
            continue
        wrapped = t[0].islower() or (len(prev_raw) > 70 and not re.search(r"[.!?;:]$", prev_raw))
        if out and not is_b and (bulleted or wrapped):
            out[-1] += " " + t
        else:
            out.append(t)
        prev_raw = r
    return [re.sub(r"\s+", " ", x).strip(" ;,")[:300] for x in out if len(x.strip()) > 2]


def _split_sentences(text: str) -> list:
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text) if len(x.strip()) > 3]


def _jd_meta(text: str) -> dict:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    title = ""
    m = re.search(r"(?im)^\s*(?:job\s*title|position|designation|role|title|post)\s*[:\-–]\s*(.{3,100})$", text)
    if m:
        title = m.group(1).strip()
    elif lines and len(lines[0]) <= 80 and not _heading(lines[0]) and not lines[0].endswith("."):
        title = lines[0]
    loc = ""
    m = re.search(r"(?im)^\s*(?:job\s*|work\s*)?location\s*[:\-–]\s*(.{2,100})$", text)
    if m:
        loc = m.group(1).strip()
    exp_min = exp_max = None
    m = re.search(r"(\d{1,2}(?:\.\d)?)\s*(?:-|–|to)\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years|yrs|year)", text, re.I)
    if m:
        exp_min, exp_max = float(m.group(1)), float(m.group(2))
    else:
        m = re.search(r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years|yrs|year)", text, re.I)
        if m:
            exp_min = float(m.group(1))
            exp_max = exp_min + 3
    if re.search(r"\bfreshers?\b", text, re.I) and exp_min is None:
        exp_min, exp_max = 0.0, 1.0
    if exp_min is not None and (exp_min > 40 or (exp_max or 0) > 50 or exp_max < exp_min):
        exp_min = exp_max = None
    return {"title": title[:150], "location": loc[:100], "exp_min": exp_min, "exp_max": exp_max}


def parse_jd(text: str) -> dict:
    """Turn the text of an uploaded JD file into the structured JD sections plus title, skills, experience and location."""
    text = text.replace("\r", "").replace(" ", " ")
    meta = _jd_meta(text)
    skills = extract_skills(text)[:25]
    keys = ("about", "responsibilities", "requirements", "nice_to_have", "education", "process")
    llm = _llm_json(
        "Read this job description and return JSON with keys: title, about (2-3 sentence summary of the role), responsibilities (list of strings), "
        "requirements (list of strings), nice_to_have (list of strings), education (one short string), process (list of hiring steps), "
        "skills (list of short skill names), exp_min (number of years or null), exp_max (number or null), location (string). "
        "Copy the employer's points faithfully; do not invent anything that is not in the text. Use empty strings or lists when missing.",
        text[:12000],
    )
    if llm and isinstance(llm.get("responsibilities"), list) and (llm.get("about") or llm.get("requirements")):
        jd = {k: llm.get(k) or ([] if k not in ("about", "education") else "") for k in keys}
        jd = {k: ([str(x).strip()[:300] for x in v if str(x).strip()][:20] if isinstance(v, list) else str(v).strip()[:2000]) for k, v in jd.items()}
        sk = [norm_skill(str(x)) for x in (llm.get("skills") or []) if str(x).strip()][:25] or skills
        def num(v):
            try:
                return float(v) if v is not None and 0 <= float(v) <= 50 else None
            except (TypeError, ValueError):
                return None
        return {"jd": jd, "title": str(llm.get("title") or meta["title"])[:150], "skills": sk, "exp_min": num(llm.get("exp_min")) if num(llm.get("exp_min")) is not None else meta["exp_min"],
                "exp_max": num(llm.get("exp_max")) if num(llm.get("exp_max")) is not None else meta["exp_max"], "location": str(llm.get("location") or meta["location"])[:100], "source": "llm"}

    # rule-based: walk the lines and drop each one into the section of the last heading seen
    buckets = {k: [] for k in keys}
    buckets["skip"], intro = [], []
    cur = None
    for line in text.split("\n"):
        h = _heading(line)
        if h:
            cur = h[0]
            if h[1]:
                buckets[cur].append(h[1])
            continue
        (buckets[cur] if cur else intro).append(line)
    jd = {}
    about_lines = buckets["about"] or []
    about = " ".join(l.strip() for l in about_lines if l.strip() and not _BULLET.match(l.strip()))
    about_bullets = [l for l in about_lines if _BULLET.match(l.strip())]
    if not about:  # no "About the role" heading: use the opening paragraph (skip the title / meta lines)
        body = [l.strip() for l in intro if l.strip() and not re.match(r"(?i)^(job\s*title|position|designation|role|title|location|experience|salary|ctc|company|department|employment type|job type)\s*[:\-–]", l.strip())]
        if body and meta["title"] and body[0] == meta["title"]:
            body = body[1:]
        about = " ".join(l for l in body if not _BULLET.match(l))
    jd["about"] = " ".join(_split_sentences(re.sub(r"\s+", " ", about))[:4])[:2000]
    jd["responsibilities"] = _items(buckets["responsibilities"] + about_bullets)[:20]
    jd["requirements"] = _items(buckets["requirements"])[:20]
    jd["nice_to_have"] = _items(buckets["nice_to_have"])[:15]
    jd["education"] = " ".join(_items(buckets["education"]))[:300]
    jd["process"] = _items(buckets["process"])[:8]
    if not jd["responsibilities"] and not jd["requirements"]:  # no headings at all: every bullet becomes a responsibility
        jd["responsibilities"] = _items([l for l in text.split("\n") if _BULLET.match(l.strip())])[:20]
    if not jd["requirements"]:  # build the must-haves from what the file states
        req = []
        if meta["exp_min"] is not None:
            req.append(f"{meta['exp_min']:g}{'–' + format(meta['exp_max'], 'g') if meta['exp_max'] and meta['exp_max'] != meta['exp_min'] else '+'} years of relevant experience")
        if skills:
            req.append("Hands-on experience with " + ", ".join(skills[:8]))
        jd["requirements"] = req
    return {"jd": jd, **meta, "skills": skills, "source": "rules"}


# ---------- candidate tips ----------
def resume_tips(profile, skills: list, resume_text: str) -> list:
    tips = []
    if not (profile.headline or "").strip():
        tips.append("Add a headline such as 'Backend Developer | Python, FastAPI'. Recruiters see it first.")
    if len(profile.summary or "") < 80:
        tips.append("Write a 2-3 line summary (80+ characters) with your strongest skills and goals.")
    if len(skills) < 6:
        tips.append("List at least 6-8 relevant skills. Profiles with more skills appear in more searches.")
    if not profile.education:
        tips.append("Add your education details.")
    if not profile.experience and (profile.experience_years or 0) > 0:
        tips.append("Add your work experience entries with measurable achievements.")
    if resume_text:
        if not re.search(r"\d+%|\d+x|\$\d|â‚¹\d|\b\d{2,}\b", resume_text):
            tips.append("Add numbers to your achievements (e.g. 'reduced load time by 40%').")
        if len(resume_text.split()) > 1100:
            tips.append("Your resume is long. Aim for 1-2 pages.")
        if len(resume_text.split()) < 150:
            tips.append("Your resume looks short. Add projects and responsibilities.")
        if not re.search(r"linkedin|github", resume_text.lower()):
            tips.append("Add LinkedIn or GitHub links.")
    else:
        tips.append("Upload your resume. It auto-fills your profile and enables AI matching.")
    return tips[:8] or ["Great profile! Keep it updated and apply to your top matches."]


# ---------- chatbot query parsing ----------
def parse_query(q: str) -> dict:
    low = q.lower()
    f = {}
    if "remote" in low or "work from home" in low or "wfh" in low:
        f["work_mode"] = "Remote"
    elif "hybrid" in low:
        f["work_mode"] = "Hybrid"
    elif re.search(r"on-?site|office", low):
        f["work_mode"] = "Onsite"
    m = re.search(r"(?:above|over|more than|at least|min(?:imum)?|>=?|greater than)\s*(?:â‚¹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)\s*(lpa|lakhs?|l\b|k)?", low)
    if m:
        v = float(m.group(1))
        f["min_salary"] = v / 100 if (m.group(2) == "k") else v
    else:
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:lpa|lakhs?)", low)
        if m:
            f["min_salary"] = float(m.group(1))
    m = re.search(r"(\d+)\s*\+?\s*(?:years|yrs|year)", low)
    if m:
        f["experience"] = float(m.group(1))
    elif re.search(r"\bfresher|entry level|no experience\b", low):
        f["experience"] = 0
    for c in CITIES:
        if c != "remote" and re.search(r"\b" + c + r"\b", low):
            f["location"] = {"bangalore": "Bengaluru", "gurgaon": "Gurugram"}.get(c, c.title())
            break
    sk = extract_skills(q)
    if sk:
        f["skills"] = sk
    kw = re.sub(r"\b(find|me|show|jobs?|above|over|lpa|remote|hybrid|in|for|a|an|the|with|and|years?|of|experience|salary|openings?|looking|want|need|i|am)\b", " ", low)
    kw = re.sub(r"[\d.]+|[^a-z ]", " ", kw)
    words = [w for w in kw.split() if w not in {c for c in CITIES} and w not in {s for s in f.get("skills", [])} and len(w) > 2]
    if words and not f.get("skills"):
        f["q"] = " ".join(words[:4])
    return f


# ---------- fake job / spam detection ----------
SPAM_TERMS = {
    "registration fee": 35, "security deposit": 35, "pay to apply": 40, "processing fee": 30, "training fee": 25,
    "no interview": 25, "earn daily": 30, "earn money": 20, "work from home and earn": 30, "guaranteed income": 30,
    "whatsapp": 20, "telegram": 25, "easy money": 30, "part time earn": 25, "lakhs per month": 20, "investment required": 35,
    "no experience required earn": 25, "click here": 10, "urgent hiring": 8, "100% placement": 20, "limited seats": 15,
}


def spam_check(title: str, description: str, company_website: str = "", salary_max: float = None) -> dict:
    """Rules plus a weighted-term scorer. Returns score 0-100 and reasons. Score >= 40 flags the job for review."""
    text = f"{title} {description}".lower()
    score, reasons = 0.0, []
    for term, w in SPAM_TERMS.items():
        if term in text:
            score += w
            reasons.append(f"Suspicious phrase: '{term}'")
    if re.search(r"@(gmail|yahoo|hotmail|outlook)\.", text):
        score += 15
        reasons.append("Uses a free email domain for contact")
    if re.search(r"(?<!\d)[6-9]\d{9}(?!\d)", text):
        score += 10
        reasons.append("Phone number in description")
    if len(description) < 80:
        score += 15
        reasons.append("Very short description")
    letters = [c for c in title if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.7 and len(letters) > 8:
        score += 8
        reasons.append("Title is mostly capital letters")
    if text.count("!") >= 4:
        score += 8
        reasons.append("Excessive exclamation marks")
    if salary_max and salary_max > 80:
        score += 20
        reasons.append("Unrealistically high salary")
    if company_website == "":
        score += 5
        reasons.append("Company has no website")
    return {"score": min(100.0, score), "reasons": reasons, "flagged": score >= 40}
