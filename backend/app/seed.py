"""Demo data. Runs automatically when the database is empty."""
import random
from datetime import datetime, timedelta

from app.core import hash_password
from app.models import (Application, ApplicationStatusHistory, AuditLog, Company, CompanyReview, Job, Notification, SalaryReport, User)
from app.services import (get_profile, jskills, pskills, refresh_job_embedding, refresh_profile_embedding, set_job_skills, set_profile_skills)
from app import ai

COMPANIES = [
    ("TechNova Solutions", "Software", "Bengaluru", "https://technova.example.com"),
    ("Finserve India", "Fintech", "Mumbai", "https://finserve.example.com"),
    ("CloudNest", "Cloud & DevOps", "Hyderabad", "https://cloudnest.example.com"),
    ("DataMind Analytics", "Data & AI", "Pune", "https://datamind.example.com"),
    ("ShopKart", "E-commerce", "Gurugram", "https://shopkart.example.com"),
]

JOBS = [
    ("Senior Python Developer", ["python", "fastapi", "postgresql", "docker", "aws"], "Bengaluru", "Hybrid", 18, 30, 4, 8),
    ("Backend Engineer (Node.js)", ["node.js", "express", "mongodb", "redis", "docker"], "Bengaluru", "Onsite", 12, 22, 2, 5),
    ("React Frontend Developer", ["react", "javascript", "typescript", "css", "html"], "Pune", "Remote", 10, 20, 2, 5),
    ("Full Stack Developer", ["react", "node.js", "sql", "git", "rest"], "Hyderabad", "Hybrid", 12, 24, 3, 6),
    ("Data Scientist", ["python", "machine learning", "pandas", "sql", "tensorflow"], "Pune", "Hybrid", 15, 28, 3, 7),
    ("Machine Learning Engineer", ["python", "pytorch", "machine learning", "docker", "aws"], "Bengaluru", "Remote", 20, 38, 4, 8),
    ("DevOps Engineer", ["kubernetes", "docker", "terraform", "aws", "jenkins", "linux"], "Hyderabad", "Onsite", 14, 26, 3, 7),
    ("Data Analyst", ["sql", "excel", "tableau", "python", "power bi"], "Mumbai", "Onsite", 6, 12, 1, 3),
    ("Java Spring Boot Developer", ["java", "spring boot", "mysql", "microservices", "kafka"], "Mumbai", "Onsite", 12, 25, 3, 6),
    ("QA Automation Engineer", ["selenium", "python", "pytest", "ci/cd", "jira"], "Gurugram", "Hybrid", 8, 16, 2, 5),
    ("Android Developer", ["kotlin", "java", "android", "rest", "git"], "Gurugram", "Onsite", 10, 20, 2, 5),
    ("UI/UX Designer", ["figma", "ui", "ux", "photoshop"], "Gurugram", "Hybrid", 7, 15, 1, 4),
    ("Digital Marketing Executive", ["seo", "digital marketing", "content writing", "excel"], "Mumbai", "Onsite", 3, 7, 0, 2),
    ("Product Manager", ["product management", "agile", "jira", "sql", "communication"], "Bengaluru", "Hybrid", 25, 45, 5, 10),
    ("Software Engineer Intern / Fresher", ["python", "java", "sql", "git"], "Pune", "Onsite", 3, 6, 0, 1),
    ("Cloud Architect", ["aws", "azure", "terraform", "kubernetes", "microservices"], "Hyderabad", "Remote", 30, 50, 8, 14),
    ("Django Developer", ["python", "django", "postgresql", "redis", "rest"], "Noida", "Remote", 9, 18, 2, 5),
    ("Flutter Developer", ["flutter", "android", "ios", "rest", "git"], "Chennai", "Hybrid", 8, 18, 2, 5),
    ("Business Development Executive", ["sales", "communication", "excel"], "Delhi", "Onsite", 4, 9, 0, 3),
    ("Cybersecurity Analyst", ["cybersecurity", "networking", "linux", "python"], "Bengaluru", "Onsite", 10, 22, 2, 6),
]

