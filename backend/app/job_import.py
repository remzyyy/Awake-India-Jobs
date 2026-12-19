"""Copy open jobs from companies' own careers pages into the portal.

Sources are public job-board APIs that companies publish so their jobs can be shown elsewhere:
Greenhouse, Lever and Ashby (no key needed), plus the Adzuna India feed (free API key) for jobs of
every kind, including sales, marketing, support, finance and operations. Candidates apply on the
company's own site; we never scrape pages or copy jobs from other job portals.
"""
import asyncio
import html
import json
import logging
import re
from datetime import datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app import ai
from app.core import SessionLocal, settings
from app.job_categories import categorize
from app.models import Company, Job, JobSource

log = logging.getLogger("awake.import")
logging.getLogger("httpx").setLevel(logging.WARNING)  # httpx logs full URLs, which would include API keys

KINDS = ("greenhouse", "lever", "ashby", "adzuna")
LABELS = {"greenhouse": "Greenhouse", "lever": "Lever", "ashby": "Ashby", "adzuna": "Adzuna"}
# Skill names that are also everyday words; keep them only when the text clearly means the skill.
AMBIGUOUS = {"go": r"\bgolang\b|\bGo (language|developer|programming)|\bGo,|, Go\b", "r": r"\bR (programming|language|studio)|, R,|\bRStudio\b", "c": r"\bC (programming|language)|\bC/C\+\+"}
KEEP_DAYS = 45  # an imported job stays live this long after we last saw it on the company's board
MAX_PER_SOURCE = 400

# Public boards checked when the portal first starts (the admin can add or switch off any of them).
DEFAULT_SOURCES = [
    ("greenhouse", "razorpaysoftwareprivatelimited", "Razorpay"),
    ("greenhouse", "groww", "Groww"),
    ("greenhouse", "hackerrank", "HackerRank"),
    ("greenhouse", "druva", "Druva"),
    ("greenhouse", "rubrik", "Rubrik"),
    ("greenhouse", "gitlab", "GitLab"),
    ("greenhouse", "stripe", "Stripe"),
    ("greenhouse", "databricks", "Databricks"),
    ("lever", "paytm", "Paytm"),
    ("lever", "meesho", "Meesho"),
    ("lever", "cred", "CRED"),
    ("lever", "zeta", "Zeta"),
    ("lever", "mindtickle", "Mindtickle"),
    ("ashby", "atlan", "Atlan"),
    # added 2026-12: boards checked to have open jobs in India
    ("greenhouse", "okta", "Okta"), ("greenhouse", "mongodb", "MongoDB"), ("greenhouse", "zscaler", "Zscaler"), ("ashby", "sarvam", "Sarvam AI"),
    ("greenhouse", "sigmoid", "Sigmoid"), ("greenhouse", "inmobi", "InMobi"), ("greenhouse", "zetaglobal", "Zeta Global"), ("greenhouse", "toast", "Toast"),
    ("ashby", "snowflake", "Snowflake"), ("ashby", "openai", "OpenAI"), ("greenhouse", "twilio", "Twilio"), ("greenhouse", "newrelic", "New Relic"),
    ("greenhouse", "sumologic", "Sumo Logic"), ("greenhouse", "elastic", "Elastic"), ("lever", "fampay", "FamPay"), ("ashby", "clickhouse", "ClickHouse"),
    ("greenhouse", "airbnb", "Airbnb"), ("greenhouse", "agoda", "Agoda"), ("greenhouse", "datadog", "Datadog"), ("ashby", "elevenlabs", "ElevenLabs"),
    ("greenhouse", "coinbase", "Coinbase"), ("greenhouse", "samsara", "Samsara"), ("lever", "outreach", "Outreach"), ("greenhouse", "observeai", "Observe.AI"),
    ("greenhouse", "figma", "Figma"), ("lever", "pocketfm", "Pocket FM"), ("greenhouse", "duolingo", "Duolingo"), ("ashby", "notion", "Notion"),
    ("greenhouse", "purestorage", "Everpure (Pure Storage)"), ("greenhouse", "celonis", "Celonis"), ("greenhouse", "fivetran", "Fivetran"),
    ("greenhouse", "netskope", "Netskope"), ("greenhouse", "appian", "Appian"), ("greenhouse", "deliveroo", "Deliveroo"), ("greenhouse", "commvault", "Commvault"),
    ("greenhouse", "zuora", "Zuora"), ("greenhouse", "anthropic", "Anthropic"), ("greenhouse", "bitwarden", "Bitwarden"), ("greenhouse", "singlestore", "SingleStore"),
    ("ashby", "harvey", "Harvey"), ("greenhouse", "yugabyte", "YugabyteDB"), ("greenhouse", "braze", "Braze"), ("greenhouse", "bitgo", "BitGo"),
    ("greenhouse", "mixpanel", "Mixpanel"), ("greenhouse", "starburst", "Starburst"), ("greenhouse", "launchdarkly", "LaunchDarkly"), ("greenhouse", "neo4j", "Neo4j"),
    ("ashby", "temporal", "Temporal"), ("greenhouse", "scaleai", "Scale AI"), ("ashby", "writer", "Writer"), ("ashby", "langchain", "LangChain"),
]
# Adzuna India categories: these bring in the non-tech roles (they run once an Adzuna key is set).
ADZUNA_CATEGORIES = ["sales-jobs", "pr-advertising-marketing-jobs", "customer-services-jobs", "accounting-finance-jobs", "hr-jobs", "admin-jobs",
                     "logistics-warehouse-jobs", "teaching-jobs", "healthcare-nursing-jobs", "it-jobs", "engineering-jobs", "retail-jobs"]

