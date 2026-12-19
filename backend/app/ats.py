"""ATS resume score. Rule-based, so it works without an AI key.

It checks what applicant tracking systems and recruiters look for: contact details, standard section headings,
keywords from the job, measurable achievements, length and formatting that parsers can read.
"""
import re
from collections import Counter
from typing import Optional

from app.ai import ALIASES, extract_skills, norm_skill

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?<!\d)(?:(?:\+|00)?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)|\+\d{1,3}[\s-]?\d[\d\s-]{7,13}\d")
DATE_RE = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*,?\s*(?:19|20)\d{2}\b|\b(?:0?[1-9]|1[0-2])[/-](?:19|20)\d{2}\b|\b(?:19|20)\d{2}\s*[-??to]+\s*(?:(?:19|20)\d{2}|present|current|now|ongoing)\b", re.I)
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
CONTACT_LINE = re.compile(r"@|linkedin|github|\+?\d[\d\s-]{9,}", re.I)
LINK_RE = re.compile(r"(linkedin\.com/|github\.com/|https?://|www\.)", re.I)
NUM_RE = re.compile(r"(\d+\s?%|₹\s?\d|rs\.?\s?\d|\$\s?\d|\b\d+(?:\.\d+)?\s?(?:x|k|l|lakh|lakhs|cr|crore|million|users|clients|customers|hours|days|months|people|members|projects)\b|(?<![\w.])\d{1,3}(?:,\d{3})+(?!\w)|(?<![\w.])\d{2,}\+?(?![\w.]))", re.I)

SECTIONS = {
    "summary": ["summary", "profile", "objective", "about me", "professional summary", "career objective"],
    "experience": ["experience", "work experience", "employment", "work history", "professional experience", "internship", "internships"],
    "education": ["education", "academic", "academics", "qualification", "qualifications"],
    "skills": ["skills", "technical skills", "core skills", "key skills", "competencies", "expertise"],
    "projects": ["projects", "personal projects", "academic projects"],
}
ACTION_VERBS = set("""achieved analysed analyzed architected automated built championed collaborated completed conducted created cut decreased delivered
designed developed directed drove enabled engineered established expanded generated grew guided handled implemented improved increased
initiated integrated launched led maintained managed mentored migrated negotiated optimised optimized organised organized owned planned prepared
presented produced raised redesigned reduced resolved restructured saved scaled secured shipped simplified solved spearheaded streamlined
supervised supported taught tested trained transformed upgraded won wrote coordinated executed oversaw boosted accelerated deployed""".split())
WEAK = ["responsible for", "duties included", "worked on", "helped with", "involved in", "hard working", "hardworking", "team player", "go-getter"]
PERSONAL = ["date of birth", "dob", "marital status", "religion", "father's name", "fathers name", "caste", "nationality", "gender"]
ICON_JUNK = re.compile(r"(?<!\S)(?:[^\w\s.,;:()&+\-/@%₹$'\"|–—•◦○▪●■□◆◇➢➤►▶✓✔·*]|[\u00c0-\u00ff])(?!\S)")
ODD_CHARS = re.compile(r"[■□▪▫◆◇●○★☆✓✔✗✘➢➤►▶◀•]{1,}")
STOP = set("""a an the and or for with to of in on at by from as is are be will you your we our they their this that these those it its into
about over under per via role job work team teams company candidate candidates experience years year looking strong good great excellent
ability able must should may can etc using use used including include across within other new well also more most such any all who what
which where when how have has had been being do does did not no yes like join help make makes making based knowledge understanding""".split())


def _has_heading(lines: list, words: list) -> bool:
    for ln in lines:
        s = ln.strip().lower().rstrip(":").strip()
        if 0 < len(s) <= 40 and any(s == w or s.startswith(w + " ") or s.endswith(" " + w) for w in words):
            return True
    return False


