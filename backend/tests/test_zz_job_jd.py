"""Structured job description (JD): recruiter writes it, candidates see it on the job page."""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        yield client


def login(c, email, pw):
    r = c.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


JD = {"about": "Build and improve the hiring platform used by thousands of job seekers in India.",
      "responsibilities": ["- Build APIs with FastAPI", "  ", "Review pull requests"],
      "requirements": ["2+ years of Python", "Good SQL"], "nice_to_have": ["Docker"], "education": "B.Tech or equivalent",
      "process": ["Screening", "Technical interview", "HR round"]}
BASE = {"title": "JD Backend Engineer", "location": "Pune", "work_mode": "Onsite", "job_types": ["Full-time"], "hiring_timeline": "1 to 2 weeks",
        "pay_mode": "range", "pay_rate": "year", "pay_min_amount": 600000, "pay_max_amount": 1200000, "skills": ["python", "sql"]}


def test_jd_only_job_is_shown_to_candidates(c):
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    r = c.post("/api/recruiter/jobs", headers=rec, json={**BASE, "jd": JD})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["jd"]["responsibilities"] == ["Build APIs with FastAPI", "Review pull requests"]  # bullets and blanks cleaned
    assert j["jd_only"] is True and "Key responsibilities" in j["description"]  # text copy kept for search and matching
    assert c.post(f"/api/recruiter/jobs/{j['id']}/publish", headers=rec).status_code == 200

    public = c.get(f"/api/jobs/{j['id']}").json()  # anyone, including candidates, can read the JD
    assert public["jd"]["about"].startswith("Build and improve") and public["jd"]["process"][-1] == "HR round"
    # searchable by a word that only appears in the JD
    assert any(x["id"] == j["id"] for x in c.get("/api/jobs", params={"q": "FastAPI", "per_page": 50}).json()["items"])

    dup = c.post(f"/api/recruiter/jobs/{j['id']}/duplicate", headers=rec).json()
    assert dup["jd"] == public["jd"]


def test_jd_with_extra_details_and_validation(c):
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    r = c.post("/api/recruiter/jobs", headers=rec, json={**BASE, "jd": JD, "description": "Office has free lunch and a shuttle from the metro."})
    assert r.status_code == 200 and r.json()["jd_only"] is False
    assert r.json()["description"].startswith("Office has free lunch")
    # half-filled JD is refused with a clear message
    bad = c.post("/api/recruiter/jobs", headers=rec, json={**BASE, "jd": {**JD, "requirements": []}})
    assert bad.status_code == 422 and "requirement" in bad.json()["detail"]
    # neither a JD nor a description
    assert c.post("/api/recruiter/jobs", headers=rec, json=BASE).status_code == 422
    # old style (free text only) still works
    old = c.post("/api/recruiter/jobs", headers=rec, json={**BASE, "description": "Build and run backend services with Python for our teams."})
    assert old.status_code == 200 and old.json()["jd"] is None


def test_ai_writer_returns_sections(c):
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    r = c.post("/api/recruiter/generate-jd", headers=rec, json={"title": "Data Analyst", "skills": ["sql", "excel"]}).json()
    assert r["jd"]["about"] and len(r["jd"]["responsibilities"]) >= 3 and r["jd"]["requirements"] and r["description"]


JD_LINES = ["Senior Python Developer", "Location: Noida, Uttar Pradesh", "Experience: 3-6 years", "", "Job Description",
            "We are looking for a Senior Python Developer to join our platform team and build APIs used across India.", "",
            "Roles and Responsibilities:", "• Design and maintain REST APIs using FastAPI", "• Optimise PostgreSQL queries",
            "Desired Candidate Profile", "- Strong knowledge of Python and SQL", "- Experience with Docker",
            "Good to have:", "- Kubernetes", "Education: B.Tech or MCA", "Interview Process", "1. Online test", "2. Technical round"]


def _pdf(lines):
    import io
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf)
    y = 800
    for line in lines:
        pdf.drawString(40, y, line)
        y -= 16
    pdf.save()
    return buf.getvalue()


def _docx(lines):
    import io
    import docx
    d = docx.Document()
    for line in lines:
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