_CITIES = None


def _india_words() -> set:
    global _CITIES
    if _CITIES is None:
        try:
            data = json.loads((Path(__file__).resolve().parent / "data" / "india_locations.json").read_text(encoding="utf-8"))
            _CITIES = {c.split(",")[0].strip().lower() for c in data if c}
        except Exception:
            _CITIES = set()
        _CITIES |= {"india", "bengaluru", "bangalore", "gurgaon", "gurugram", "mumbai", "new delhi", "delhi", "noida", "pune", "hyderabad", "chennai", "kolkata"}
        _CITIES -= {"remote", "hybrid", "onsite", "on-site", "anywhere", "worldwide", "global"}
    return _CITIES


def in_india(location: str, country: str = "") -> bool:
    if country:
        return country.upper() in ("IN", "IND", "INDIA")
    low = (location or "").lower()
    if "india" in low:
        return True
    parts = re.split(r"[,;/|()\-]+", low)
    words = _india_words()
    return any(p.strip() in words for p in parts if p.strip())


class _Text(HTMLParser):
    """HTML job description -> the small markdown our RichText shows (paragraphs, **headings**, - bullets)."""

    def __init__(self):
        super().__init__()
        self.out, self.bold = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "div", "br", "h1", "h2", "h3", "h4", "h5", "ul", "ol", "tr"):
            self.out.append("\n")
        if tag == "li":
            self.out.append("\n- ")
        if tag in ("h1", "h2", "h3", "h4", "h5", "strong", "b"):
            self.bold += 1
            self.out.append("**")

    def handle_endtag(self, tag):
        if tag in ("h1", "h2", "h3", "h4", "h5", "strong", "b") and self.bold:
            self.bold -= 1
            self.out.append("**")
        if tag in ("p", "div", "h1", "h2", "h3", "h4", "h5", "ul", "ol"):
            self.out.append("\n")

    def handle_data(self, data):
        self.out.append(re.sub(r"\s+", " ", data))