def jd_keywords(jd: str, limit: int = 25) -> list:
    """Skills named in the job, then other words the job repeats."""
    skills = extract_skills(jd)
    words = [w for w in re.findall(r"[a-z][a-z+#.\-]{2,}", jd.lower()) if w not in STOP and not w.endswith(".")]
    extra = [w for w, n in Counter(words).most_common(60) if n >= 2 and w not in skills and not any(w in s for s in skills)]
    return (skills + extra)[:limit]


# other ways resumes write a keyword (only safe, same-meaning forms)
EXTRA_FORMS = {"rest": ["restful", "rest api", "rest apis"], "react": ["react.js"], "node.js": ["node"], "machine learning": ["ml"],
               "javascript": ["js"], "postgresql": ["postgre sql"], "kubernetes": ["k8s"]}


def _has_number(line: str) -> bool:
    """A real result number: not a year, phone or email line."""
    if CONTACT_LINE.search(line):
        return False
    return bool(NUM_RE.search(YEAR_RE.sub(" ", line)))


def _contains(text_l: str, kw: str) -> bool:
    kw = kw.lower()
    forms = {kw, norm_skill(kw)} | {a for a, c in ALIASES.items() if c == norm_skill(kw)} | set(EXTRA_FORMS.get(norm_skill(kw), []))
    return any(re.search(r"(?<![a-z0-9])" + re.escape(f) + r"(?![a-z0-9])", text_l) for f in forms)


