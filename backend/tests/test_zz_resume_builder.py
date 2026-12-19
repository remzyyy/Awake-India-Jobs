"""Resume Builder, ATS score and Razorpay payments."""
import hashlib
import hmac
import io
import json

import httpx

from app.core import SessionLocal, settings
from app.models import Payment
from app.resume_templates import render
from tests.test_z_features import c, login, new_candidate  # noqa: F401

DATA = {
    "name": "Asha <script>alert(1)</script> Rao", "title": "Backend Developer", "email": "asha@example.com", "phone": "+91 98765 43210",
    "location": "Pune", "links": ["linkedin.com/in/asha"], "summary": "Backend developer with 3 years building Python APIs.",
    "skills": ["Python", "FastAPI", "SQL", "Docker", "AWS", "Git", "Redis", "PostgreSQL"],
    "experience": [{"role": "Software Engineer", "company": "Acme", "start": "2022", "end": "Present",
                    "points": "Built REST APIs serving 20,000 users\nReduced query time by 45%\nLed migration to Docker\nImproved test coverage to 85%\n"
                              "Designed caching with Redis cutting costs by 30%\nMentored 3 interns"}],
    "education": [{"degree": "B.Tech Computer Science", "school": "COEP", "end": "2021"}],
    "projects": [{"name": "Job tracker", "link": "github.com/asha/jt", "points": "Launched a tracker used by 500 students"}],
}


def test_templates_escape_and_lock():
    for t in ("classic", "modern", "executive", "sidebar", "compact"):
        html = render(DATA, t, "#1f3a5f")
        assert "<script>alert" not in html and "&lt;script&gt;" in html
        assert "Software Engineer" in html
    locked = render(DATA, "modern", "#1f3a5f", locked=True, price=99)
    assert "PREVIEW" in locked and "@media print" in locked


def test_builder_draft_render_docx(c):  # noqa: F811
    h = new_candidate(c, "rb1@example.com")
    d = c.get("/api/resume-builder/draft", headers=h).json()
    assert d["data"]["email"] == "rb1@example.com" and "python" in [s.lower() for s in d["data"]["skills"]]  # filled from the profile
    assert c.put("/api/resume-builder/draft", headers=h, json={"data": DATA, "template": "classic", "accent": "#0b7f91"}).status_code == 200
    assert c.put("/api/resume-builder/draft", headers=h, json={"data": DATA, "template": "nope"}).status_code == 422
    r = c.post("/api/resume-builder/render", headers=h, json={"data": DATA, "template": "classic"}).json()
    assert r["locked"] is False
    r = c.post("/api/resume-builder/render", headers=h, json={"data": DATA, "template": "sidebar"}).json()
    assert r["locked"] is True and "PREVIEW" in r["html"]
    f = c.get("/api/resume-builder/docx", headers=h)
    assert f.status_code == 200 and f.content[:2] == b"PK"
    saved = c.post("/api/resume-builder/save-to-resumes", headers=h).json()
    assert any(x["id"] == saved["id"] for x in c.get("/api/candidate/resumes", headers=h).json())
    # recruiters cannot use it
    assert c.get("/api/resume-builder/draft", headers=login(c, "recruiter@awake.in", "Recruiter@123")).status_code == 403


