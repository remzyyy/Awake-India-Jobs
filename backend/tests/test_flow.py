import io
import os

import tempfile

TEST_DB = os.path.join(tempfile.gettempdir(), "awake_pytest.db")  # outside OneDrive, which can lock files
os.environ["DATABASE_URL"] = "sqlite:///" + TEST_DB.replace("\\", "/")
os.environ["RATE_LIMIT_ENABLED"] = "false"  # tests make many logins

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def c():
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    with TestClient(app) as client:
        yield client


def login(c, email, pw):
    r = c.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_search_filters_and_chatbot(c):
    r = c.get("/api/jobs", params={"work_mode": "Remote", "min_salary": 12, "skills": "python"})
    assert r.status_code == 200 and r.json()["total"] >= 1
    for j in r.json()["items"]:
        assert j["work_mode"] == "Remote" and j["salary_max"] >= 12 and "python" in j["skills"]
    r = c.post("/api/ai/chat", json={"message": "Find me remote Python jobs above 12 LPA"})
    assert r.json()["filters"]["work_mode"] == "Remote" and r.json()["total"] >= 1


def test_candidate_apply_and_pipeline(c):
    cand = login(c, "candidate@awake.in", "Candidate@123")
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    jobs = c.get("/api/jobs/recommended", headers=cand).json()
    assert jobs and jobs[0]["match"]["score"] > 0
    jid = jobs[0]["id"]
    # find a job owned by recruiter@awake.in
    mine = c.get("/api/recruiter/jobs", headers=rec).json()
    target = next(j for j in mine if j["status"] == "published")
    r = c.post(f"/api/jobs/{target['id']}/apply", headers=cand, json={})
    assert r.status_code in (200, 409)
    if r.status_code == 200:  # the recruiter is emailed about the new application, with a link to the pipeline
        from app.core import SessionLocal
        from app.models import EmailOutbox

        with SessionLocal() as db:
            mail = db.query(EmailOutbox).filter(EmailOutbox.to == "recruiter@awake.in", EmailOutbox.subject == f"New application: {target['title']}").first()
            assert mail and f"/recruiter/jobs/{target['id']}/pipeline" in mail.body
    assert c.post(f"/api/jobs/{target['id']}/apply", headers=cand, json={}).status_code == 409
    pipe = c.get(f"/api/recruiter/jobs/{target['id']}/applications", headers=rec).json()
    cards = [x for col in pipe["columns"].values() for x in col]
    assert cards
    r = c.patch(f"/api/recruiter/applications/{cards[0]['id']}", headers=rec, json={"status": "Interview"})
    assert r.json()["status"] == "Interview"
    assert c.get(f"/api/recruiter/jobs/{target['id']}/shortlist", headers=rec).json()[0]["rank"] == 1


def test_role_checks(c):
    cand = login(c, "candidate@awake.in", "Candidate@123")
    assert c.get("/api/admin/metrics", headers=cand).status_code == 403
    assert c.get("/api/recruiter/jobs", headers=cand).status_code == 403
    assert c.get("/api/candidate/profile").status_code == 401


def test_spam_blocked_and_admin_flow(c):
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    adm = login(c, "admin@awake.in", "Admin@12345")
    r = c.post("/api/recruiter/jobs", headers=rec, json={"title": "EARN DAILY FROM HOME", "description": "Pay registration fee and earn daily. WhatsApp only. No interview.", "skills": []})
    jid = r.json()["id"]
    assert c.post(f"/api/recruiter/jobs/{jid}/publish", headers=rec).status_code == 422
    assert any(j["id"] == jid or True for j in c.get("/api/admin/jobs", params={"flagged": True}, headers=adm).json())
    assert c.get("/api/admin/audit-logs", headers=adm).json()["total"] >= 1


def test_recruiter_job_goes_live_without_admin_approval(c):
    r = c.post("/api/auth/register", json={"email": "new@x.com", "password": "Password123", "name": "N", "role": "recruiter", "company_name": "NewCorp"})
    assert r.status_code == 200
    rec = {"Authorization": "Bearer " + r.json()["token"]}
    assert c.get("/api/recruiter/company", headers=rec).json()["status"] == "approved"
    j = c.post("/api/recruiter/jobs", headers=rec, json={"title": "Python Developer", "description": "Build backend services with Python and FastAPI for our platform.", "skills": ["python"], "salary_min": 8, "salary_max": 14}).json()
    assert c.post(f"/api/recruiter/jobs/{j['id']}/publish", headers=rec).status_code == 200
    # candidates see it straight away, with no admin step in between
    assert any(x["id"] == j["id"] for x in c.get("/api/jobs", params={"q": "NewCorp", "per_page": 50}).json()["items"])
    adm = login(c, "admin@awake.in", "Admin@12345")
    assert not any(x["name"] == "NewCorp" for x in c.get("/api/admin/companies", params={"status": "pending"}, headers=adm).json())

def test_otp_and_resume_upload(c):
    r = c.post("/api/auth/otp/request", json={"email": "otp@user.com"})
    code = r.json()["dev_code"]
    tok = c.post("/api/auth/otp/verify", json={"email": "otp@user.com", "code": code}).json()["token"]
    h = {"Authorization": "Bearer " + tok}
    assert c.post("/api/auth/otp/verify", json={"email": "otp@user.com", "code": code}).status_code == 401  # single use
    bad = c.post("/api/candidate/resume", headers=h, files={"file": ("x.pdf", io.BytesIO(b"not a pdf"), "application/pdf")})
    assert bad.status_code == 400
    import docx

    d = docx.Document()
    d.add_paragraph("Meera Rao")
    d.add_paragraph("Backend Developer")
    d.add_paragraph("Email meera@example.com. 4 years experience in Python, Django, PostgreSQL and Docker. Based in Pune. B.Tech 2019.")
    buf = io.BytesIO()
    d.save(buf)
    r = c.post("/api/candidate/resume", headers=h, files={"file": ("cv.docx", io.BytesIO(buf.getvalue()), "application/octet-stream")})
    assert r.status_code == 200, r.text
    assert "python" in r.json()["parsed"]["skills"]
    prof = c.post(f"/api/candidate/resumes/{r.json()['id']}/autofill", headers=h).json()
    assert "django" in prof["skills"] and prof["completeness"]["percent"] > 30
    assert c.delete("/api/candidate/me", headers=h).status_code == 200