CANDIDATES = [
    ("Aarav Sharma", "Python Backend Developer", "Bengaluru", 5, ["python", "fastapi", "django", "postgresql", "docker", "aws", "redis"]),
    ("Priya Nair", "Frontend Developer | React", "Pune", 3, ["react", "javascript", "typescript", "css", "html", "git"]),
    ("Rohan Verma", "Data Scientist", "Pune", 4, ["python", "machine learning", "pandas", "sql", "tensorflow", "numpy"]),
    ("Sneha Iyer", "DevOps Engineer", "Hyderabad", 5, ["docker", "kubernetes", "terraform", "aws", "jenkins", "linux"]),
    ("Karan Mehta", "Full Stack Developer", "Mumbai", 3, ["react", "node.js", "mongodb", "sql", "git", "rest"]),
    ("Ananya Gupta", "Fresher | Computer Science Graduate", "Delhi", 0, ["python", "java", "sql", "git", "html"]),
]


def seed_if_empty(db):
    if db.query(User).count():
        return
    rnd = random.Random(7)
    db.add(User(email="admin@awake.in", password_hash=hash_password("Admin@12345"), role="admin", name="Platform Admin"))
    recs = []
    for i, (name, ind, loc, site) in enumerate(COMPANIES):
        email = "recruiter@awake.in" if i == 0 else f"hr{i}@{name.split()[0].lower()}.example.com"
        u = User(email=email, password_hash=hash_password("Recruiter@123"), role="recruiter", name=f"{name.split()[0]} HR")
        db.add(u)
        db.flush()
        c = Company(owner_id=u.id, name=name, industry=ind, location=loc, website=site, status="approved", verified=True, size="51-200",
                    description=f"{name} builds products for millions of users across India.")
        db.add(c)
        db.flush()
        recs.append(c)
    # one pending company so the admin queue is not empty
    pu = User(email="newco@example.com", password_hash=hash_password("Recruiter@123"), role="recruiter", name="NewCo HR")
    db.add(pu)
    db.flush()
    db.add(Company(owner_id=pu.id, name="NewCo Startup", industry="SaaS", location="Jaipur", website="https://newco.example.com", status="approved"))

    now = datetime.utcnow()
    jobs = []
    for i, (title, skills, loc, mode, smin, smax, emin, emax) in enumerate(JOBS):
        c = recs[i % len(recs)]
        desc = ai.generate_jd(title, skills, "", c.name, loc, mode)["description"]
        j = Job(company_id=c.id, title=title, description=desc, location=loc, work_mode=mode, salary_min=smin, salary_max=smax,
                exp_min=emin, exp_max=emax, status="published", posted_at=now - timedelta(days=rnd.randint(0, 20)), expires_at=now + timedelta(days=30),
                views=rnd.randint(30, 400))
        db.add(j)
        db.flush()
        set_job_skills(db, j, skills)
        db.flush()
        db.refresh(j)
        refresh_job_embedding(j)
        jobs.append(j)
    # a flagged scam posting for the admin moderation queue
    c = recs[4]
    scam = Job(company_id=c.id, title="URGENT!!! EARN DAILY FROM HOME", description="No interview. Pay registration fee of 2000 and earn daily. Contact on WhatsApp 9876543210 or hr@gmail.com",
               location="India", work_mode="Remote", salary_max=150, status="draft", flagged=True)
    r = ai.spam_check(scam.title, scam.description, c.website, scam.salary_max)
    scam.spam_score, scam.spam_reasons = r["score"], r["reasons"]
    db.add(scam)

    cands = []
    for i, (name, headline, loc, yrs, skills) in enumerate(CANDIDATES):
        email = "candidate@awake.in" if i == 0 else f"{name.split()[0].lower()}@example.com"
        u = User(email=email, password_hash=hash_password("Candidate@123"), role="candidate", name=name)
        db.add(u)
        db.flush()
        p = get_profile(db, u)
        p.headline, p.location, p.experience_years, p.expected_ctc = headline, loc, yrs, 10 + yrs * 3
        p.summary = f"{headline} with {yrs} years of experience building reliable products. Strong in {', '.join(skills[:3])}."
        p.education = [{"degree": "B.Tech Computer Science", "institution": "NIT", "year": str(2024 - yrs - 4)}]
        set_profile_skills(db, p, skills)
        db.flush()
        db.refresh(p)
        refresh_profile_embedding(p)
        cands.append(u)
    db.flush()
    statuses = ["Applied", "Viewed", "Shortlisted", "Interview", "Offer", "Rejected"]
    for u in cands:
        p = get_profile(db, u)
        scored = sorted(jobs, key=lambda j: -ai.match(p, pskills(p), j, jskills(j))["score"])[:4]
        for j in scored:
            m = ai.match(p, pskills(p), j, jskills(j))
            st = rnd.choice(statuses)
            a = Application(job_id=j.id, candidate_id=u.id, status="Applied", match_score=m["score"], match_reason=m["reason"],
                            created_at=now - timedelta(days=rnd.randint(1, 10)))
            db.add(a)
            db.flush()
            db.add(ApplicationStatusHistory(application_id=a.id, to_status="Applied", changed_by=u.id, changed_at=a.created_at))
            idx = statuses.index(st)
            prev = "Applied"
            for s in statuses[1:idx + 1] if st != "Rejected" else ["Viewed", "Rejected"]:
                db.add(ApplicationStatusHistory(application_id=a.id, from_status=prev, to_status=s, changed_at=a.created_at + timedelta(days=1)))
                prev = s
            a.status = st if st != "Rejected" else "Rejected"
    texts = [(5, "Great learning culture", "Supportive managers, good projects", "Can get busy near releases"), (4, "Good place to grow", "Flexible hours, fair pay", "Slow promotions"),
             (3, "Average experience", "Decent team", "Process heavy"), (5, "Loved working here", "Transparent leadership", "Few")]
    for ci, c in enumerate(recs):
        for k, cu in enumerate(cands[: 2 + ci % 3]):
            r_, t_, pr, co = texts[(ci + k) % len(texts)]
            db.add(CompanyReview(company_id=c.id, user_id=cu.id, rating=r_, title=t_, pros=pr, cons=co, job_title="Software Engineer"))
    db.add(Notification(user_id=cands[0].id, kind="info", title="Welcome to Awake India Jobs", body="Complete your profile to get better AI matches.", link="/profile"))
    db.commit()


