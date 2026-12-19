"""Salary estimation model for the Indian job market.

Pay (CTC, lakh per year) = role base * experience multiplier * city factor.

* The role base is a typical fresher (0-1 yr) national-average CTC for the role family.
* The experience curve is shared, and each role scales it with its own growth factor, so a
  developer's pay grows faster than a customer-support agent's.
* City factors reflect the usual premium or discount of each hiring hub.
* Real evidence (anonymous reports and advertised jobs) is first normalised to the same role,
  experience and city, then blended with the model by Bayesian shrinkage: with few data points
  the model dominates, with many the data does.

The base figures are approximate market levels, not official statistics. Responses say so through
`confidence` and `basis`.
"""
import re
from typing import Iterable, List, Optional, Tuple

# (name, phrases that identify the role, fresher base LPA, growth factor, minimum realistic experience)
ROLES = [
    ("Machine Learning / AI Engineer", ["machine learning", "ml engineer", "ai engineer", "deep learning", "nlp engineer", "ai ml", "genai", "llm"], 7.5, 1.15, 0),
    ("Data Scientist", ["data scientist", "data science"], 6.5, 1.05, 0),
    ("Data Engineer", ["data engineer", "etl developer", "big data", "spark developer"], 6.0, 1.05, 0),
    ("Data Analyst", ["data analyst", "business intelligence", "bi developer", "bi analyst", "power bi", "tableau", "analytics"], 3.8, 0.9, 0),
    ("DevOps / Cloud Engineer", ["devops", "site reliability", "sre", "cloud engineer", "cloud architect", "platform engineer", "aws engineer", "kubernetes"], 5.5, 1.05, 0),
    ("Cyber Security Engineer", ["cyber security", "cybersecurity", "security engineer", "security analyst", "infosec", "penetration tester"], 5.0, 1.0, 0),
    ("QA / Test Engineer", ["qa engineer", "quality assurance", "test engineer", "software tester", "tester", "sdet", "automation tester", "qa analyst", "qa"], 3.5, 0.85, 0),
    ("Full Stack Developer", ["full stack", "fullstack", "mern", "mean stack"], 5.5, 1.0, 0),
    ("Mobile App Developer", ["android", "ios", "flutter", "react native", "mobile developer", "mobile app", "swift developer", "kotlin"], 4.8, 1.0, 0),
    ("Frontend Developer", ["frontend", "front end", "react", "angular", "vue", "javascript", "typescript", "ui developer", "web developer", "html css"], 4.8, 1.0, 0),
    ("Python Developer", ["python", "django", "flask", "fastapi"], 4.8, 1.0, 0),
    ("Java Developer", ["java", "spring boot", "spring", "j2ee"], 4.6, 1.0, 0),
    (".NET Developer", ["dotnet", "net developer", "c#", "asp net"], 4.4, 1.0, 0),
    ("Backend Developer", ["backend", "back end", "node", "nodejs", "golang", "php", "ruby", "laravel", "api developer"], 5.0, 1.0, 0),
    ("Embedded / Hardware Engineer", ["embedded", "firmware", "vlsi", "hardware engineer", "iot engineer", "electronics engineer"], 4.5, 0.9, 0),
    ("Software Engineer", ["software engineer", "software developer", "sde", "developer", "programmer", "swe", "application developer"], 5.0, 1.0, 0),
    ("Engineering Manager", ["engineering manager", "tech lead", "technical lead", "development manager", "software architect", "solution architect", "architect"], 10.0, 1.0, 6),
    ("Product Manager", ["product manager", "product owner", "associate product manager", "apm"], 8.0, 1.1, 0),
    ("Project / Program Manager", ["project manager", "program manager", "scrum master", "delivery manager", "pmo"], 6.0, 1.0, 2),
    ("Business Analyst", ["business analyst", "functional consultant", "systems analyst"], 4.5, 0.9, 0),
    ("UI / UX Designer", ["ux designer", "ui designer", "ui ux", "product designer", "ux researcher", "interaction designer"], 4.2, 0.95, 0),
    ("Graphic Designer", ["graphic designer", "graphic design", "visual designer", "video editor", "motion graphics", "illustrator"], 2.6, 0.7, 0),
    ("Digital Marketing", ["digital marketing", "seo", "performance marketing", "social media", "marketing executive", "marketing manager", "growth marketing", "ppc"], 3.0, 0.85, 0),
    ("Content Writer", ["content writer", "copywriter", "content writing", "technical writer", "editor"], 2.5, 0.7, 0),
    ("HR / Recruiter", ["recruiter", "talent acquisition", "hr executive", "hr manager", "human resources", "hr generalist", "hrbp", "hr"], 2.8, 0.8, 0),
    ("Sales / Business Development", ["business development", "sales executive", "sales manager", "inside sales", "account executive", "sales", "bdm", "bde", "key account"], 3.0, 0.9, 0),
    ("Customer Support", ["customer support", "customer service", "customer success", "bpo", "call center", "voice process", "technical support", "support executive", "helpdesk", "service desk"], 2.4, 0.6, 0),
    ("Accounts / Finance", ["accountant", "accounts executive", "finance executive", "financial analyst", "chartered accountant", "auditor", "accounts", "finance", "ca"], 3.2, 0.85, 0),
    ("Operations / Supply Chain", ["operations executive", "operations manager", "supply chain", "logistics", "procurement", "warehouse", "operations"], 3.2, 0.8, 0),
    ("Teacher / Trainer", ["teacher", "tutor", "lecturer", "professor", "trainer", "faculty", "instructor"], 2.6, 0.5, 0),
    ("Mechanical / Civil Engineer", ["mechanical engineer", "civil engineer", "electrical engineer", "site engineer", "production engineer", "design engineer", "quality engineer", "manufacturing"], 3.2, 0.75, 0),
    ("Administrative / Office", ["office assistant", "receptionist", "admin executive", "data entry", "office admin", "executive assistant", "back office", "administrator"], 2.2, 0.5, 0),
]

