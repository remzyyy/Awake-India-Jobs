from tests.test_z_features import c, login, new_candidate
from app.core import SessionLocal, settings
from app.models import AppSetting, Company, User


def test_talent_filter_and_privacy(c):
    h = new_candidate(c, "local-talent@example.com")
    assert c.put("/api/candidate/profile", headers=h, json={"expected_ctc":12, "headline":"Sample analytics developer", "phone":"9876543210"}).status_code == 200
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    url = "/api/recruiter/candidates?role=Sample+analytics&category=tech"
    result = c.get(url+"&min_salary=10&max_salary=14", headers=rec).json()
    assert result["total"] == 1
    item = result["items"][0]
    assert not item.get("phone") and not item.get("resume_application")
    assert c.get(url+"&min_salary=15", headers=rec).json()["total"] == 0
    assert c.get(url+"&min_salary=15&max_salary=2",headers=rec).status_code == 422
    c.put("/api/candidate/profile", headers=h, json={"visible":False})
    assert c.get(url, headers=rec).json()["total"] == 0


def test_admin_create_login_and_job_list(c):
    admin = login(c, "admin@awake.in", "Admin@12345")
    body = {"email":"owner-test@example.com", "password":"Example-Password-123",
            "company_name":"Example Recruit 123", "owner_name":"Test owner"}
    route = "/api/admin/company-accounts"
    res = c.post(route, headers=admin, json=body)
    assert res.status_code == 200 and "password" not in res.text
    assert c.post(route, headers=admin, json=body).status_code == 409
    assert c.get("/api/admin/companies/%d/jobs" % res.json()["id"],headers=admin).json() == []
    r = c.post("/api/auth/login",json={"email":body["email"],"password":body["password"]})
    assert r.json()["otp_required"]


def test_admin_config(c, monkeypatch, tmp_path):
    from app import runtime_settings as rt, ai
    admin = login(c, "admin@awake.in", "Admin@12345")
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    for key in rt.INTEGRATIONS:
        monkeypatch.setattr(settings, key, getattr(settings,key))
    route = "/api/admin/config"
    assert c.get(route,headers=rec).status_code == 403
    assert c.put(route,headers=rec,json={}).status_code == 403
    assert c.put(route,headers=admin,json={"SECRET_KEY":"x"}).status_code == 422
    res = c.put(route,headers=admin,json={"AI_PROVIDER":"gemini","GEMINI_API_KEY":"mock-secret"})
    assert res.status_code == 200 and "mock-secret" not in res.text
    assert res.json()["ai_ready"] and ai.provider()[0] == "mock-secret"
    with SessionLocal() as db:
        assert "mock-secret" not in db.get(AppSetting,"GEMINI_API_KEY").value
        rt.load(db)
        assert ai.provider()[0] == "mock-secret"
        db.query(AppSetting).filter(AppSetting.key.in_(rt.INTEGRATIONS)).delete()
        db.commit()