SALARY_ROWS = [("Python Developer", 3, 9, 14), ("Python Developer", 6, 18, 28), ("React Developer", 2, 9, 15), ("React Developer", 5, 16, 24), ("Data Analyst", 1, 4, 7),
               ("Data Analyst", 3, 8, 12), ("DevOps Engineer", 4, 15, 24), ("Data Scientist", 3, 14, 22), ("Java Developer", 4, 12, 20), ("QA Engineer", 3, 7, 12),
               ("Machine Learning Engineer", 4, 20, 34), ("Product Manager", 6, 26, 40), ("Full Stack Developer", 3, 11, 18), ("Android Developer", 3, 9, 16)]


def seed_extras(db):
    """Idempotent extras for features added after the first seed: salary reports, alumni, and a slow-to-reply company."""
    rnd = random.Random(11)
    if db.query(SalaryReport).count() == 0:
        cities = ["Bengaluru", "Pune", "Hyderabad", "Mumbai", "Delhi", "Noida", "Gurugram", "Chennai"]
        for title, yrs, lo, hi in SALARY_ROWS:
            for _ in range(5):
                db.add(SalaryReport(title=title, city=rnd.choice(cities), experience_years=max(0, yrs + rnd.choice([-1, 0, 0, 1])), ctc_lpa=round(rnd.uniform(lo, hi), 1)))
    if not db.query(AuditLog).filter(AuditLog.action == "seed.extras").first():
        cand = db.query(User).filter(User.email == "candidate@awake.in").first()
        if cand:
            get_profile(db, cand).college = "NIT Trichy"
        techn = db.query(Company).filter(Company.name == "TechNova Solutions").first()
        cloud = db.query(Company).filter(Company.name == "CloudNest").first()
        for email, name, company, head in [("meera.joshi@example.com", "Meera Joshi", techn, "Senior Engineer at TechNova"), ("vikram.singh@example.com", "Vikram Singh", cloud, "SRE at CloudNest")]:
            if company and not db.query(User).filter(User.email == email).first():
                u = User(email=email, password_hash=hash_password("Candidate@123"), role="candidate", name=name)
                db.add(u)
                db.flush()
                p = get_profile(db, u)
                p.headline, p.location, p.experience_years, p.college, p.current_employer, p.open_to_refer = head, "Bengaluru", 6, "NIT Trichy", company.name, True
                set_profile_skills(db, p, ["python", "docker", "aws"])
                db.flush()
                db.refresh(p)
                refresh_profile_embedding(p)
        # a company that ignores applicants, so the ghosting tracker has something to show
        slow = db.query(Company).filter(Company.name == "ShopKart").first()
        now = datetime.utcnow()
        if slow:
            jobs = db.query(Job).filter(Job.company_id == slow.id, Job.status == "published").all()
            for i in range(6):
                u = User(email=f"seeker{i}@example.com", password_hash=hash_password("Candidate@123"), role="candidate", name=f"Seeker {i + 1}")
                db.add(u)
                db.flush()
                p = get_profile(db, u)
                p.headline, p.location, p.experience_years = "Job seeker", "Delhi", 2
                set_profile_skills(db, p, ["python", "sql", "git"])
                if jobs:
                    j = jobs[i % len(jobs)]
                    a = Application(job_id=j.id, candidate_id=u.id, status="Applied", match_score=40, created_at=now - timedelta(days=18 + i))
                    db.add(a)
                    db.flush()
                    db.add(ApplicationStatusHistory(application_id=a.id, to_status="Applied", changed_by=u.id, changed_at=a.created_at))
            for a in db.query(Application).join(Job, Job.id == Application.job_id).filter(Job.company_id == slow.id, Application.candidate_id.notin_(
                    [x.id for x in db.query(User).filter(User.email.like("seeker%@example.com"))])).all():
                db.query(ApplicationStatusHistory).filter(ApplicationStatusHistory.application_id == a.id, ApplicationStatusHistory.from_status.isnot(None)).delete()
                a.status, a.created_at = "Applied", now - timedelta(days=20)
        db.add(AuditLog(actor_id=None, action="seed.extras", entity="system"))
    db.commit()


