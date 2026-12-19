"""Deep resume review: 27 checks in 7 groups, plus rewrite suggestions for weak bullet points.

Rule-based, so it works without an AI key. If OPENAI_API_KEY is set, bullet rewrites come from the model instead.
Each check returns a status:
  pass  - nothing to fix
  warn  - worth improving
  fail  - likely to hurt the resume
  info  - not applicable here (e.g. needs a job description), not counted in the score
"""
import re
from collections import Counter
from datetime import date
from typing import Optional

from app.ai import _llm_json, extract_skills

MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_POINT = rf"(?:{_MON}\s*,?\s*(?:19|20)\d{{2}}|(?:0?[1-9]|1[0-2])[/-](?:19|20)\d{{2}}|(?:19|20)\d{{2}})"
RANGE_RE = re.compile(rf"({_POINT})\s*(?:-|–|—|to|till|until)\s*({_POINT}|present|current|now|ongoing|till date|date)", re.I)
STYLE_MON = re.compile(rf"\b{_MON}\s*,?\s*(?:19|20)\d{{2}}\b", re.I)
STYLE_NUM = re.compile(r"\b(?:0?[1-9]|1[0-2])[/-](?:19|20)\d{2}\b")
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
EMAIL_RE = re.compile(r"([\w.+-]+)@([\w-]+\.[\w.-]+)")

SOFT_SKILLS = ["communication", "leadership", "teamwork", "team work", "problem solving", "problem-solving", "collaboration", "time management",
               "adaptability", "critical thinking", "stakeholder management", "ownership", "attention to detail", "presentation",
               "negotiation", "mentoring", "decision making", "analytical", "creativity", "interpersonal", "customer focus"]
BUZZWORDS = ["results-driven", "result-oriented", "results oriented", "passionate", "synergy", "guru", "ninja", "rockstar", "rock star",
             "best-in-class", "best in class", "dynamic", "self-motivated", "self motivated", "detail-oriented", "go-getter", "hard working",
             "hardworking", "think outside the box", "thought leader", "visionary", "world-class", "proactive", "highly motivated"]
LEAD_WORDS = re.compile(r"\b(led|lead|managed|mentored|supervised|coordinated|headed|owned|trained|spearheaded|directed|oversaw|"
                        r"team of \d+|managing|leading|mentoring|captain|president|head of)\b", re.I)
LEVELS = [(r"\bintern(ship)?\b|\btrainee\b|\bapprentice\b", 1), (r"\bjunior\b|\bassociate\b|\bjr\.?\b", 2),
          (r"\b(engineer|developer|analyst|executive|designer|consultant|specialist)\b", 3), (r"\bsenior\b|\bsr\.?\b", 4),
          (r"\blead\b|\bprincipal\b|\bstaff\b|\barchitect\b", 5), (r"\bmanager\b|\bhead\b", 6), (r"\bdirector\b|\bvp\b|\bvice president\b|\bcto\b|\bceo\b", 7)]
MISSPELL = {"acheived": "achieved", "acheive": "achieve", "responsibilites": "responsibilities", "responsiblities": "responsibilities",
            "managment": "management", "sucessful": "successful", "succesful": "successful", "sucessfully": "successfully",
            "experiance": "experience", "developement": "development", "enviroment": "environment", "knowlege": "knowledge",
            "comunication": "communication", "communcation": "communication", "recieved": "received", "seperate": "separate",
            "excellant": "excellent", "proffessional": "professional", "profesional": "professional", "maintainance": "maintenance",
            "oppurtunity": "opportunity", "oppertunity": "opportunity", "definately": "definitely", "occured": "occurred",
            "begining": "beginning", "bussiness": "business", "buisness": "business", "commited": "committed",
            "accomodate": "accommodate", "adress": "address", "calender": "calendar", "carrer": "career", "collegue": "colleague",
            "independant": "independent", "langauge": "language", "techincal": "technical", "tecnical": "technical",
            "implmented": "implemented", "devloped": "developed", "orgnization": "organization",
            "organisaton": "organisation", "achivement": "achievement", "acheivement": "achievement", "performace": "performance",
            "accross": "across", "untill": "until", "wich": "which", "thier": "their", "recieve": "receive", "persue": "pursue"}