def html_to_text(raw: str) -> str:
    if not raw:
        return ""
    if "&lt;" in raw:  # Greenhouse sends the HTML escaped
        raw = html.unescape(raw)
    p = _Text()
    p.feed(raw)
    t = "".join(p.out)
    t = re.sub(r"\*\*\s*\*\*", "", t)  # empty bold
    t = re.sub(r"\*\*(\s*)([^*\n]*?)(\s*)\*\*", lambda m: f"{m.group(1)}**{m.group(2)}**{m.group(3)}" if m.group(2) else "", t)
    lines = [ln.strip() for ln in t.split("\n")]
    lines = [ln for ln in lines if ln not in ("-", "- **", "**")]
    t = "\n".join(lines)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t[:20000]


def work_mode_of(*texts) -> str:
    low = " ".join(t or "" for t in texts).lower()
    if "hybrid" in low:
        return "Hybrid"
    if "remote" in low:
        return "Remote"
    return "Onsite"


def job_type_of(text: str) -> str:
    if re.search(r"\bintern(ship)?s?\b", text or "", re.I):
        return "Internship"
    low = (text or "").lower().replace("_", "").replace("-", "").replace(" ", "")
    if "parttime" in low:
        return "Part-time"
    if "contract" in low or "temporary" in low:
        return "Contractual / Temporary"
    return "Full-time"


def exp_of(title: str, text: str) -> float:
    m = re.search(r"(\d{1,2})\s*\+?\s*(?:-|to)?\s*\d{0,2}\s*\+?\s*(?:years|yrs)", text or "", re.I)
    if m and int(m.group(1)) <= 20:
        return float(m.group(1))
    low = (title or "").lower()
    if "intern" in low or "fresher" in low or "trainee" in low:
        return 0.0
    if re.search(r"\b(senior|sr\.?|lead|principal|staff)\b", low):
        return 5.0
    return 0.0


def _date(v) -> Optional[datetime]:
    try:
        if isinstance(v, (int, float)):
            return datetime.utcfromtimestamp(v / 1000 if v > 1e11 else v)
        if v:
            d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            return d.astimezone().replace(tzinfo=None) if d.tzinfo else d
    except Exception:
        pass
    return None


def _client() -> httpx.Client:
    return httpx.Client(timeout=25, follow_redirects=True, headers={"User-Agent": "job-board-importer/1.0", "Accept": "application/json"})


# ---------- fetchers: each returns a list of plain dicts ----------
def fetch_greenhouse(handle: str, company: str) -> list:
    with _client() as c:
        r = c.get(f"https://boards-api.greenhouse.io/v1/boards/{handle}/jobs", params={"content": "true"})
        r.raise_for_status()
        jobs = r.json().get("jobs", [])
    out = []
    for j in jobs:
        dept = ", ".join(d.get("name", "") for d in j.get("departments") or [])
        out.append({"id": str(j["id"]), "title": j.get("title", ""), "company": (company or j.get("company_name") or "").strip(),  # our clean name first: boards say e.g. "Rubrik Job Board"
                    "location": (j.get("location") or {}).get("name", ""), "description": html_to_text(j.get("content", "")),
                    "url": j.get("absolute_url"), "department": dept, "posted": _date(j.get("first_published") or j.get("updated_at")),
                    "job_type": "", "country": ""})
    return out


def fetch_lever(handle: str, company: str) -> list:
    with _client() as c:
        r = c.get(f"https://api.lever.co/v0/postings/{handle}", params={"mode": "json"})
        r.raise_for_status()
        jobs = r.json()
    out = []
    for j in jobs:
        cat = j.get("categories") or {}
        parts = [html_to_text(j.get("description", ""))]
        for lst in j.get("lists") or []:
            parts.append(f"**{lst.get('text', '').strip()}**\n" + html_to_text(lst.get("content", "")))
        if j.get("additional"):
            parts.append(html_to_text(j["additional"]))
        sal = j.get("salaryRange") or {}
        out.append({"id": j["id"], "title": j.get("text", ""), "company": company, "location": cat.get("location", ""),
                    "description": "\n\n".join(p for p in parts if p), "url": j.get("hostedUrl") or j.get("applyUrl"),
                    "department": cat.get("department") or cat.get("team") or "", "posted": _date(j.get("createdAt")),
                    "job_type": cat.get("commitment", ""), "country": j.get("country") or "", "workplace": j.get("workplaceType", ""),
                    "salary": (sal.get("min"), sal.get("max")) if sal.get("currency") == "INR" and "year" in (sal.get("interval") or "") else None})
    return out