def analyze(text: str, jd: str = "", tables: int = 0, images: int = 0, kind: str = "", filename: str = "", size: int = 0) -> dict:
    text = text or ""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    low = text.lower()
    words = re.findall(r"\b\w+\b", text)
    n_words = len(words)
    fixes = []  # (priority 1-3, message)
    cats = []

    def cat(key, label, score, out_of, notes):
        cats.append({"key": key, "label": label, "score": round(max(0, min(score, out_of))), "out_of": out_of, "notes": notes})

    # 0. can a parser read it at all
    if n_words < 60:
        fixes.append((1, "We could read almost no text. If this is a scanned or image PDF, ATS software will see a blank page. Export it as a text PDF or DOCX."))

    # 1. contact details (10)
    s, notes = 0, []
    if EMAIL_RE.search(text):
        s += 4
    else:
        fixes.append((1, "Add your email address at the top.")); notes.append("No email found")
    if PHONE_RE.search(text):
        s += 4
    else:
        fixes.append((1, "Add a phone number with country code, e.g. +91 98765 43210.")); notes.append("No phone number found")
    if LINK_RE.search(text):
        s += 2
    else:
        fixes.append((3, "Add a LinkedIn, GitHub or portfolio link.")); notes.append("No LinkedIn or portfolio link")
    cat("contact", "Contact details", s, 10, notes or ["Email, phone and a profile link found"])

    # 2. standard sections (20)
    found = {k: _has_heading(lines, v) for k, v in SECTIONS.items()}
    s, notes = 0, []
    s += 3 if found["summary"] else 0
    s += 5 if found["experience"] or found["projects"] else 0
    s += 4 if found["education"] else 0
    s += 3 if found["skills"] else 0
    for k, label, pr in [("summary", "Summary", 2), ("experience", "Experience", 1), ("education", "Education", 1), ("skills", "Skills", 1)]:
        if not found[k] and not (k == "experience" and found["projects"]):
            fixes.append((pr, f"Add a section headed \"{label}\". ATS software looks for standard headings."))
            notes.append(f"Missing: {label}")
    cat("sections", "Standard sections", s, 15, notes or ["Summary, experience, education and skills found"])

    # 2b. dates on experience/education (5)
    n_dates = len(DATE_RE.findall(text))
    if n_dates >= 2:
        cat("dates", "Dates and timeline", 5, 5, [f"{n_dates} date ranges found"])
    else:
        cat("dates", "Dates and timeline", 5 if n_dates == 1 else 0, 5, ["Few or no dates found"])
        fixes.append((2, "Add start and end dates to each job and course, e.g. \"Jun 2022 - Present\". ATS systems calculate your experience from them."))

    # 3. keywords (35)
    matched, missing = [], []
    if jd.strip():
        kws = jd_keywords(jd)
        matched = [k for k in kws if _contains(low, k)]
        missing = [k for k in kws if k not in matched]
        sk = set(extract_skills(jd))
        wt = {k: (1.0 if k in sk else 0.5) for k in kws}  # named skills count double the other repeated words
        frac = sum(wt[k] for k in matched) / sum(wt.values()) if kws else 1
        s = 35 * min(1, frac / 0.8)  # 80% weighted coverage earns full marks
        stuffed = [k for k in matched if len(re.findall(r"(?<![a-z0-9])" + re.escape(k.lower()) + r"(?![a-z0-9])", low)) > 8]
        if stuffed:
            s -= 5
            fixes.append((2, "Some keywords are repeated too often (" + ", ".join(stuffed[:3]) + "). Keyword stuffing is flagged by ATS and recruiters."))
        notes = [f"{len(matched)} of {len(kws)} job keywords found"]
        if missing:
            fixes.append((1, "Add these job keywords where they are true for you: " + ", ".join(missing[:8]) + "."))
        cat("keywords", "Job keyword match", s, 35, notes)
    else:
        have = extract_skills(text)
        matched = have
        s = 35 * min(1, len(have) / 15)
        notes = [f"{len(have)} recognised skills", "Add a job description for a keyword match"]
        if len(have) < 12:
            fixes.append((2, "List more of your real skills by name (tools, languages, methods). Recruiters search by these words."))
        cat("keywords", "Skills keywords", s, 35, notes)

    # 4. impact (20)
    bullet_like = [ln.strip(" \t-•*▪●–◦○■□◆◇➢➤►▶✓✔·") for ln in lines if 4 <= len(ln.split()) <= 45]
    starts = [ln.split()[0].lower().strip(",.;:") for ln in bullet_like if ln.split()]
    action = sum(1 for w in starts if w in ACTION_VERBS)
    quant = sum(1 for ln in bullet_like if _has_number(ln))
    s = 10 * min(1, action / 6) + 10 * min(1, quant / 4)
    notes = [f"{action} lines start with an action verb", f"{quant} lines include numbers"]
    if action < 6:
        fixes.append((2, "Start each point with an action verb: Built, Led, Improved, Reduced, Launched."))
    if quant < 4:
        fixes.append((2, "Add numbers to your results: \"Cut load time by 40%\", \"Served 2,000 users\", \"Handled ₹5L budget\"."))
    weak = [w for w in WEAK if w in low]
    if weak:
        s -= 2
        fixes.append((3, "Replace vague phrases (" + ", ".join(f'"{w}"' for w in weak[:3]) + ") with what you did and its result."))
    cat("impact", "Achievements and impact", s, 20, notes)

    # 5. length (10)
    if 350 <= n_words <= 900:
        s, note = 5, "Good length"
    elif 200 <= n_words < 350 or 900 < n_words <= 1200:
        s, note = 3, "A little short" if n_words < 350 else "A little long"
    else:
        s, note = 1, "Too short" if n_words < 200 else "Too long"
    if n_words < 350:
        fixes.append((2, f"Your resume has about {n_words} words. Aim for 400 to 800: add detail to your experience and projects."))
    elif n_words > 1000:
        fixes.append((3, f"Your resume has about {n_words} words. Keep it to 1 page (freshers) or 2 pages: cut older or less relevant points."))
    cat("length", "Length", s, 5, [f"{n_words} words. {note}"])

    # 6. formatting (10)
    s, notes = 10, []
    if tables:
        s -= 4; notes.append(f"{tables} table(s)")
        fixes.append((2, "Move text out of tables. Many ATS systems skip or scramble table content."))
    if images:
        s -= 2; notes.append(f"{images} image(s)")
        fixes.append((3, "Remove photos, icons and graphics. ATS cannot read them, and most Indian MNCs prefer no photo."))
    if len(ODD_CHARS.findall(text)) > 6:
        s -= 2; notes.append("Fancy symbols")
        fixes.append((3, "Use plain bullets (-) instead of special symbols or icons."))
    junk = ICON_JUNK.findall(text)
    if len(junk) >= 3:
        s -= 2; notes.append("Icon symbols read as junk")
        fixes.append((2, "Icons next to your contact details are read as junk characters (" + " ".join(dict.fromkeys(junk))[:20] + "). "
                         "Write plain text instead, e.g. \"LinkedIn: linkedin.com/in/your-name\"."))
    personal = [p for p in PERSONAL if re.search(r"\b" + re.escape(p) + r"\b", low)]
    if personal:
        s -= 2; notes.append("Personal details")
        fixes.append((2, "Remove personal details (" + ", ".join(personal[:3]) + "). They are not needed and can lead to bias."))
    if n_words < 60:
        s = 0
    cat("format", "ATS-readable format", s, 10, notes or ["No tables, images or odd symbols found"])

    base = sum(c["score"] for c in cats)
    from app.resume_checks import deep_checks

    deep = deep_checks(text, jd, kind, filename, size, tables, images, SECTIONS)
    # 75% from the weighted ATS categories, 25% from the 27-check review
    total = round(0.75 * base + 25 * deep["check_ratio"])
    grade = "Excellent" if total >= 80 else "Good" if total >= 65 else "Fair" if total >= 50 else "Needs work"
    fixes.sort(key=lambda f: f[0])
    return {
        "score": total, "grade": grade, "categories": cats,
        "fixes": [{"priority": ["", "high", "medium", "low"][p], "text": t} for p, t in fixes[:15]],
        "matched_keywords": matched[:30], "missing_keywords": missing[:20], "with_job": bool(jd.strip()), "words": n_words, "kind": kind,
        "groups": deep["groups"], "parse_rate": deep["parse_rate"], "checks_total": deep["checks_total"],
        "checks_passed": deep["checks_passed"], "checks_issues": deep["checks_issues"], "rewrites": deep["rewrites"],
    }