UNPRO_EMAIL = re.compile(r"cute|cool|baby|sexy|love|king|queen|angel|rockstar|hot|princess|prince|devil|crazy|killer|dude|sweet|smart|007|420|69", re.I)
BAD_FILENAME = re.compile(r"final|copy|\(\d\)|untitled|document|new|draft|scan|img|wa\d|whatsapp|^\d+$|download", re.I)
ACTION_VERBS = set("""achieved analysed analyzed architected automated built championed collaborated completed conducted created cut decreased
delivered designed developed directed drove enabled engineered established expanded generated grew guided handled implemented improved
increased initiated integrated launched led maintained managed mentored migrated negotiated optimised optimized organised organized owned
planned prepared presented produced raised redesigned reduced resolved restructured saved scaled secured shipped simplified solved
spearheaded streamlined supervised supported taught tested trained transformed upgraded won wrote coordinated executed oversaw boosted
accelerated deployed""".split())
WEAK_START = {"responsible for": "Led", "duties included": "Handled", "worked on": "Built", "helped with": "Supported",
              "helped": "Supported", "involved in": "Contributed to", "assisted in": "Supported", "assisted with": "Supported",
              "was part of": "Contributed to", "tasked with": "Delivered", "in charge of": "Managed", "participated in": "Contributed to",
              "did": "Completed", "made": "Created", "work on": "Built", "working on": "Building"}
STOP = set("""the and for with that this from your have will into over their about using used were been also more most such which where
while when within across other than them they then there these those through after before during under very each both only same
some any all our out who what how can may must should would could per via""".split())


def _check(key, label, status, detail, fix=""):
    return {"key": key, "label": label, "status": status, "detail": detail, "fix": fix}


def _bullets(lines: list) -> list:
    """Lines that read like sentences or bullet points (not headings or contact lines)."""
    out = []
    for ln in lines:
        s = ln.strip().lstrip("-•*▪●–◦○■□◆◇➢➤►▶✓✔· \t").strip()
        if not 4 <= len(s.split()) <= 60 or "@" in s or re.search(r"linkedin|github|https?://", s, re.I):
            continue
        if RANGE_RE.search(s) or (len(s.split()) <= 9 and YEAR_RE.search(s)):  # a job title / degree line with dates
            continue
        parts = re.split(r"[,|;/]", s)
        if len(parts) >= 4 and len(s.split()) / len(parts) <= 3:  # a comma-separated skills list
            continue
        out.append(s)
    return out


def _month_index(tok: str, end: bool = False) -> Optional[int]:
    t = tok.lower().strip()
    if t in ("present", "current", "now", "ongoing", "till date", "date"):
        d = date.today()
        return d.year * 12 + d.month
    m = re.match(rf"({_MON})\s*,?\s*((?:19|20)\d{{2}})", t)
    if m:
        return int(m.group(2)) * 12 + MONTHS[m.group(1)[:3]]
    m = re.match(r"(\d{1,2})[/-]((?:19|20)\d{2})", t)
    if m:
        return int(m.group(2)) * 12 + int(m.group(1))
    m = re.match(r"((?:19|20)\d{2})", t)
    if m:
        return int(m.group(1)) * 12 + (12 if end else 1)
    return None


def _ranges(text: str) -> list:
    """(start, end, raw) month indexes for each date range, newest first."""
    out = []
    for m in RANGE_RE.finditer(text):
        a, b = _month_index(m.group(1)), _month_index(m.group(2), end=True)
        if a and b and b >= a:
            out.append((a, b, m.group(0)))
    return sorted(out, key=lambda r: -r[1])


def _fmt_month(i: int) -> str:
    y, m = divmod(i - 1, 12)
    return f"{['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][m]} {y}"


def _heading_positions(lines: list, sections: dict) -> dict:
    pos = {}
    for i, ln in enumerate(lines):
        s = ln.strip().lower().rstrip(":").strip()
        if not 0 < len(s) <= 40:
            continue
        for k, words in sections.items():
            if k not in pos and any(s == w or s.startswith(w + " ") or s.endswith(" " + w) for w in words):
                pos[k] = i
    return pos


def _jd_title(jd: str) -> str:
    for ln in jd.splitlines():
        s = re.sub(r"^(job title|title|role|position)\s*[:\-]\s*", "", ln.strip(), flags=re.I)
        if s:
            return s if len(s.split()) <= 8 else ""
    return ""