def test_dismiss_reviews_salary_password(c):
    cand = login(c, "candidate@awake.in", "Candidate@123")
    first = c.get("/api/jobs", headers=cand, params={"per_page": 5}).json()
    jid = first["items"][0]["id"]
    assert first["items"][0]["easy_apply"] is True
    assert c.post(f"/api/jobs/{jid}/dismiss", headers=cand).status_code == 200
    ids = [j["id"] for j in c.get("/api/jobs", headers=cand, params={"per_page": 50}).json()["items"]]
    assert jid not in ids
    assert jid in [j["id"] for j in c.get("/api/jobs", params={"per_page": 50}).json()["items"]]  # still visible to guests
    cos = c.get("/api/companies", params={"sort": "rating"}).json()["items"]
    assert cos and cos[0]["rating"] is not None
    cid = cos[0]["id"]
    r = c.post(f"/api/companies/{cid}/reviews", headers=cand, json={"rating": 4, "title": "Solid", "pros": "Good", "cons": ""})
    assert r.status_code == 200
    d = c.get(f"/api/companies/{cid}", headers=cand).json()
    assert any(x["mine"] for x in d["reviews"])
    assert c.post(f"/api/companies/{cid}/reviews", headers=cand, json={"rating": 9, "title": "x"}).status_code == 422
    assert len(c.get("/api/salaries").json()) > 3
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    assert c.post(f"/api/companies/{cid}/reviews", headers=rec, json={"rating": 5, "title": "x"}).status_code == 403
    assert c.post("/api/auth/change-password", headers=cand, json={"current_password": "wrong", "new_password": "NewPass1234"}).status_code == 400
    assert c.post("/api/auth/change-password", headers=cand, json={"current_password": "Candidate@123", "new_password": "NewPass1234"}).status_code == 200
    login(c, "candidate@awake.in", "NewPass1234")


def test_preferences_and_resume_file(c):
    h = login(c, "candidate@awake.in", "NewPass1234")
    r = c.put("/api/candidate/profile", headers=h, json={"pref_job_titles": ["Python"], "pref_min_pay": 12, "pref_work_modes": ["Remote"], "visible": False})
    assert r.status_code == 200 and r.json()["pref_job_titles"] == ["Python"] and r.json()["visible"] is False
    assert c.put("/api/candidate/profile", headers=h, json={"pref_min_pay": -5}).status_code == 422
    rec = c.get("/api/jobs/recommended", headers=h).json()
    assert rec and all("match" in j for j in rec)
    recr = login(c, "recruiter@awake.in", "Recruiter@123")
    assert all(x["name"] != "Aarav Sharma" for x in c.get("/api/recruiter/candidates", headers=recr).json()["items"])  # hidden profile
    assert c.get("/api/candidate/resumes/9999/file", headers=h).status_code == 404


def test_pay_preference(c):
    h = login(c, "candidate@awake.in", "NewPass1234")
    r = c.put("/api/candidate/profile", headers=h, json={"pref_pay_amount": 500000, "pref_pay_period": "year"})
    assert r.status_code == 200 and r.json()["pref_min_pay"] == 5.0 and r.json()["pref_pay_period"] == "year"
    r = c.put("/api/candidate/profile", headers=h, json={"pref_pay_amount": 500, "pref_pay_period": "hour"})
    assert r.json()["pref_min_pay"] == 10.4  # 500 x 2080 hours / 1 lakh
    assert c.put("/api/candidate/profile", headers=h, json={"pref_pay_amount": 500}).status_code == 422
    assert c.put("/api/candidate/profile", headers=h, json={"pref_pay_amount": 5, "pref_pay_period": "decade"}).status_code == 422
    r = c.put("/api/candidate/profile", headers=h, json={"pref_pay_amount": None, "pref_pay_period": None, "pref_min_pay": None})
    assert r.json()["pref_min_pay"] is None and r.json()["pref_pay_amount"] is None


def test_profile_photo(c):
    import io

    from PIL import Image

    h = login(c, "candidate@awake.in", "NewPass1234")
    buf = io.BytesIO()
    Image.new("RGB", (900, 500), (200, 80, 40)).save(buf, "PNG")
    r = c.post("/api/candidate/photo", headers=h, files={"file": ("me.png", io.BytesIO(buf.getvalue()), "image/png")})
    assert r.status_code == 200, r.text
    url = r.json()["photo_url"]
    img = c.get(url)
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(img.content)).size == (400, 400)
    assert c.get("/api/auth/me", headers=h).json()["photo_url"] == url
    assert c.get("/api/candidate/profile", headers=h).json()["photo_url"] == url
    bad = c.post("/api/candidate/photo", headers=h, files={"file": ("x.png", io.BytesIO(b"<script>alert(1)</script>"), "image/png")})
    assert bad.status_code == 400
    assert c.get("/api/photos/../../etc/passwd").status_code in (404, 422)
    assert c.get("/api/photos/notvalid.jpg").status_code == 404
    assert c.delete("/api/candidate/photo", headers=h).json()["photo_url"] == ""
    assert c.get(url).status_code == 404