def docx_layout(data: bytes) -> tuple:
    """(text including tables, table count, image count) for a DOCX file."""
    import io

    import docx

    d = docx.Document(io.BytesIO(data))
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            parts.append(" | ".join(c.text for c in row.cells))
    return "\n".join(parts), len(d.tables), len(d.inline_shapes)


def pdf_images(data: bytes) -> int:
    import io

    from pypdf import PdfReader

    try:
        return sum(len(p.images) for p in PdfReader(io.BytesIO(data)).pages[:3])
    except Exception:
        return 0


def best_text(kind: str, data: bytes) -> tuple:
    from app.ai import extract_text

    if kind == "docx":
        return docx_layout(data)
    text = extract_text("pdf", data)
    links = pdf_links(data)
    if links:
        text += "\n" + "\n".join(links)
    return text, 0, pdf_images(data)


def pdf_links(data: bytes) -> list:
    """URLs behind clickable icons or words (e.g. a LinkedIn icon). Many parsers read these, so they count as contact links."""
    import io

    from pypdf import PdfReader

    out = []
    try:
        for page in PdfReader(io.BytesIO(data)).pages[:3]:
            for a in page.get("/Annots") or []:
                uri = (a.get_object().get("/A") or {}).get("/URI")
                if isinstance(uri, str) and uri.startswith(("http", "www")) and uri not in out:
                    out.append(uri[:200])
    except Exception:
        return []
    return out[:10]


def score_file(kind: str, data: bytes, jd: str = "", filename: str = "") -> dict:
    text, tables, images = best_text(kind, data)
    return analyze(text, jd, tables, images, kind, filename, len(data))


def score_text(text: str, jd: Optional[str] = "") -> dict:
    return analyze(text, jd or "", 0, 0, "builder")