# ---------------------------------------------------------------------------------------------
# rewrites
# ---------------------------------------------------------------------------------------------
def _rule_rewrite(line: str) -> str:
    s = line.strip().rstrip(".")
    low = s.lower()
    for weak, verb in sorted(WEAK_START.items(), key=lambda kv: -len(kv[0])):
        if low.startswith(weak + " "):
            s = verb + " " + s[len(weak):].strip()
            break
    else:
        first = s.split()[0].lower()
        if first in ("i", "we", "my"):
            s = "Delivered " + " ".join(s.split()[1:])
    s = s[0].upper() + s[1:]
    if not re.search(r"\d", s):
        s += ", improving [result] by [X%]" if not re.search(r"\b(by|resulting|improv|increas|reduc)", s, re.I) else " (add a number: [X%] / [N users])"
    return s + "."


def rewrite_suggestions(bullets: list, jd: str = "", limit: int = 5) -> dict:
    weak = []
    for b in bullets:
        words = b.split()
        if not 5 <= len(words) <= 35:
            continue
        first = words[0].lower().strip(",.;:")
        is_weak = any(b.lower().startswith(w + " ") for w in WEAK_START) or first in ("i", "we", "my")
        no_num = not re.search(r"\d", YEAR_RE.sub(" ", b))
        if is_weak or (no_num and first in ACTION_VERBS) or (no_num and first not in ACTION_VERBS and len(words) >= 7):
            weak.append(b)
        if len(weak) >= limit:
            break
    if not weak:
        return {"source": "rules", "items": []}
    ai = _llm_json(
        "You improve resume bullet points. Rewrite each one to start with a strong past-tense action verb and show impact. "
        "Never invent facts or numbers: where a number would help, put a placeholder in square brackets like [X%] or [N users]. "
        "Keep each under 30 words. Reply as JSON: {\"rewrites\": [{\"before\": str, \"after\": str}]} in the same order.",
        ("Target job:\n" + jd[:1500] + "\n\n" if jd else "") + "Bullets:\n" + "\n".join(f"- {b}" for b in weak),
    )
    if ai and isinstance(ai.get("rewrites"), list) and ai["rewrites"]:
        items = [{"before": str(r.get("before", ""))[:300], "after": str(r.get("after", ""))[:300]} for r in ai["rewrites"][:limit] if r.get("after")]
        if items:
            return {"source": "ai", "items": items}
    return {"source": "rules", "items": [{"before": b, "after": _rule_rewrite(b)} for b in weak]}