# Shared experience curve (multiplier over fresher pay for a growth factor of 1.0).
_CURVE = [(0, 1.0), (1, 1.22), (2, 1.5), (3, 1.8), (4, 2.1), (5, 2.45), (6, 2.8), (8, 3.5), (10, 4.1), (12, 4.7), (15, 5.5), (20, 6.6), (30, 7.5)]

# City factor against the national average. Metros and hubs pay more than smaller cities.
_CITY = {
    "bengaluru": 1.14, "hyderabad": 1.06, "pune": 1.0, "mumbai": 1.10, "navi mumbai": 1.04, "thane": 1.04, "delhi": 1.04, "gurugram": 1.08, "noida": 0.98,
    "ghaziabad": 0.92, "faridabad": 0.9, "chennai": 0.97, "kolkata": 0.88, "ahmedabad": 0.9, "kochi": 0.88, "coimbatore": 0.86, "thiruvananthapuram": 0.86,
    "jaipur": 0.84, "indore": 0.84, "chandigarh": 0.9, "mohali": 0.88, "lucknow": 0.82, "nagpur": 0.82, "bhubaneswar": 0.84, "vadodara": 0.86, "surat": 0.84,
    "mysuru": 0.86, "visakhapatnam": 0.85, "bhopal": 0.8, "patna": 0.78, "ranchi": 0.78, "dehradun": 0.82, "guwahati": 0.8, "nashik": 0.82, "madurai": 0.8,
}
_ALIASES = {"bangalore": "bengaluru", "bengalore": "bengaluru", "gurgaon": "gurugram", "bombay": "mumbai", "new delhi": "delhi", "delhi ncr": "delhi", "ncr": "delhi",
            "greater noida": "noida", "madras": "chennai", "calcutta": "kolkata", "trivandrum": "thiruvananthapuram", "mysore": "mysuru", "cochin": "kochi", "vizag": "visakhapatnam"}
_NO_CITY = {"", "remote", "work from home", "wfh", "india", "pan india", "anywhere", "hybrid", "onsite", "on site"}
TOP_CITIES = ["Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi", "Gurugram", "Chennai", "Kolkata", "Jaipur"]
OTHER_CITY_FACTOR = 0.86

# Words in a title that tell the seniority when the user gave no experience.
_LEVELS = [({"intern", "trainee", "fresher", "graduate", "apprentice"}, 0.0), ({"junior", "jr", "associate", "entry"}, 1.5), ({"senior", "sr"}, 6.0),
           ({"lead", "principal", "staff"}, 8.0), ({"head", "director"}, 12.0), ({"vp", "chief", "cto", "ceo"}, 15.0)]