def fetch_ashby(handle: str, company: str) -> list:
    with _client() as c:
        r = c.get(f"https://api.ashbyhq.com/posting-api/job-board/{handle}")
        r.raise_for_status()
        jobs = r.json().get("jobs", [])
    out = []
    for j in jobs:
        if j.get("isListed") is False:
            continue
        locs = [j.get("location", "")] + [s.get("location", "") for s in j.get("secondaryLocations") or [] if isinstance(s, dict)]
        india = next((x for x in locs if in_india(x)), "")
        addr = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry", "")
        out.append({"id": j["id"], "title": j.get("title", ""), "company": company, "location": india or j.get("location", ""),
                    "description": html_to_text(j.get("descriptionHtml", "")) or j.get("descriptionPlain", ""), "url": j.get("jobUrl") or j.get("applyUrl"),
                    "department": j.get("department") or j.get("team") or "", "posted": _date(j.get("publishedAt")),
                    "job_type": j.get("employmentType", ""), "country": "IN" if india or addr.lower() == "india" else "",
                    "workplace": j.get("workplaceType") or ("remote" if j.get("isRemote") else "")})
    return out


def fetch_adzuna(handle: str, company: str) -> list:
    if not (settings.ADZUNA_APP_ID and settings.ADZUNA_APP_KEY):
        raise RuntimeError("Adzuna API key not set (ADZUNA_APP_ID and ADZUNA_APP_KEY in backend/.env)")
    out = []
    with _client() as c:
        for page in range(1, max(1, settings.ADZUNA_PAGES) + 1):
            params = {"app_id": settings.ADZUNA_APP_ID, "app_key": settings.ADZUNA_APP_KEY, "results_per_page": 50, "max_days_old": 30, "sort_by": "date"}
            want = handle[8:].strip() if handle.startswith("company:") else ""
            if want:  # search the name, then keep only that company's jobs
                params["what"] = want
            elif handle and handle != "all":
                params["category"] = handle
            r = c.get(f"https://api.adzuna.com/v1/api/jobs/in/search/{page}", params=params)
            if r.status_code >= 400:
                raise RuntimeError(f"Adzuna said {r.status_code}: {r.text[:160]}".replace(settings.ADZUNA_APP_KEY, "***"))
            res = r.json().get("results", [])
            raw = len(res)
            if want:
                res = [x for x in res if want.lower() in ((x.get("company") or {}).get("display_name") or "").lower()]
            for j in res:
                smin, smax = j.get("salary_min"), j.get("salary_max")
                out.append({"id": str(j["id"]), "title": html_to_text(j.get("title", "")), "company": (j.get("company") or {}).get("display_name", ""),
                            "location": (j.get("location") or {}).get("display_name", ""), "description": html_to_text(j.get("description", "")),
                            "url": j.get("redirect_url"), "department": (j.get("category") or {}).get("label", ""), "posted": _date(j.get("created")),
                            "job_type": j.get("contract_time") or "", "country": "IN",
                            "salary": (smin, smax) if smin and not j.get("salary_is_predicted") in ("1", 1, True) else None})
            if raw < 50:
                break
    return out


FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever, "ashby": fetch_ashby, "adzuna": fetch_adzuna}