def test_ats_scores(c):  # noqa: F811
    h = new_candidate(c, "rb2@example.com")
    c.put("/api/resume-builder/draft", headers=h, json={"data": DATA, "template": "classic"})
    good = c.post("/api/resume-builder/ats-check", headers=h, json={"source": "builder"}).json()
    assert good["score"] >= 70, good
    assert {x["key"] for x in good["categories"]} == {"contact", "sections", "dates", "keywords", "impact", "length", "format"}
    jd = "We need a Kubernetes and Terraform engineer. Kubernetes experience required. Python and AWS a plus. Terraform daily."
    withjob = c.post("/api/resume-builder/ats-check", headers=h, json={"source": "builder", "jd_text": jd}).json()
    assert withjob["with_job"] and "kubernetes" in withjob["missing_keywords"] and "python" in withjob["matched_keywords"]

    import docx

    doc = docx.Document()
    doc.add_paragraph("Ravi. Date of Birth: 1 Jan 2000. Marital status: single. Hard working team player.")
    t = doc.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text = "Skills"
    buf = io.BytesIO(); doc.save(buf)
    weak = c.post("/api/resume-builder/ats-check/upload", headers=h, files={"file": ("r.docx", buf.getvalue(), "application/octet-stream")}).json()
    assert weak["score"] < 40, weak
    assert weak["checks_total"] == 27 and len(weak["groups"]) == 7 and "rewrites" in weak
    wk = {c["key"]: c["status"] for g in weak["groups"] for c in g["checks"]}
    assert wk["ats_design"] == "fail" and wk["file_name"] == "warn" and wk["age_bias"] == "warn"
    assert good["checks_total"] == 27 and good["parse_rate"] >= 90
    texts = " ".join(f["text"] for f in weak["fixes"])
    assert "tables" in texts and "personal details" in texts.lower()
    assert c.post("/api/resume-builder/ats-check/upload", headers=h, files={"file": ("r.txt", b"hello", "text/plain")}).status_code == 400


def test_test_payment_unlocks(c):  # noqa: F811
    h = new_candidate(c, "rb3@example.com")
    cfg = c.get("/api/resume-builder/config", headers=h).json()
    assert cfg["payment_mode"] == "test" and cfg["unlocked"] is False and cfg["price"] == settings.RESUME_PREMIUM_PRICE
    o = c.post("/api/resume-builder/payments/order", headers=h).json()
    assert o["amount"] == settings.RESUME_PREMIUM_PRICE * 100
    other = new_candidate(c, "rb3b@example.com")
    assert c.post("/api/resume-builder/payments/test-pay", headers=other, json={"order_id": o["order_id"]}).status_code == 404  # not their order
    assert c.post("/api/resume-builder/payments/test-pay", headers=h, json={"order_id": o["order_id"]}).status_code == 200
    assert c.get("/api/resume-builder/config", headers=h).json()["unlocked"] is True
    assert c.post("/api/resume-builder/render", headers=h, json={"data": DATA, "template": "sidebar"}).json()["locked"] is False
    assert c.post("/api/resume-builder/payments/order", headers=h).status_code == 409
    assert len(c.get("/api/resume-builder/payments", headers=h).json()) == 1


def test_test_payment_off_in_production(c, monkeypatch):  # noqa: F811
    h = new_candidate(c, "rb4@example.com")
    monkeypatch.setattr(settings, "DEV_OTP_IN_RESPONSE", False)
    assert c.get("/api/resume-builder/config", headers=h).json()["payment_mode"] == "off"
    assert c.post("/api/resume-builder/payments/order", headers=h).status_code == 503


