from datetime import datetime, timedelta
from tests.test_z_features import c
from app.core import SessionLocal, make_token
from app.models import User, Company, Job, Application, Interview, Notification, CandidateProfile, EmailOutbox
from app.routers.placements import today, checkins, track, Placement, CheckIn


def assert_reminded_once(db, aid, day):
    records = db.query(CheckIn).filter_by(application_id=aid)
    before = records.count()
    checkins(db, day)
    assert records.count() == before + 1
    checkins(db, day)
    assert records.count() == before + 1


def setup_case(tag):
    with SessionLocal() as db:
        users = [User(name=tag+str(i), role=r, email=f"{tag}{i}@example.com") for i, r in enumerate(
            ("candidate", "recruiter", "admin", "candidate", "recruiter"))]
        db.add_all(users)
        db.flush()
        co = Company(owner_id=users[1].id, name=tag, status="approved")
        db.add(co)
        db.flush()
        job = Job(company_id=co.id, title="Engineer", description="Example job")
        db.add(job)
        db.flush()
        app = Application(job_id=job.id, candidate_id=users[0].id, status="Interview",
                          created_at=datetime.utcnow()-timedelta(days=90))
        db.add(app)
        db.commit()
        return app.id, [{"Authorization":"Bearer "+make_token(u.id,u.role)} for u in users]


def test_offer_join_review(c):
    aid, (student, rec, admin, other, wrong_rec) = setup_case("offercheck")
    root = "/api/placements"
    path = f"{root}/{aid}"
    with SessionLocal() as db:
        person = db.get(Application, aid).candidate
        person.phone = "9999999999"
        db.add(CandidateProfile(user_id=person.id, whatsapp_opt_in=True))
        db.commit()
    def post(route, who, **body):
        return c.post(path+"/"+route, headers=who, json=body)
    def send(who):
        from io import BytesIO
        from reportlab.pdfgen.canvas import Canvas
        out = BytesIO()
        pdf = Canvas(out)
        pdf.drawString(40, 600, "Test offer")
        pdf.save()
        return c.post(path+"/offer", headers=who, data={"joining":str(today())},
                      files={"letter":("offer.pdf",out.getvalue(),"application/pdf")})
    assert send(wrong_rec).status_code == 404
    assert send(rec).status_code == 200
    assert send(rec).status_code == 409
    assert c.get(path+"/file/offer", headers=other).status_code == 404
    assert c.get(path+"/file/offer", headers=student).content.startswith(b"%PDF")
    assert post("status", student,status="received").is_success
    assert post("status", student,status="accepted",day=str(today())).is_success
    with SessionLocal() as db:
        assert_reminded_once(db, aid, today()+timedelta(days=2))
    assert post("status", student,status="joined",day=str(today()+timedelta(days=1))).status_code == 422
    assert post("status",student,status="joined",day=str(today())).is_success
    with SessionLocal() as db:
        assert db.query(Notification).filter_by(title="Congratulations on joining!",link=f"/placements?application={aid}").count() == 1
        for channel in ("email", "whatsapp"):
            assert db.query(EmailOutbox).filter(EmailOutbox.channel == channel,
                    EmailOutbox.body.contains("private placement feedback"), EmailOutbox.body.contains(f"application={aid}")).count() == 1
    assert post("decision", student,action="verify",evidence="test").status_code == 403
    values = dict(interview=4,recruiter=4,platform=5,package=420000,money_requested=True,experience="Private note",story="Great start")
    assert post("feedback",student,**values).is_success
    assert "Private note" not in c.get(root,headers=rec).text
    assert post("employer",rec,status="joined").is_success
    assert post("decision",admin,action="verify",evidence="Checked").is_success
    assert post("decision",admin,action="publish").status_code == 409
    assert post("feedback",student,consent=True,**values).is_success
    assert post("decision",admin,action="publish").is_success
    impact = c.get(root+"/impact").json()
    assert "Great start" in str(impact) and "Private note" not in str(impact) and not impact["highest"]
    assert post("feedback",student,**values).is_success
    assert "Great start" not in c.get(root+"/impact").text
    assert post("decision",admin,action="invoice",amount=3000,evidence="Signed test").is_success
    assert post("decision",admin,action="invoice",amount=3000,evidence="Signed test").status_code == 409
    for kind, who in [("invoice",rec),("poster",student),("certificate",student)]:
        assert c.get(path+"/file/"+kind,headers=who).content.startswith(b"%PDF")
    assert c.get(path+"/file/invoice",headers=student).status_code == 404
    with SessionLocal() as db:
        assert_reminded_once(db, aid, today()+timedelta(days=30))
        assert c.get(root+"/verify/"+db.get(Placement,aid).code).is_success


def test_unreported_interview(c):
    aid, (student, rec, admin, other, wrong_rec) = setup_case("outsidecheck")
    with SessionLocal() as db:
        iv = Interview(application_id=aid, scheduled_at=datetime.combine(today(), datetime.min.time()), status="completed")
        db.add(iv)
        track(db,db.get(Application,aid),iv)
        db.commit()
        for day in (7,15,30):
            assert_reminded_once(db, aid, today()+timedelta(days=day))
    url = f"/api/placements/{aid}"
    assert c.post(url+"/status",headers=student,json={"status":"joined","day":str(today()-timedelta(days=31))}).is_success
    assert c.post(url+"/followup",headers=student,json={"salary":"late","environment":4,"satisfaction":3}).is_success
    assert "late" not in c.get("/api/placements",headers=rec).text


def test_whatsapp_email_pair(c, monkeypatch):
    from app import services as svc
    aid, _ = setup_case("wa_pair")
    sent = []
    for key, value in dict(WHATSAPP_TOKEN="fake", WHATSAPP_PHONE_ID="123",
                           WHATSAPP_UPDATE_TEMPLATE="account_update", WHATSAPP_UPDATE_LANGUAGE="en").items():
        monkeypatch.setattr(svc.settings, key, value)
    monkeypatch.setattr(svc, "_whatsapp_post", lambda to, payload: sent.append(payload))
    monkeypatch.setattr(svc, "_after_commit", lambda db, row, send: send())
    with SessionLocal() as db:
        user = db.get(Application, aid).candidate
        user.phone = "9999999998"
        profile = CandidateProfile(user_id=user.id, whatsapp_opt_in=False)
        db.add(profile)
        db.flush()
        svc.notify(db, user.id, "Test", email=True)
        assert not sent
        profile.whatsapp_opt_in = True
        db.flush()
        svc.notify(db, user.id, "Private subject", "private reply", "/help", "support", email=True)
        db.flush()
        assert db.query(EmailOutbox).filter_by(to=user.email, channel="email").count() == 2
        assert len(sent) == 1 and "private reply" not in str(sent)
        template = sent[0]["template"]
        assert template["name"] == "account_update"
        assert template["components"][0]["parameters"][2]["text"].endswith("/help")