def parse_board_url(text: str) -> Optional[tuple]:
    """'https://jobs.lever.co/paytm' -> ('lever', 'paytm'). Also takes 'greenhouse:stripe'."""
    text = (text or "").strip()
    m = re.match(r"^adzuna-company\s*:\s*(.{2,80})$", text, re.I)
    if m:
        return "adzuna", "company:" + m.group(1).strip()
    m = re.match(r"^(greenhouse|lever|ashby|adzuna)\s*[:/]\s*([\w.-]+)$", text, re.I)
    if m:
        return m.group(1).lower(), m.group(2)
    if not text.startswith("http"):
        text = "https://" + text
    u = urlparse(text)
    host, parts = u.netloc.lower(), [p for p in u.path.split("/") if p]
    if "greenhouse.io" in host:
        if "for" in (u.query or ""):
            m = re.search(r"for=([\w.-]+)", u.query)
            if m:
                return "greenhouse", m.group(1)
        if host.startswith("boards-api.") and len(parts) >= 3:
            return "greenhouse", parts[2]
        if parts and parts[0] != "embed":
            return "greenhouse", parts[0]
    if "lever.co" in host and parts:
        return "lever", parts[-1] if host.startswith("api.") else parts[0]
    if "ashbyhq.com" in host and parts:
        return "ashby", parts[-1] if host.startswith("api.") else parts[0]
    return None


# ---------- saving ----------
def company_for(db: Session, name: str, website: str = "") -> Company:
    name = (name or "").strip()[:120] or "Company"
    low = name.lower()
    c = db.query(Company).filter(func.lower(Company.name) == low).first()
    if not c:
        c = next((x for x in db.query(Company).filter(Company.aliases.ilike(f"%{name}%")).all()
                  if low in [a.strip().lower() for a in (x.aliases or "").split(",")]), None)
    if not c:
        c = Company(name=name, website=website, status="approved", source="careers", country="India", description="")
        db.add(c)
        db.flush()
    elif c.status != "approved" and c.source != "platform":
        c.status = "approved"
    return c


def _salary_lpa(pair):
    if not pair:
        return None, None
    lo, hi = pair
    conv = lambda v: round(float(v) / 100000, 1) if v else None  # noqa: E731
    return conv(lo), conv(hi or lo)


def _dup_key(company: str, title: str, location: str) -> tuple:
    norm = lambda s: re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()  # noqa: E731
    return ("job", norm(company), norm(title), norm(location))