def test_razorpay_signature(c, monkeypatch):  # noqa: F811
    h = new_candidate(c, "rb5@example.com")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_abc")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "sekret")
    monkeypatch.setattr(settings, "RAZORPAY_WEBHOOK_SECRET", "whsec")
    sent = {}

    def fake_post(url, auth=None, json=None, timeout=None):
        sent.update(url=url, auth=auth, body=json)
        return httpx.Response(200, json={"id": "order_RZP123", "amount": json["amount"]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    o = c.post("/api/resume-builder/payments/order", headers=h).json()
    assert o["order_id"] == "order_RZP123" and o["key_id"] == "rzp_test_abc" and sent["auth"] == ("rzp_test_abc", "sekret")
    assert sent["body"]["amount"] == settings.RESUME_PREMIUM_PRICE * 100
    assert c.post("/api/resume-builder/payments/test-pay", headers=h, json={"order_id": "order_RZP123"}).status_code == 403
    bad = {"razorpay_order_id": "order_RZP123", "razorpay_payment_id": "pay_1", "razorpay_signature": "0" * 64}
    assert c.post("/api/resume-builder/payments/verify", headers=h, json=bad).status_code == 400
    assert c.get("/api/resume-builder/config", headers=h).json()["unlocked"] is False
    sig = hmac.new(b"sekret", b"order_RZP123|pay_1", hashlib.sha256).hexdigest()
    ok = c.post("/api/resume-builder/payments/verify", headers=h, json={**bad, "razorpay_signature": sig})
    assert ok.status_code == 200 and c.get("/api/resume-builder/config", headers=h).json()["unlocked"] is True

    # webhook: second order for another user, paid only through the signed webhook
    h2 = new_candidate(c, "rb6@example.com")
    monkeypatch.setattr(httpx, "post", lambda url, auth=None, json=None, timeout=None: httpx.Response(200, json={"id": "order_WH1"}, request=httpx.Request("POST", url)))
    c.post("/api/resume-builder/payments/order", headers=h2)
    body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_W", "order_id": "order_WH1", "amount": 9900}}}}).encode()
    assert c.post("/api/payments/razorpay/webhook", content=body, headers={"X-Razorpay-Signature": "bad"}).status_code == 400
    good = hmac.new(b"whsec", body, hashlib.sha256).hexdigest()
    assert c.post("/api/payments/razorpay/webhook", content=body, headers={"X-Razorpay-Signature": good}).status_code == 200
    db = SessionLocal()
    assert db.query(Payment).filter(Payment.order_id == "order_WH1").one().status == "paid"
    db.close()


def test_deep_review_checks():
    """27 checks in 7 groups, job-only checks wait for a job, and weak bullets get rewrites without invented numbers."""
    from app import ats

    cv = ("Asha Verma\nBackend Engineer\nasha.verma@gmail.com | +91 98765 43210 | linkedin.com/in/asha-verma\nSummary\nEngineer building APIs.\n"
          "Experience\nEngineer, Acme  Jan 2020 - Mar 2021\nResponsible for the payments service and on-call rotation\n"
          "Engineer, Beta  Jan 2023 - Present\nBuilt REST APIs in Python serving 2,000 users daily.\nAcheived faster releases with Docker pipelines.\n"
          "Education\nB.Tech, XYZ University  2016 - 2020\nSkills\nPython, Docker, AWS, PostgreSQL")
    r = ats.analyze(cv, kind="pdf", filename="resume_final(1).pdf", size=1000)
    assert r["checks_total"] == 27 and len(r["groups"]) == 7
    by = {c["key"]: c for g in r["groups"] for c in g["checks"]}
    assert by["hard_skills"]["status"] == "info" and by["file_name"]["status"] == "warn"
    assert by["spelling"]["status"] != "pass" and "achieved" in by["spelling"]["detail"]
    assert by["gaps"]["status"] == "warn" and "2021" in by["gaps"]["detail"]
    assert by["header_links"]["status"] == "pass"
    rw = r["rewrites"]["items"]
    assert any(x["before"].startswith("Responsible for") and x["after"].startswith("Led") and "[X%]" in x["after"] for x in rw)
    assert not any("2020" in x["before"] for x in rw), "date lines are not bullets"
    withjob = ats.analyze(cv, "Backend Engineer\nPython, Kafka and AWS. Good communication.", kind="pdf", filename="Asha_Verma_Resume.pdf")
    wb = {c["key"]: c for g in withjob["groups"] for c in g["checks"]}
    assert wb["job_title"]["status"] == "pass" and "kafka" in wb["hard_skills"]["fix"].lower() and wb["soft_skills"]["status"] == "warn"
    assert wb["file_name"]["status"] == "pass"


def test_every_template_renders_safely():
    from app.resume_templates import PREMIUM_IDS, TEMPLATES

    assert len(TEMPLATES) == 13 and {"fresher", "minimal"} <= {t["id"] for t in TEMPLATES if not t["premium"]}
    for t in TEMPLATES:
        html = render(DATA, t["id"], "#0b7f91")
        assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html, t["id"]
        assert "Backend Developer" in html and "FastAPI" in html, t["id"]
        assert ("UNLOCK FOR" in render(DATA, t["id"], locked=True, price=99)) or t["id"] not in PREMIUM_IDS
