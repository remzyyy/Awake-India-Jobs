from app.core import SessionLocal, settings
from app.models import EmailOutbox
from tests.test_z_features import c, new_candidate  # noqa: F401


def test_candidate_login_needs_otp_then_gets_verified_mail(c):
    new_candidate(c, "otpflow@example.com")
    with SessionLocal() as s:
        from app.models import User

        u = s.query(User).filter(User.email == "otpflow@example.com").first()
        u.phone = "9876543210"
        s.commit()
    settings.CANDIDATE_LOGIN_OTP = True
    r = c.post("/api/auth/login", json={"email": "otpflow@example.com", "password": "Password123"})
    assert r.status_code == 200 and r.json()["otp_required"] and "token" not in r.json()
    assert r.json()["channels"] == ["email", "whatsapp"]
    code = r.json()["dev_code"]
    with SessionLocal() as s:
        assert s.query(EmailOutbox).filter(EmailOutbox.to == "919876543210", EmailOutbox.subject == "WhatsApp OTP",
                                       EmailOutbox.body.contains(code)).count() == 1
    assert c.post("/api/auth/otp/verify", json={"email": "otpflow@example.com", "code": "000000" if code != "000000" else "111111"}).status_code == 401
    v = c.post("/api/auth/otp/verify", json={"email": "otpflow@example.com", "code": code})
    assert v.status_code == 200 and v.json()["token"]
    with SessionLocal() as s:
        assert s.query(EmailOutbox).filter(EmailOutbox.to == "otpflow@example.com", EmailOutbox.subject.like("You logged in%")).count() == 1
    # recruiters are not asked for a code
    assert "token" in c.post("/api/auth/login", json={"email": "recruiter@awake.in", "password": "Recruiter@123"}).json()


def test_otp_burns_after_five_wrong_guesses(c):
    settings.CANDIDATE_LOGIN_OTP = True
    code = c.post("/api/auth/otp/request", json={"email": "brute@example.com"}).json()["dev_code"]
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert c.post("/api/auth/otp/verify", json={"email": "brute@example.com", "code": wrong}).status_code == 401
    assert c.post("/api/auth/otp/verify", json={"email": "brute@example.com", "code": code}).status_code == 401


def test_forgot_password_resets_with_emailed_code(c):
    new_candidate(c, "forgot@example.com")
    # unknown email gets the same reply and no link
    r = c.post("/api/auth/password/forgot", json={"email": "nobody-here@example.com"})
    assert r.status_code == 200 and "dev_link" not in r.json()
    r = c.post("/api/auth/password/forgot", json={"email": "forgot@example.com"})
    assert r.status_code == 200 and r.json()["message"] == c.post("/api/auth/password/forgot", json={"email": "nobody-here@example.com"}).json()["message"]
    link = r.json()["dev_link"]
    assert "/reset-password?token=" in link
    token = link.split("token=")[1]
    with SessionLocal() as s:
        assert s.query(EmailOutbox).filter(EmailOutbox.to == "forgot@example.com", EmailOutbox.body.contains(link)).count() == 1
        from app.models import OtpCode
        assert s.query(OtpCode).filter(OtpCode.code == token).count() == 0  # only the hash is stored
    bad = token[:-4] + ("aaaa" if not token.endswith("aaaa") else "bbbb")
    assert c.post("/api/auth/password/reset/check", json={"token": bad}).status_code == 400
    chk = c.post("/api/auth/password/reset/check", json={"token": token})
    assert chk.status_code == 200 and chk.json()["email"].endswith("@example.com") and "forgot" not in chk.json()["email"]
    assert c.post("/api/auth/password/reset", json={"token": bad, "new_password": "NewPass456"}).status_code == 400
    assert c.post("/api/auth/password/reset", json={"token": token, "new_password": "short"}).status_code == 422
    assert c.post("/api/auth/password/reset", json={"token": token, "new_password": "NewPass456"}).status_code == 200
    # link is single use, old password is gone, new one works
    assert c.post("/api/auth/password/reset", json={"token": token, "new_password": "Other789xx"}).status_code == 400
    assert c.post("/api/auth/login", json={"email": "forgot@example.com", "password": "Password123"}).status_code == 401
    assert "token" in c.post("/api/auth/login", json={"email": "forgot@example.com", "password": "NewPass456"}).json()
    with SessionLocal() as s:
        assert s.query(EmailOutbox).filter(EmailOutbox.to == "forgot@example.com", EmailOutbox.subject.like("%password was changed")).count() == 1


def test_first_login_after_reset_skips_otp_once(c):
    new_candidate(c, "afterreset@example.com")
    settings.CANDIDATE_LOGIN_OTP = True
    token = c.post("/api/auth/password/forgot", json={"email": "afterreset@example.com"}).json()["dev_link"].split("token=")[1]
    assert c.post("/api/auth/password/reset", json={"token": token, "new_password": "Fresh12345"}).status_code == 200
    # wrong password still fails and does not use up the skip
    assert c.post("/api/auth/login", json={"email": "afterreset@example.com", "password": "Wrong12345"}).status_code == 401
    first = c.post("/api/auth/login", json={"email": "afterreset@example.com", "password": "Fresh12345"}).json()
    assert "token" in first and not first.get("otp_required")
    # later logins ask for the code again
    assert c.post("/api/auth/login", json={"email": "afterreset@example.com", "password": "Fresh12345"}).json()["otp_required"]


def test_logout_requires_fresh_otp_for_both_roles(c):
    from app.models import OtpCode
    for role in ("candidate", "recruiter"):
        email = "logout-" + role + "@example.com"
        credentials = {"email": email, "password": "Password123"}
        h = new_candidate(c, email)
        if role == "recruiter":
            from app.models import User
            with SessionLocal() as db:
                db.query(User).filter_by(email=email).update({"role": role})
                db.commit()
        assert c.post("/api/auth/logout", headers=h).status_code == 200
        assert c.get("/api/auth/me", headers=h).status_code == 401
        first = c.post("/api/auth/login", json=credentials).json()
        assert first["otp_required"] and "token" not in first and "dev_code" not in first
        assert first["channels"] == ["email"]
        resend = c.post("/api/auth/otp/request", json={"email": email}).json()
        assert "dev_code" not in resend
        with SessionLocal() as db:
            rows = db.query(OtpCode).filter_by(email=email, purpose="login").order_by(OtpCode.id.desc()).all()
            assert len(rows) == 2 and rows[1].used
            code = rows[0].code
        bad = "111111" if code != "111111" else "000000"
        assert c.post("/api/auth/otp/verify", json={"email":email, "code":bad}).status_code == 401
        payload = {"email":email, "code":code}
        auth = c.post("/api/auth/otp/verify", json=payload).json()
        assert auth["user"]["role"] == role
        assert c.post("/api/auth/otp/verify", json=payload).status_code == 401
        assert c.get("/api/auth/me", headers={"Authorization":"Bearer " + auth["token"]}).status_code == 200
        assert c.get("/api/auth/me", headers=h).status_code == 401