DEFAULT_EXPERIENCE = 3.0
_NOISE = {"senior", "junior", "sr", "jr", "and", "of", "the", "intern", "fresher", "trainee", "lead", "associate", "principal", "staff", "entry", "level", "i", "ii", "iii"}


def _tokens(text: str) -> List[str]:
    return re.findall(r"[a-z0-9+#.]+", (text or "").lower().replace("&", " and ").replace("/", " ").replace("-", " "))


def _norm(text: str) -> str:
    return " " + " ".join(_tokens(text)) + " "


def find_role(title: str):
    """First matching role as (name, base, growth, min_exp), or None. ROLES is ordered from specific to generic."""
    t = _norm(title)
    for role in ROLES:
        if any(f" {' '.join(_tokens(ph))} " in t for ph in role[1]):
            return (role[0], role[2], role[3], role[4])
    return None


def city_key(city: str) -> Optional[str]:
    """Canonical lowercase city name, '' for remote/no city, or the cleaned text for unknown cities."""
    c = " ".join(_tokens((city or "").split(",")[0]))
    if c in _NO_CITY:
        return ""
    return _ALIASES.get(c, c)


def city_factor(city: str) -> Tuple[float, bool]:
    """(factor, known). No city means the national average."""
    k = city_key(city)
    if not k:
        return 1.0, True
    if k in _CITY:
        return _CITY[k], True
    return OTHER_CITY_FACTOR, False


def exp_multiplier(years: float, growth: float) -> float:
    y = max(0.0, min(float(years), 30.0))
    for (x0, m0), (x1, m1) in zip(_CURVE, _CURVE[1:]):
        if y <= x1:
            base = m0 + (m1 - m0) * (y - x0) / (x1 - x0)
            break
    else:
        base = _CURVE[-1][1]
    return 1 + growth * (base - 1)


def infer_experience(title: str, role_min: float) -> Tuple[float, bool]:
    """(years, assumed). Reads seniority words from the title, else uses the default."""
    toks = set(_tokens(title))
    for words, yrs in _LEVELS:
        if toks & words:
            return max(yrs, role_min), True
    return max(DEFAULT_EXPERIENCE, role_min), True


def point_estimate(base: float, growth: float, years: float, city: str) -> float:
    return base * exp_multiplier(years, growth) * city_factor(city)[0]


def _spread(median: float, years: float) -> dict:
    y = min(years, 10)
    return {"p25": median * (0.84 - 0.008 * y), "p75": median * (1.2 + 0.02 * y), "min": median * 0.62, "max": median * (1.75 + 0.05 * y)}


def weighted_percentile(pairs: Iterable[Tuple[float, float]], q: float) -> float:
    pts = sorted(pairs)
    total = sum(w for _, w in pts)
    cum, marks = 0.0, []
    for v, w in pts:
        marks.append(((cum + w / 2) / total, v))
        cum += w
    if q <= marks[0][0]:
        return marks[0][1]
    if q >= marks[-1][0]:
        return marks[-1][1]
    for (p0, v0), (p1, v1) in zip(marks, marks[1:]):
        if q <= p1:
            return v0 + (v1 - v0) * (q - p0) / (p1 - p0) if p1 > p0 else v1
    return marks[-1][1]


def adjust(value: float, growth: float, from_years: float, to_years: float, from_city: str, to_city: str) -> float:
    """Re-express one observed pay figure for a different experience level and city."""
    v = value * exp_multiplier(to_years, growth) / exp_multiplier(from_years, growth)
    if (from_city or "").strip() and city_key(from_city):
        v *= city_factor(to_city)[0] / city_factor(from_city)[0]
    elif city_key(to_city):
        v *= city_factor(to_city)[0]  # reports without a city are treated as national average
    return v


def _r(x: float) -> float:
    return round(x, 1)