def seed_directory(db):
    """Load the built-in company directory. Safe to run on every start: existing names are skipped, never duplicated."""
    import re

    from app.directory_data import parse

    def n(s):
        return re.sub(r"[^a-z0-9]+", "", (s or "").lower().replace("&", "and"))

    have = {n(c.name): c for c in db.query(Company).all()}
    # tag the demo companies so sector filters include them
    for name, sector in (("TechNova Solutions", "IT"), ("Finserve India", "IT"), ("CloudNest", "IT"), ("DataMind Analytics", "IT"), ("ShopKart", "IT"), ("NewCo Startup", "IT")):
        c = have.get(n(name))
        if c and not c.sector:
            c.sector = sector
    added = 0
    for e in parse():
        key = n(e["name"])
        if key in have:
            continue
        c = Company(owner_id=None, status="approved", source="directory", country="India" if e["location"] in INDIAN_CITIES else "", **e)
        db.add(c)
        have[key] = c
        added += 1
    db.commit()
    return added


INDIAN_CITIES = {"Mumbai", "Bengaluru", "Noida", "Pune", "Hyderabad", "Chennai", "New Delhi", "Gurugram", "Kolkata", "Ahmedabad", "Jaipur", "Ghaziabad", "Faridabad",
                 "Kochi", "Thrissur", "Nagpur", "Vadodara", "Haridwar", "Anand", "Manipal", "Vellore", "Greater Noida", "Anantapur"}


def open_publishing(db):
    """Jobs go live without admin approval. Companies that were waiting for approval are opened up; blocked ones stay blocked."""
    db.query(Company).filter(Company.status == "pending").update({"status": "approved"})
    db.query(Company).filter(Company.owner_id.isnot(None), Company.verified.is_(None)).update({"verified": True})
    db.commit()