@pytest.mark.parametrize("name,maker,mime", [("jd.pdf", _pdf, "application/pdf"),
                                             ("jd.docx", _docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")])
def test_upload_jd_file_fills_sections(c, name, maker, mime):
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    r = c.post("/api/recruiter/parse-jd", headers=rec, files={"file": (name, maker(JD_LINES), mime)})
    assert r.status_code == 200, r.text
    d = r.json()
    jd = d["jd"]
    assert jd["about"].startswith("We are looking for a Senior Python Developer")
    assert jd["responsibilities"] == ["Design and maintain REST APIs using FastAPI", "Optimise PostgreSQL queries"]
    assert jd["requirements"] == ["Strong knowledge of Python and SQL", "Experience with Docker"]
    assert jd["nice_to_have"] == ["Kubernetes"] and jd["education"] == "B.Tech or MCA" and jd["process"] == ["Online test", "Technical round"]
    assert d["title"] == "Senior Python Developer" and d["location"] == "Noida, Uttar Pradesh" and (d["exp_min"], d["exp_max"]) == (3, 6)
    assert {"python", "docker"} <= set(d["skills"])
    # the parsed JD can be posted as is
    job = c.post("/api/recruiter/jobs", headers=rec, json={**BASE, "jd": jd})
    assert job.status_code == 200, job.text


def test_upload_jd_rejects_bad_files(c):
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    assert c.post("/api/recruiter/parse-jd", headers=rec, files={"file": ("jd.txt", b"hello", "text/plain")}).status_code == 400
    assert c.post("/api/recruiter/parse-jd", headers=rec, files={"file": ("jd.pdf", b"not a pdf", "application/pdf")}).status_code == 400
    r = c.post("/api/auth/register", json={"email": "jdcand@example.com", "password": "Password123", "name": "Jd Cand", "role": "candidate"})
    cand = {"Authorization": "Bearer " + r.json()["token"]} if r.status_code == 200 else login(c, "jdcand@example.com", "Password123")
    assert c.post("/api/recruiter/parse-jd", headers=cand, files={"file": ("jd.pdf", _pdf(JD_LINES), "application/pdf")}).status_code == 403


def test_new_recruiter_post_stays_above_newer_imported_jobs(c):
    from datetime import datetime, timedelta

    from app.core import SessionLocal
    from app.models import Job
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    j = c.post("/api/recruiter/jobs", headers=rec, json={**BASE, "title": "Fresh Portal Data Scientist", "jd": JD}).json()
    assert c.post(f"/api/recruiter/jobs/{j['id']}/publish", headers=rec).status_code == 200
    db = SessionLocal()
    mine = db.get(Job, j["id"])
    imported = Job(company_id=mine.company_id, title="Imported Newer Job", description="Imported from a job board feed for testing order.",
                   status="published", source="adzuna", external_id="t-order-1", posted_at=datetime.utcnow() + timedelta(minutes=5),
                   expires_at=datetime.utcnow() + timedelta(days=30))
    db.add(imported)
    db.commit()
    try:
        ids = [x["id"] for x in c.get("/api/jobs", params={"per_page": 50}).json()["items"]]
        assert ids.index(j["id"]) < ids.index(imported.id)  # newer imported job does not push the portal post down
        mine.posted_at = datetime.utcnow() - timedelta(days=8)  # after a week it goes back to normal date order
        db.commit()
        ids = [x["id"] for x in c.get("/api/jobs", params={"per_page": 50}).json()["items"]]
        assert imported.id in ids and (j["id"] not in ids or ids.index(imported.id) < ids.index(j["id"]))
    finally:
        db.delete(imported)
        db.commit()
        db.close()


def test_jd_file_is_attached_and_shown_to_candidates(c):
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    up = c.post("/api/recruiter/parse-jd", headers=rec, files={"file": ("Data Scientist JD.pdf", _pdf(JD_LINES), "application/pdf")}).json()
    assert up["file_id"].startswith("jd_") and up["filename"] == "Data Scientist JD.pdf"
    body = {**BASE, "title": "JD File Data Scientist", "jd": up["jd"], "jd_file_id": up["file_id"], "jd_file_name": up["filename"]}
    j = c.post("/api/recruiter/jobs", headers=rec, json=body).json()
    assert j["jd_file"]["name"] == "Data Scientist JD.pdf" and j["jd_file"]["kind"] == "pdf"
    assert c.get(f"/api/jobs/{j['id']}/jd-file").status_code == 404  # draft: not public yet
    assert c.post(f"/api/recruiter/jobs/{j['id']}/publish", headers=rec).status_code == 200

    pub = c.get(f"/api/jobs/{j['id']}").json()
    assert pub["jd_file"]["url"] == f"/api/jobs/{j['id']}/jd-file"
    f = c.get(pub["jd_file"]["url"])  # no login needed, like the job itself
    assert f.status_code == 200 and f.content[:5] == b"%PDF-" and f.headers["content-type"] == "application/pdf"
    assert f.headers["content-disposition"].startswith("inline") and f.headers["x-frame-options"] == "SAMEORIGIN"
    assert c.get(pub["jd_file"]["url"], params={"download": 1}).headers["content-disposition"].startswith("attachment")
    assert c.get("/api/jobs").headers["x-frame-options"] == "DENY"  # everything else stays unframeable

    # editing without jd_file_id keeps the file; "" removes it
    keep = c.put(f"/api/recruiter/jobs/{j['id']}", headers=rec, json={**BASE, "title": "JD File Data Scientist", "jd": up["jd"]}).json()
    assert keep["jd_file"]["name"] == "Data Scientist JD.pdf"
    gone = c.put(f"/api/recruiter/jobs/{j['id']}", headers=rec, json={**BASE, "title": "JD File Data Scientist", "jd": up["jd"], "jd_file_id": ""}).json()
    assert gone["jd_file"] is None and c.get(f"/api/jobs/{j['id']}/jd-file").status_code == 404

    # a file id that is not yours (or made up) cannot be attached
    other = up["file_id"].replace("jd_", "jd_99999", 1)
    assert c.post("/api/recruiter/jobs", headers=rec, json={**body, "jd_file_id": other}).status_code == 400
    assert c.post("/api/recruiter/jobs", headers=rec, json={**body, "jd_file_id": "../awake.db"}).status_code == 400