def estimate(title: str, city: str = "", experience: Optional[float] = None, reports: Iterable = (), ads: Iterable = ()) -> dict:
    """reports: objects with title, city, experience_years, ctc_lpa. ads: (title, location, exp_min, salary_min, salary_max) tuples."""
    role = find_role(title)
    words = [w for w in _tokens(title) if w not in _NOISE]
    t_norm = _norm(title)

    def related(other_title: str) -> bool:
        if role:
            r2 = find_role(other_title)
            if r2 and r2[0] == role[0]:
                return True
        o = _norm(other_title)
        return bool(words) and all(f" {w} " in o for w in words)

    if experience is None:
        years, assumed = infer_experience(title, role[3] if role else 0)
    else:
        years, assumed = max(float(experience), role[3] if role else 0), False
    base, growth = (role[1], role[2]) if role else (3.5, 0.8)
    if re.search(r"\b(intern|internship)\b", t_norm):
        base *= 0.4  # stipend, annualised
    cf, city_known = city_factor(city)

    # Evidence, brought to the same experience and city as the question.
    pool, n_reports, ad_vals = [], 0, []
    for r in reports:
        if not related(r.title):
            continue
        v = adjust(r.ctc_lpa, growth, r.experience_years or 0, years, r.city or "", city)
        pool.append((v, 1.0))
        n_reports += 1
    for a_title, a_loc, a_exp, lo, hi in ads:
        if lo is None or hi is None or not related(a_title):
            continue
        mid = (lo + hi) / 2
        ad_vals.append(mid)
        pool.append((adjust(mid, growth, a_exp or 0, years, a_loc or "", city), 0.5))

    model_median = point_estimate(base, growth, years, city)
    if not role and not pool:
        return {"title": title, "city": city, "reports": 0, "enough": False, "advertised_avg": None, "advertised_jobs": 0, "role": None, "confidence": "none"}

    # Drop wild outliers (typos like 120 instead of 12) relative to the model before blending.
    if role and pool:
        pool = [(v, w) for v, w in pool if 0.35 * model_median <= v <= 3.0 * model_median]
    n_eff = sum(w for _, w in pool)
    spread = _spread(model_median, years)
    if not role and pool:
        model_median = weighted_percentile(pool, 0.5)
        spread = _spread(model_median, years)
    if n_eff >= 1 and role:
        w = n_eff / (n_eff + 6)
        c = {"p25": weighted_percentile(pool, .25), "median": weighted_percentile(pool, .5), "p75": weighted_percentile(pool, .75)}
        median = w * c["median"] + (1 - w) * model_median
        p25 = w * c["p25"] + (1 - w) * spread["p25"] * median / model_median
        p75 = w * c["p75"] + (1 - w) * spread["p75"] * median / model_median
        lo_, hi_ = spread["min"] * median / model_median, spread["max"] * median / model_median
        if n_eff >= 3:
            lo_ = w * min(v for v, _ in pool) + (1 - w) * lo_
            hi_ = w * max(v for v, _ in pool) + (1 - w) * hi_
    else:
        median, p25, p75, lo_, hi_ = model_median, spread["p25"], spread["p75"], spread["min"], spread["max"]
        w = 0.0
    p25, p75 = min(p25, median), max(p75, median)
    lo_, hi_ = min(lo_, p25), max(hi_, p75)

    scale = median / model_median if model_median else 1.0
    confidence = "high" if n_eff >= 10 else "medium" if n_eff >= 3 else "low"
    if role:
        basis = (f"Market model for {role[0]}" + (f" blended with {n_reports} user report{'s' if n_reports != 1 else ''}" if n_reports else "")
                 + (f" and {len(ad_vals)} advertised job{'s' if len(ad_vals) != 1 else ''}" if ad_vals else "") + ".")
    else:
        basis = f"Based on {n_reports} user report{'s' if n_reports != 1 else ''} and {len(ad_vals)} advertised job{'s' if len(ad_vals) != 1 else ''}. No standard role matched."

    by_exp = [{"years": y, "median": _r(point_estimate(base, growth, y, city) * scale)} for y in (0, 2, 5, 8, 12, 15) if y >= (role[3] if role else 0)]
    by_city = sorted(({"city": c, "median": _r(point_estimate(base, growth, years, c) * scale)} for c in TOP_CITIES), key=lambda x: -x["median"])
    return {
        "title": title, "city": city, "role": role[0] if role else None, "experience": years, "experience_assumed": assumed, "city_known": city_known,
        "reports": n_reports, "enough": True, "confidence": confidence, "basis": basis,
        "median": _r(median), "p25": _r(p25), "p75": _r(p75), "min": _r(lo_), "max": _r(hi_),
        "monthly_gross": round(median * 100000 / 12 / 1000) * 1000,
        "advertised_avg": round(sum(ad_vals) / len(ad_vals), 1) if ad_vals else None, "advertised_jobs": len(ad_vals),
        "by_experience": by_exp, "by_city": by_city,
    }