def run_source(db: Session, src: JobSource, notify_alerts: bool = True) -> dict:
    """Fetch one board, add new jobs, refresh the ones still listed and close the ones the company removed."""
    from app.services import fan_out_job_alerts, refresh_job_embedding, set_job_skills

    now = datetime.utcnow()
    first_run = src.last_run is None
    try:
        rows = FETCHERS[src.kind](src.handle, src.company_name)
    except Exception as e:  # keep the old jobs; try again next time
        msg = re.sub(r"\s*for url '[^']*'", "", str(e)).split("\nFor more information")[0]  # never store or log the API key
        src.last_run, src.last_error = now, msg[:300]
        db.commit()
        log.warning("Job import failed for %s:%s: %s", src.kind, src.handle, msg)
        return {"added": 0, "updated": 0, "closed": 0, "error": src.last_error}
    if src.india_only:
        rows = [r for r in rows if in_india(r["location"], r.get("country", ""))]
    rows = [r for r in rows if r.get("title") and r.get("url") and r.get("company")][:MAX_PER_SOURCE]
    existing = {j.external_id: j for j in db.query(Job).filter(Job.source == src.kind, Job.source_id == src.id)}
    seen, added, updated, new_jobs = set(), 0, 0, []
    taken = set()  # Adzuna lists one job under several categories, and agencies repost it: keep a single copy
    if src.kind == "adzuna":
        for j in (db.query(Job).options(joinedload(Job.company))
                  .filter(Job.source == "adzuna", Job.source_id != src.id, Job.status == "published")):
            taken |= {("id", j.external_id), _dup_key(j.company.name if j.company else "", j.title, j.location)}
    for r in rows:
        ext = str(r["id"])
        if src.kind == "adzuna":
            keys = {("id", ext), _dup_key(r["company"], r["title"], re.sub(r"\s+", " ", r["location"] or "India").strip()[:120])}
            if keys & taken:
                continue  # another feed (or an earlier row) already has it; our own old copy closes below
            taken |= keys
        seen.add(ext)
        cat = categorize(r["title"], r.get("department", ""))
        lo, hi = _salary_lpa(r.get("salary"))
        desc = r["description"] or f"{r['title']} at {r['company']}. See the full job description on the company's careers page."
        loc = re.sub(r"\s+", " ", r["location"] or "India").strip()[:120]
        j = existing.get(ext)
        if j is None:
            j = Job(source=src.kind, source_id=src.id, external_id=ext, company=company_for(db, r["company"]), status="published",
                    posted_at=min(r.get("posted") or now, now), created_at=now, views=0, openings=1)
            db.add(j)
            added += 1
            new_jobs.append(j)
        else:
            updated += 1
            if j.company is None or j.company.name.strip().lower() != r["company"].strip().lower():
                j.company = company_for(db, r["company"])  # the source's company name was cleaned up: keep all its jobs under one company
        j.title, j.description, j.location, j.apply_url = r["title"][:200], desc, loc, r["url"]
        j.work_mode = work_mode_of(r.get("workplace", ""), r["location"], r["title"])
        j.job_type = job_type_of(r.get("job_type", "") + " " + r["title"])
        j.job_types = [j.job_type]
        j.exp_min = exp_of(r["title"], desc)
        j.exp_max = j.exp_min + 3 if j.exp_min else 2
        j.salary_min, j.salary_max = lo, hi
        j.category = cat
        j.expires_at = now + timedelta(days=KEEP_DAYS)
        if j.status in ("closed", "expired"):
            j.status = "published"
        db.flush()
        skills = [k for k in ai.extract_skills(f"{r['title']}\n{desc}") if k not in AMBIGUOUS or re.search(AMBIGUOUS[k], r["title"] + " " + desc)]
        set_job_skills(db, j, skills[:15])
        refresh_job_embedding(j)
    closed = 0
    for ext, j in existing.items():
        if ext not in seen and j.status == "published":
            j.status = "closed"  # the company took it down
            closed += 1
    src.last_run, src.last_count, src.last_error = now, len(rows), None
    db.commit()
    if notify_alerts and not first_run:  # the first import would flood everyone's alerts
        for j in new_jobs[:50]:
            try:
                fan_out_job_alerts(db, j)
            except Exception:
                log.exception("job alert fan-out failed")
        db.commit()
    return {"added": added, "updated": updated, "closed": closed, "error": None}


def seed_sources(db: Session):
    for j in db.query(Job).filter(Job.category.is_(None)).all():  # jobs saved before categories existed
        j.category = categorize(j.title or "")
    db.commit()
    if db.query(JobSource).count():
        return
    for kind, handle, name in DEFAULT_SOURCES:
        db.add(JobSource(kind=kind, handle=handle, company_name=name))
    for cat in ADZUNA_CATEGORIES:
        db.add(JobSource(kind="adzuna", handle=cat, company_name=""))
    db.commit()


def run_all(db: Session) -> dict:
    total = {"added": 0, "updated": 0, "closed": 0, "errors": 0}
    for src in db.query(JobSource).filter(JobSource.active == True).order_by(JobSource.id).all():  # noqa: E712
        if src.kind == "adzuna":
            if not (settings.ADZUNA_APP_ID and settings.ADZUNA_APP_KEY):
                continue
            if src.last_run and datetime.utcnow() - src.last_run < timedelta(hours=settings.ADZUNA_EVERY_HOURS) and not src.last_error:
                continue  # Adzuna counts every call against the plan, so it refreshes less often
        r = run_source(db, src)
        for k in ("added", "updated", "closed"):
            total[k] += r[k]
        total["errors"] += 1 if r["error"] else 0
    return total


async def import_loop():
    await asyncio.sleep(20)  # let the server finish starting
    while True:
        try:
            def work():
                with SessionLocal() as s:
                    return run_all(s)

            res = await asyncio.to_thread(work)
            log.info("Job import finished: %s", res)
        except Exception:
            log.exception("Job import loop failed")
        await asyncio.sleep(max(0.5, settings.JOB_IMPORT_EVERY_HOURS) * 3600)