# ---------------------------------------------------------------------------------------------
# the 27 checks
# ---------------------------------------------------------------------------------------------
def deep_checks(text: str, jd: str = "", kind: str = "", filename: str = "", size: int = 0, tables: int = 0, images: int = 0,
                sections: Optional[dict] = None) -> dict:
    text = text or ""
    jd = jd or ""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    low = text.lower()
    bullets = _bullets(lines)
    n_words = len(re.findall(r"\b\w+\b", text))
    ranges = _ranges(text)
    starts = [b.split()[0].lower().strip(",.;:") for b in bullets if b.split()]
    groups = []

    # 1. ATS essentials ----------------------------------------------------------------------
    g = []
    if kind == "builder":
        g.append(_check("file_format", "File format and size", "pass", "Built here and downloaded as a text PDF or Word file, which every ATS can read."))
    elif kind in ("pdf", "docx"):
        mb = size / (1024 * 1024) if size else 0
        if mb > 2:
            g.append(_check("file_format", "File format and size", "warn", f"{kind.upper()}, {mb:.1f} MB.", "Keep the file under 2 MB. Some portals reject bigger files: compress images or export again."))
        else:
            g.append(_check("file_format", "File format and size", "pass", f"{kind.upper()}" + (f", {mb:.1f} MB" if size else "") + ". Accepted by ATS portals."))
    else:
        g.append(_check("file_format", "File format and size", "info", "File details not available."))

    junk = len(re.findall(r"[■□▪▫◆◇●○★☆✓✔✗✘➢➤►▶◀]", text))
    design_issues = ([f"{tables} table(s)"] if tables else []) + ([f"{images} image(s)"] if images else []) + (["decorative symbols"] if junk > 6 else [])
    if not design_issues:
        g.append(_check("ats_design", "ATS-friendly design", "pass", "No tables, images or decorative symbols found."))
    else:
        g.append(_check("ats_design", "ATS-friendly design", "fail" if tables else "warn", "Found " + ", ".join(design_issues) + ".",
                        "Use a single-column layout with plain text. Tables, text boxes, photos and icons are often skipped or scrambled."))

    em = EMAIL_RE.search(text)
    if not em:
        g.append(_check("pro_email", "Professional email address", "fail", "No email address found.", "Add an email at the top, ideally firstname.lastname@gmail.com."))
    else:
        local = em.group(1)
        digits = len(re.findall(r"\d", local))
        if UNPRO_EMAIL.search(local) or digits >= 4:
            g.append(_check("pro_email", "Professional email address", "warn", f"{em.group(0)} may look casual to recruiters.",
                            "Use an address based on your name, e.g. firstname.lastname@gmail.com, without nicknames or long numbers."))
        else:
            g.append(_check("pro_email", "Professional email address", "pass", f"{em.group(0)} looks professional."))

    li = re.search(r"linkedin\.com/in/([\w\-%]+)", text, re.I)
    gh = re.search(r"github\.com/([\w\-]+)", text, re.I)
    bare = re.search(r"\blinkedin\b(?!\.com)", low) and not li
    if li or gh:
        messy = li and re.search(r"-(?=[a-z]*\d)[a-z0-9]{6,}$|%", li.group(1), re.I)
        g.append(_check("header_links", "Header links", "warn" if messy else "pass",
                        "Found " + " and ".join(x for x in ["LinkedIn" if li else "", "GitHub" if gh else ""] if x) + (" (auto-generated LinkedIn URL)" if messy else "") + ".",
                        "Set a custom LinkedIn URL like linkedin.com/in/your-name in LinkedIn settings." if messy else ""))
    elif bare:
        g.append(_check("header_links", "Header links", "fail", "\"LinkedIn\" is written but the link itself is missing.", "Write the full link as text, e.g. linkedin.com/in/your-name, so an ATS can read it."))
    else:
        g.append(_check("header_links", "Header links", "warn", "No LinkedIn, GitHub or portfolio link.", "Add linkedin.com/in/your-name (and GitHub or a portfolio for tech roles) next to your phone and email."))

    if kind == "builder":
        g.append(_check("file_name", "Resume file name", "info", "Name your download like Firstname_Lastname_Resume.pdf before you send it."))
    elif filename:
        base = re.sub(r"\.(pdf|docx)$", "", filename, flags=re.I)
        letters = re.sub(r"[^a-z]", "", base.lower())
        if BAD_FILENAME.search(base) or len(letters) < 4 or letters in ("resume", "cv", "biodata"):
            g.append(_check("file_name", "Resume file name", "warn", f"\"{filename}\" does not say whose resume it is.", "Rename it to Firstname_Lastname_Resume.pdf so recruiters can find it later."))
        else:
            g.append(_check("file_name", "Resume file name", "pass", f"\"{filename}\" is clear."))
    else:
        g.append(_check("file_name", "Resume file name", "info", "File name not available."))

    styles = [n for n, rx in (("Month Year", STYLE_MON), ("MM/YYYY", STYLE_NUM)) if rx.search(text)]
    ends = {w for w in ("present", "current", "till date", "ongoing", "now") if re.search(r"(?:-|–|to)\s*" + w + r"\b", low)}
    if not ranges:
        g.append(_check("date_consistency", "Dates and links consistency", "warn", "No date ranges found.", "Add start and end dates to every job and course, e.g. \"Jun 2022 - Present\"."))
    elif len(styles) > 1 or len(ends) > 1:
        what = (" and ".join(styles) + " formats") if len(styles) > 1 else (" and ".join(f'"{e}"' for e in ends))
        g.append(_check("date_consistency", "Dates and links consistency", "warn", f"Mixed date styles: {what}.", "Use one style everywhere, e.g. \"Jan 2023 - Present\"."))
    else:
        g.append(_check("date_consistency", "Dates and links consistency", "pass", f"{len(ranges)} date ranges in one consistent style."))
    groups.append({"key": "essentials", "label": "ATS essentials", "checks": g})

    # 2. sections ------------------------------------------------------------------------------
    g = []
    pos = _heading_positions(lines, sections or {})
    need = ["experience", "education", "skills"]
    missing = [k for k in need if k not in pos and not (k == "experience" and "projects" in pos)]
    if not missing:
        g.append(_check("essential_sections", "Essential sections", "pass", "Found " + ", ".join(k.title() for k in pos) + "."))
    else:
        g.append(_check("essential_sections", "Essential sections", "fail" if len(missing) > 1 else "warn", "Missing: " + ", ".join(m.title() for m in missing) + ".",
                        "Use standard headings: Summary, Experience, Projects, Education, Skills. ATS software looks for these exact words."))
    has_phone = re.search(r"(?<!\d)(?:\+?\d[\d\s-]{8,14}\d)(?!\d)", text)
    top = " ".join(lines[:8])
    contact_top = bool(EMAIL_RE.search(top)) and bool(re.search(r"\d{5}", re.sub(r"\D", "", top) or ""))
    if em and has_phone:
        g.append(_check("contact_info", "Contact information", "pass" if contact_top else "warn",
                        "Email and phone found" + ("" if contact_top else ", but not at the top") + ".",
                        "" if contact_top else "Put your name, phone, email, city and LinkedIn in the first lines, not in a footer or side column."))
    else:
        g.append(_check("contact_info", "Contact information", "fail", "Missing " + " and ".join(x for x in ["email" if not em else "", "phone number" if not has_phone else ""] if x) + ".",
                        "Add your phone with country code (+91) and email at the top."))
    order_issue = ""
    if "summary" in pos and "experience" in pos and pos["summary"] > pos["experience"]:
        order_issue = "Summary comes after Experience."
    elif "experience" in pos and "education" in pos and len(ranges) >= 3 and pos["education"] < pos["experience"]:
        order_issue = "Education comes before Experience, though you have several roles."
    elif "skills" in pos and pos["skills"] > len(lines) * 0.9 and len(lines) > 30:
        order_issue = "Skills are at the very end."
    if len(pos) < 2:
        g.append(_check("section_order", "Section order", "info", "Not enough headings to judge the order."))
    elif order_issue:
        g.append(_check("section_order", "Section order", "warn", order_issue, "A common order is Summary, Experience, Projects, Skills, Education. Freshers can put Education and Projects first."))
    else:
        g.append(_check("section_order", "Section order", "pass", "Sections are in a logical order."))
    groups.append({"key": "sections", "label": "Resume sections", "checks": g})

    # 3. content -------------------------------------------------------------------------------
    g = []
    bad_lines = sum(1 for ln in lines if re.search(r"[�■-◿-]", ln) or (len(ln.strip()) <= 2 and not ln.strip().isalnum()))
    rate = 0 if n_words < 60 else round(100 * (1 - bad_lines / max(1, len(lines))))
    if n_words < 60:
        g.append(_check("parse_rate", "ATS parse rate", "fail", "Almost no text could be read.", "This looks like a scanned or image PDF. Export a text PDF or DOCX instead."))
    else:
        g.append(_check("parse_rate", "ATS parse rate", "pass" if rate >= 95 else "warn" if rate >= 80 else "fail", f"About {rate}% of your resume was read cleanly.",
                        "" if rate >= 95 else "Remove icons, special fonts and text boxes. Those lines came through as junk characters."))
    quant = [b for b in bullets if re.search(r"\d", YEAR_RE.sub(" ", b)) and not re.search(r"\+?\d[\d\s-]{9,}", b)]
    ratio = len(quant) / max(1, len(bullets))
    g.append(_check("quantify", "Quantifying impact", "pass" if ratio >= 0.3 and len(quant) >= 3 else "warn" if quant else "fail",
                    f"{len(quant)} of {len(bullets)} points include a number.",
                    "" if ratio >= 0.3 and len(quant) >= 3 else "Add numbers to at least a third of your points: %, ₹, users, time saved. See the rewrite suggestions below."))
    verb_rep = [w for w, n in Counter(starts).items() if n >= 4]
    words = [w for w in re.findall(r"[a-z]{5,}", low) if w not in STOP]
    skills_l = {s.lower() for s in extract_skills(text)}
    word_rep = [w for w, n in Counter(words).most_common(8) if n >= 7 and w not in skills_l and w not in ("experience", "project", "projects", "university", "college")]
    if verb_rep or word_rep:
        detail = []
        if verb_rep:
            detail.append("Points often start with " + ", ".join(f'"{w}"' for w in verb_rep[:3]))
        if word_rep:
            detail.append("Repeated words: " + ", ".join(word_rep[:4]))
        g.append(_check("repetition", "Repetition of words and phrases", "warn", ". ".join(detail) + ".", "Vary your verbs (Built, Led, Cut, Launched, Automated) and drop repeated filler words."))
    else:
        g.append(_check("repetition", "Repetition of words and phrases", "pass", "Good variety of words and verbs."))
    typos = []
    for wrong, right in MISSPELL.items():
        if right and re.search(r"\b" + wrong + r"\b", low):
            typos.append(f"{wrong} → {right}")
    doubled = re.findall(r"\b(\w{2,})\s+\1\b", low)
    lower_i = len(re.findall(r"(?<![\w.@/])i(?=\s+(?:am|have|was|worked|did|led|built)\b)", text))
    issues = typos[:6] + ([f'repeated word "{doubled[0]} {doubled[0]}"'] if doubled else []) + (['lowercase "i"'] if lower_i else [])
    g.append(_check("spelling", "Spelling and grammar", "pass" if not issues else "fail" if len(issues) >= 3 else "warn",
                    "No common spelling mistakes found." if not issues else "Found: " + "; ".join(issues) + ".",
                    "" if not issues else "Fix these, then read the resume aloud once. Recruiters often reject resumes with typos."))
    long_b = [b for b in bullets if len(b.split()) > 35]
    dot = sum(1 for b in bullets if b.endswith("."))
    mixed = bullets and 0.25 < dot / len(bullets) < 0.75 and len(bullets) >= 6
    if long_b or mixed:
        d = ([f"{len(long_b)} point(s) are longer than 35 words"] if long_b else []) + (["some points end with a full stop and some do not"] if mixed else [])
        g.append(_check("bullets", "Bullet length and consistency", "warn", "; ".join(d).capitalize() + ".", "Keep each point to 1 or 2 lines (15 to 30 words), and end all of them the same way."))
    elif len(bullets) < 4:
        g.append(_check("bullets", "Bullet length and consistency", "warn", "Very few bullet points found.", "Describe each role or project in 3 to 5 short bullet points."))
    else:
        g.append(_check("bullets", "Bullet length and consistency", "pass", f"{len(bullets)} points with a consistent length and style."))
    groups.append({"key": "content", "label": "Content", "checks": g})

    # 4. job tailoring -------------------------------------------------------------------------
    g = []
    if jd.strip():
        jd_l = jd.lower()
        hard = [h for h in extract_skills(jd) if h.lower() not in SOFT_SKILLS]
        have = {s.lower() for s in extract_skills(text)}
        hit = [s for s in hard if s.lower() in have or re.search(r"(?<![a-z0-9])" + re.escape(s.lower()) + r"(?![a-z0-9])", low)]
        miss = [s for s in hard if s not in hit]
        frac = len(hit) / max(1, len(hard))
        g.append(_check("hard_skills", "Hard skills match", "info" if not hard else "pass" if frac >= 0.7 else "warn" if frac >= 0.4 else "fail",
                        "No specific tools named in the job." if not hard else f"{len(hit)} of {len(hard)} skills from the job found.",
                        "" if not miss else "Add where true: " + ", ".join(miss[:8]) + "."))
        soft_jd = [s for s in SOFT_SKILLS if s in jd_l]
        soft_hit = [s for s in soft_jd if s in low]
        soft_miss = [s for s in soft_jd if s not in soft_hit]
        g.append(_check("soft_skills", "Soft skills match", "info" if not soft_jd else "pass" if not soft_miss else "warn",
                        "The job does not name soft skills." if not soft_jd else f"{len(soft_hit)} of {len(soft_jd)} soft skills from the job found.",
                        "" if not soft_miss else "Show these through an example in a bullet, not just a list: " + ", ".join(soft_miss[:5]) + "."))
        title = _jd_title(jd)
        top_l = " ".join(lines[:6]).lower()
        if title:
            core = [w for w in re.findall(r"[a-z]+", title.lower()) if w not in STOP and len(w) > 2]
            ok = core and sum(1 for w in core if w in top_l) >= max(1, len(core) - 1)
            g.append(_check("job_title", "Tailored job title", "pass" if ok else "warn",
                            f"Your headline {'matches' if ok else 'does not match'} \"{title}\".",
                            "" if ok else f"Put the job title under your name, e.g. \"{title}\", if it fits your experience."))
        else:
            g.append(_check("job_title", "Tailored job title", "info", "Could not find a job title in the description."))
    else:
        for k, lbl in (("hard_skills", "Hard skills match"), ("soft_skills", "Soft skills match"), ("job_title", "Tailored job title")):
            g.append(_check(k, lbl, "info", "Paste a job description or pick a job to run this check."))
    action = sum(1 for w in starts if w in ACTION_VERBS or MISSPELL.get(w) in ACTION_VERBS)
    aratio = action / max(1, len(starts))
    g.insert(2, _check("action_verbs", "Action verbs", "pass" if aratio >= 0.5 and action >= 4 else "warn" if action >= 2 else "fail",
                       f"{action} of {len(starts)} points start with an action verb.",
                       "" if aratio >= 0.5 and action >= 4 else "Start points with verbs like Built, Led, Reduced, Launched, Automated instead of \"Responsible for\"."))
    groups.append({"key": "tailoring", "label": "Job tailoring", "checks": g})

    # 5. recruiter red flags -------------------------------------------------------------------
    g = []
    buzz = [b for b in BUZZWORDS if b in low]
    n_skills = len(extract_skills(text))
    claims = re.findall(r"\b(expert|mastery|master of|proficient in all|100% accuracy|guaranteed)\b", low)
    cred = buzz[:4] + claims[:2]
    g.append(_check("credibility", "Resume credibility", "pass" if len(cred) <= 1 and n_skills <= 40 else "warn",
                    "Claims are backed by specifics." if len(cred) <= 1 and n_skills <= 40 else
                    ("Buzzwords: " + ", ".join(f'"{c}"' for c in cred) + ". " if cred else "") + (f"{n_skills} skills listed. " if n_skills > 40 else ""),
                    "" if len(cred) <= 1 and n_skills <= 40 else "Swap adjectives for proof: what you built and its result. Keep only skills you can discuss in an interview."))
    job_ranges = [r for r in ranges if r[1] - r[0] < 120]
    short = [r for r in job_ranges if r[1] - r[0] < 11 and not re.search(r"intern", text[max(0, text.find(r[2]) - 120):text.find(r[2]) + 60], re.I)]
    if len(job_ranges) < 2:
        g.append(_check("interview_risk", "Interview risk signals", "info", "Not enough dated roles to judge job changes."))
    elif len(short) >= 3:
        g.append(_check("interview_risk", "Interview risk signals", "warn", f"{len(short)} roles lasted under a year. Recruiters may ask why.",
                        "Group short contracts under one heading (e.g. \"Freelance\"), or add a short reason (project ended, company closed)."))
    else:
        g.append(_check("interview_risk", "Interview risk signals", "pass", "No pattern of very short job stints."))
    bench = {"400 to 900 words": 400 <= n_words <= 900, "4+ points with numbers": len(quant) >= 4,
             "8+ named skills": n_skills >= 8, "6+ action verbs": action >= 6}
    met = [k for k, v in bench.items() if v]
    g.append(_check("benchmark", "Peer benchmarking", "pass" if len(met) >= 4 else "warn" if len(met) >= 2 else "fail",
                    f"Meets {len(met)} of 4 marks that strong resumes usually hit.",
                    "" if len(met) == 4 else "Missing: " + ", ".join(k for k, v in bench.items() if not v) + "."))
    name_words = [w.lower() for w in re.findall(r"[A-Za-z]{3,}", lines[0])][:3] if lines else []
    if li:
        slug = li.group(1).lower()
        match = any(w in slug for w in name_words)
        g.append(_check("linkedin_match", "LinkedIn profile match", "pass" if match else "warn",
                        "LinkedIn link matches your name." if match else "LinkedIn link does not seem to match the name at the top.",
                        "Make sure your LinkedIn headline, current role and dates match this resume. Recruiters compare them." if match else
                        "Check the link is yours and set a custom URL with your name."))
    else:
        g.append(_check("linkedin_match", "LinkedIn profile match", "warn", "No LinkedIn profile to compare.", "Add your LinkedIn and keep its job titles and dates the same as your resume."))
    groups.append({"key": "red_flags", "label": "Recruiter red flags", "checks": g})

    # 6. bias ----------------------------------------------------------------------------------
    g = []
    now = date.today().year
    years = [int(y) for y in YEAR_RE.findall(text) if 1950 <= int(y) <= now]
    personal = [p for p in ("date of birth", "dob", "age:", "marital status", "religion", "caste", "gender", "father's name", "nationality") if p in low]
    old = years and min(years) < now - 20
    if personal or images or old:
        d = (["personal details: " + ", ".join(personal[:3])] if personal else []) + (["a photo or image"] if images else []) + ([f"dates going back to {min(years)}"] if old else [])
        g.append(_check("age_bias", "Age and date bias", "warn", "Contains " + "; ".join(d) + ".",
                        "Remove date of birth, photo and personal details. Show the last 10 to 15 years of work; older roles can be listed without dates."))
    else:
        g.append(_check("age_bias", "Age and date bias", "pass", "No details that invite age or personal bias."))
    gaps = []
    srt = sorted(ranges, key=lambda r: r[0])
    covered = srt[0][1] if srt else 0
    for a, b, _ in srt[1:]:
        if a - covered > 6:
            gaps.append((covered, a))
        covered = max(covered, b)
    if len(ranges) < 2:
        g.append(_check("gaps", "Employment gaps", "info", "Not enough dated entries to check for gaps."))
    elif gaps:
        g.append(_check("gaps", "Employment gaps", "warn", "Gap" + ("s" if len(gaps) > 1 else "") + ": " + ", ".join(f"{_fmt_month(a)} to {_fmt_month(b)}" for a, b in gaps[:3]) + ".",
                        "Add a one-line note for gaps over 6 months (course, freelance work, family, health). An explained gap is rarely a problem."))
    else:
        g.append(_check("gaps", "Employment gaps", "pass", "No gaps longer than 6 months."))
    groups.append({"key": "bias", "label": "Bias and discrimination", "checks": g})

    # 7. seniority -----------------------------------------------------------------------------
    g = []
    seq = []
    for ln in lines:
        if len(ln.split()) > 10:
            continue
        lv = max((lvl for rx, lvl in LEVELS if re.search(rx, ln, re.I)), default=0)
        if lv:
            seq.append(lv)
    if len(set(seq)) < 2:
        g.append(_check("progression", "Career progression", "info", "One level of role found." if seq else "No job titles found to compare.",
                        "Show growth inside a role too: bigger scope, promotions, new responsibilities."))
    elif seq[0] >= seq[-1]:
        g.append(_check("progression", "Career progression", "pass", "Your roles show steady growth."))
    else:
        g.append(_check("progression", "Career progression", "warn", "Your most recent role looks more junior than an earlier one.",
                        "If this was a career switch, say so in your summary. Otherwise list roles newest first."))
    skill_list = extract_skills(text)
    body = " ".join(b for b in bullets if len(b.split()) >= 7).lower()
    proven = [s for s in skill_list if re.search(r"(?<![a-z0-9])" + re.escape(s.lower()) + r"(?![a-z0-9])", body)]
    pr = len(proven) / max(1, len(skill_list))
    g.append(_check("skills_evidence", "Skills evidence", "info" if not skill_list else "pass" if pr >= 0.5 else "warn",
                    "No named skills found." if not skill_list else f"{len(proven)} of {len(skill_list)} skills are shown in your experience or projects.",
                    "" if pr >= 0.5 or not skill_list else "Mention key skills inside bullets, e.g. \"Built a dashboard in React and Node.js\", not only in the skills list."))
    leads = LEAD_WORDS.findall(text)
    g.append(_check("leadership", "Leadership signals", "pass" if len(leads) >= 2 else "warn",
                    f"{len(leads)} leadership signal(s) found." if leads else "No leadership examples found.",
                    "" if len(leads) >= 2 else "Add a time you led, mentored, coordinated or owned something: a team, a club, a launch, a college event."))
    groups.append({"key": "seniority", "label": "Seniority and impact", "checks": g})

    # summary ----------------------------------------------------------------------------------
    allc = [c for gr in groups for c in gr["checks"]]
    counted = [c for c in allc if c["status"] != "info"]
    pts = sum(1 if c["status"] == "pass" else 0.5 if c["status"] == "warn" else 0 for c in counted)
    for gr in groups:
        gr["passed"] = sum(1 for c in gr["checks"] if c["status"] == "pass")
        gr["issues"] = sum(1 for c in gr["checks"] if c["status"] in ("warn", "fail"))
    return {
        "groups": groups, "parse_rate": rate,
        "checks_total": len(allc), "checks_passed": sum(1 for c in allc if c["status"] == "pass"),
        "checks_issues": sum(1 for c in allc if c["status"] in ("warn", "fail")),
        "check_ratio": pts / len(counted) if counted else 1,
        "rewrites": rewrite_suggestions(bullets, jd),
    }
