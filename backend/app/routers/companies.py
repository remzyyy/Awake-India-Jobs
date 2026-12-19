import re
import time
from collections import defaultdict
from datetime import datetime
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import current_user, get_db, optional_user, require_role
from app.insights import stats_for
from app.models import Company, CompanyReview, Job, User
from app.routers.jobs import public_jobs
from app.services import job_dict, rating_of

router = APIRouter(prefix="/api", tags=["companies"])

IT_WORDS = ("software", "information technology", "it service", "internet", "cloud", "semiconductor", "computer", "technology", "e-commerce", "ecommerce",
            "fintech", "data", "cyber", "artificial intelligence", "saas", "app", "digital", "electronics", "online")


def norm(s: str) -> str:
    """Lower-case letters and digits only; '&' counts as 'and', so 'L&T' equals 'L and T'."""
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower().replace("&", "and"))


def guess_sector(*texts: str) -> str:
    t = " ".join(texts).lower()
    return "IT" if any(w in t for w in IT_WORDS) else "Non-IT"


def size_band(n) -> str:
    try:
        n = int(n)
    except (TypeError, ValueError):
        return ""
    for lim, label in ((10, "1-10"), (50, "11-50"), (200, "51-200"), (1000, "201-1,000"), (5000, "1,001-5,000"), (10000, "5,001-10,000")):
        if n <= lim:
            return label
    return "10,000+"


def score(q: str, name: str, aliases: str) -> int:
    """Relevance of a company to a search text (0 = no match)."""
    nq = norm(q)
    if not nq:
        return 1
    best = 0
    toks = [norm(t) for t in re.split(r"\s+", q.strip()) if norm(t)]
    for i, n in enumerate([name] + [a for a in (aliases or "").split(",") if a.strip()]):
        nn, alias = norm(n), i > 0
        if nn == nq:
            best = max(best, 95 if alias else 100)
        elif nn.startswith(nq):
            best = max(best, 75 if alias else 80)
        elif any(norm(w).startswith(nq) for w in re.split(r"[\s\-/]+", n) if w):
            best = max(best, 55 if alias else 60)
        elif nq in nn:
            best = max(best, 35 if alias else 40)
        elif len(toks) > 1 and all(t in nn for t in toks):
            best = max(best, 30)
    return best


def stats_maps(db: Session):
    ratings = {cid: (round(float(avg), 1), cnt) for cid, avg, cnt in db.query(CompanyReview.company_id, func.avg(CompanyReview.rating), func.count()).group_by(CompanyReview.company_id)}
    jobs = dict(public_jobs(db).with_entities(Job.company_id, func.count()).group_by(Job.company_id).all())
    return ratings, jobs


def company_card(db: Session, c: Company, ratings=None, jobs=None) -> dict:
    if ratings is None:
        ratings, jobs = stats_maps(db)
    r = ratings.get(c.id)
    return {"id": c.id, "name": c.name, "industry": c.industry, "location": c.location, "website": c.website, "size": c.size, "sector": c.sector or "",
            "country": c.country or "", "claimed": c.owner_id is not None, "source": c.source or "platform", "open_jobs": jobs.get(c.id, 0),
            "response": stats_for(c.id), "rating": r[0] if r else None, "review_count": r[1] if r else 0}


@router.get("/companies")
def companies(q: str = Query("", max_length=80), sector: str = "", industry: str = "", city: str = "", size: str = "", hiring: bool = False,
              sort: str = Query("popular", pattern="^(popular|rating|reviews|name|jobs)$"), page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=50),
              db: Session = Depends(get_db)):
    """Search every listed company, IT or not, big or small. Matches names and aliases (TCS, L&T, SBI) and ranks the best match first."""
    rows = db.query(Company).filter(Company.status == "approved").all()
    ratings, jobs = stats_maps(db)
    out = []
    for c in rows:
        if sector and c.sector != sector:
            continue
        if industry and c.industry != industry:
            continue
        if city and city.lower() not in (c.location or "").lower():
            continue
        if size and c.size != size:
            continue
        if hiring and not jobs.get(c.id):
            continue
        s = score(q, c.name, c.aliases) if q.strip() else 1
        if s:
            out.append((s, c))
    def key(t):
        s, c = t
        rt, cnt = ratings.get(c.id, (0, 0))
        if sort == "name":
            return (c.name.lower(),)
        if sort == "rating":
            return (-s, -(rt or 0), -cnt)
        if sort == "reviews":
            return (-s, -cnt)
        if sort == "jobs":
            return (-s, -jobs.get(c.id, 0))
        return (-s, -jobs.get(c.id, 0), -cnt, 0 if c.owner_id else 1, c.name.lower())  # best match, then companies that are hiring or reviewed
    out.sort(key=key)
    total = len(out)
    items = [company_card(db, c, ratings, jobs) for _, c in out[(page - 1) * per_page: page * per_page]]
    return {"items": items, "total": total, "page": page, "pages": max(1, -(-total // per_page)), "q": q}


@router.get("/companies/facets")
def facets(db: Session = Depends(get_db)):
    rows = db.query(Company.sector, Company.industry, Company.location, Company.size).filter(Company.status == "approved").all()
    def top(vals, n):
        d = defaultdict(int)
        for v in vals:
            if v:
                d[v] += 1
        return [{"value": k, "count": c} for k, c in sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]
    return {"total": len(rows), "sectors": top((r[0] for r in rows), 5), "industries": top((r[1] for r in rows), 40), "cities": top((r[2] for r in rows), 30),
            "sizes": [s for s in ("1-10", "11-50", "51-200", "201-1,000", "1,001-5,000", "5,001-10,000", "10,000+") if any(r[3] == s for r in rows)]}


# ---------------------------------------------------------------------------- live lookup (Wikidata)
_cache: dict = {}
UA = {"User-Agent": "AwakeIndiaTech/1.0 (company directory; contact@awakeindiatech.local) httpx", "Accept": "application/json"}
SPARQL = """SELECT ?item ?itemLabel ?itemDescription ?hqLabel ?countryLabel ?website ?employees ?indLabel WHERE {
  VALUES ?item { %s }
  ?item wdt:P31/wdt:P279* wd:Q4830453 .
  OPTIONAL { ?item wdt:P159 ?hq } OPTIONAL { ?item wdt:P17 ?country } OPTIONAL { ?item wdt:P856 ?website }
  OPTIONAL { ?item wdt:P1128 ?employees } OPTIONAL { ?item wdt:P452 ?ind }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }"""


def wikidata_details(ids: list) -> dict:
    """Business entities only (people, places and clubs are filtered out by the SPARQL query)."""
    r = httpx.post("https://query.wikidata.org/sparql", data={"query": SPARQL % " ".join("wd:" + i for i in ids), "format": "json"}, headers=UA, timeout=25)
    if r.status_code != 200:
        raise ValueError("The company database is busy. Try again in a moment.")
    found = {}
    for b in r.json()["results"]["bindings"]:
        qid = b["item"]["value"].rsplit("/", 1)[1]
        e = found.setdefault(qid, {"wikidata_id": qid, "name": b.get("itemLabel", {}).get("value", ""), "description": b.get("itemDescription", {}).get("value", ""), "hq": "",
                                   "country": "", "website": "", "employees": None, "industries": []})
        for src, dst in (("hqLabel", "hq"), ("countryLabel", "country"), ("website", "website")):
            if b.get(src) and not e[dst]:
                e[dst] = b[src]["value"]
        if b.get("employees") and e["employees"] is None:
            try:
                e["employees"] = int(float(b["employees"]["value"]))
            except ValueError:
                pass
        if b.get("indLabel") and b["indLabel"]["value"] not in e["industries"]:
            e["industries"].append(b["indLabel"]["value"])
    return {k: v for k, v in found.items() if v["name"] and not re.fullmatch(r"Q\d+", v["name"])}


def wikidata_search(q: str) -> list:
    r = httpx.get("https://www.wikidata.org/w/api.php", headers=UA, timeout=15,
                  params={"action": "wbsearchentities", "search": q, "language": "en", "format": "json", "limit": 12, "type": "item"})
    if r.status_code != 200:
        raise ValueError("The company database is busy. Try again in a moment.")
    ids = [x["id"] for x in r.json().get("search", []) if re.fullmatch(r"Q\d+", x["id"])]
    return list(wikidata_details(ids).values()) if ids else []


@router.get("/companies/lookup")
def lookup(q: str = Query(min_length=2, max_length=80), db: Session = Depends(get_db)):
    """Find companies that are not in our directory yet (worldwide, from Wikidata). Opening one adds it to the directory."""
    key = norm(q)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < 600:
        found = hit[1]
    else:
        try:
            found = wikidata_search(q.strip())
        except (ValueError, httpx.HTTPError) as e:
            return {"items": [], "error": str(e) if isinstance(e, ValueError) else "Could not reach the company database. Try again later."}
        _cache[key] = (time.time(), found)
        if len(_cache) > 500:
            _cache.pop(next(iter(_cache)))
    local_ids = {w for (w,) in db.query(Company.wikidata_id).filter(Company.wikidata_id.isnot(None))}
    local_names = {norm(n): i for i, n in db.query(Company.id, Company.name)}
    items = []
    for e in found:
        exists = local_names.get(norm(e["name"]))
        if e["wikidata_id"] in local_ids or exists:
            continue  # already listed, the local search shows it
        items.append({**e, "industry": ", ".join(e["industries"][:2]), "size": size_band(e["employees"])})
    return {"items": items[:10]}


class ImportIn(BaseModel):
    wikidata_id: str = Field(pattern=r"^Q\d{1,12}$")


def _new_company(db: Session, **kw) -> Company:
    c = Company(owner_id=None, status="approved", **kw)
    db.add(c)
    db.commit()
    return c


@router.post("/companies/import")
def import_company(body: ImportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.query(Company).filter(Company.wikidata_id == body.wikidata_id).first()
    if c:
        return {"id": c.id, "existing": True}
    try:
        e = wikidata_details([body.wikidata_id]).get(body.wikidata_id)
    except (ValueError, httpx.HTTPError):
        raise HTTPException(503, "The company database is busy. Try again in a moment.")
    if not e:
        raise HTTPException(404, "That is not a company we can add")
    c = db.query(Company).filter(func.lower(Company.name) == e["name"].lower()).first()
    if c:
        return {"id": c.id, "existing": True}
    c = _new_company(db, name=e["name"][:150], website=e["website"][:200], location=e["hq"][:100], country=e["country"][:60], industry=", ".join(e["industries"][:2])[:100],
                     size=size_band(e["employees"]), description=e["description"][:500], sector=guess_sector(" ".join(e["industries"]), e["description"]),
                     source="wikidata", wikidata_id=body.wikidata_id)
    return {"id": c.id, "existing": False}


class AddIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    industry: str = Field(default="", max_length=100)
    city: str = Field(default="", max_length=100)
    website: str = Field(default="", max_length=200)
    sector: str = Field(default="", pattern="^(|IT|Non-IT)$")


@router.post("/companies/add")
def add_company(body: AddIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """For small or local companies that are not listed anywhere. Duplicates are blocked and each person can add 5 a day."""
    name = re.sub(r"\s+", " ", body.name).strip()
    if body.website and not re.match(r"^https?://[^\s]+$", body.website):
        raise HTTPException(422, "Website must start with http:// or https://")
    n = norm(name)
    if len(n) < 2:
        raise HTTPException(422, "Enter the company name")
    for cid, nm, al in db.query(Company.id, Company.name, Company.aliases):
        if norm(nm) == n or n in {norm(a) for a in (al or "").split(",") if a.strip()}:
            raise HTTPException(409, f"{nm} is already listed")
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    if db.query(Company).filter(Company.added_by == user.id, Company.created_at >= today).count() >= 5:
        raise HTTPException(429, "You can add 5 companies a day")
    c = _new_company(db, name=name, industry=body.industry.strip(), location=body.city.strip(), website=body.website.strip(),
                     sector=body.sector or guess_sector(body.industry, name), source="community", added_by=user.id)
    return {"id": c.id}


@router.get("/companies/{cid}")
def company_detail(cid: int, user=Depends(optional_user), db: Session = Depends(get_db)):
    c = db.get(Company, cid)
    if not c or c.status != "approved":
        raise HTTPException(404, "Company not found")
    reviews = sorted(c.reviews, key=lambda r: -r.id)
    dist = {str(i): sum(1 for r in reviews if r.rating == i) for i in range(1, 6)}
    jobs = public_jobs(db).filter(Job.company_id == c.id).order_by(Job.posted_at.desc(), Job.id.desc()).limit(20).all()
    return {**company_card(db, c), "description": c.description, "aliases": c.aliases, "distribution": dist,
            "wikidata_url": f"https://www.wikidata.org/wiki/{c.wikidata_id}" if c.wikidata_id else "",
            "reviews": [{"id": r.id, "rating": r.rating, "title": r.title, "pros": r.pros, "cons": r.cons, "job_title": r.job_title,
                         "at": r.created_at, "mine": bool(user and r.user_id == user.id)} for r in reviews],
            "jobs": [job_dict(j, full=False) for j in jobs]}


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    title: str = Field(default="", max_length=120)
    pros: str = Field(default="", max_length=1500)
    cons: str = Field(default="", max_length=1500)
    job_title: str = Field(default="", max_length=100)


@router.post("/companies/{cid}/reviews")
def add_review(cid: int, body: ReviewIn, user: User = Depends(require_role("candidate")), db: Session = Depends(get_db)):
    c = db.get(Company, cid)
    if not c or c.status != "approved":
        raise HTTPException(404, "Company not found")
    if not (body.title.strip() or body.pros.strip() or body.cons.strip()):
        raise HTTPException(400, "Please write a few words about your experience")
    r = db.query(CompanyReview).filter(CompanyReview.company_id == cid, CompanyReview.user_id == user.id).first()
    if r:  # one review per person: editing replaces it
        for k, v in body.model_dump().items():
            setattr(r, k, v)
    else:
        db.add(CompanyReview(company_id=cid, user_id=user.id, **body.model_dump()))
    db.commit()
    return {"ok": True}


@router.delete("/companies/{cid}/reviews")
def delete_review(cid: int, user: User = Depends(require_role("candidate")), db: Session = Depends(get_db)):
    db.query(CompanyReview).filter(CompanyReview.company_id == cid, CompanyReview.user_id == user.id).delete()
    db.commit()
    return {"ok": True}


@router.get("/salaries")
def salary_guide(q: str = "", db: Session = Depends(get_db)):
    """Average advertised salary (LPA) by job title, from live published jobs."""
    groups = defaultdict(list)
    # Only the columns we need: loading whole jobs (with company and skills) for every row took seconds.
    rows_q = (public_jobs(db).with_entities(Job.title, Job.salary_min, Job.salary_max, Job.location)
              .filter((Job.salary_min != None) | (Job.salary_max != None)))  # noqa: E711
    if q.strip():
        rows_q = rows_q.filter(Job.title.ilike(f"%{q.strip()}%"))
    for j in rows_q.all():
        groups[j.title.strip().lower()].append(j)
    rows = []
    for title, js in groups.items():
        if q.strip() and q.strip().lower() not in title:
            continue
        lo = [j.salary_min if j.salary_min is not None else j.salary_max for j in js]
        hi = [j.salary_max if j.salary_max is not None else j.salary_min for j in js]
        rows.append({"title": js[0].title, "jobs": len(js), "min": round(min(lo), 1), "avg_min": round(sum(lo) / len(lo), 1),
                     "avg_max": round(sum(hi) / len(hi), 1), "max": round(max(hi), 1),
                     "locations": sorted({j.location for j in js if j.location})[:4]})
    rows.sort(key=lambda r: -r["avg_max"])
    return rows
