"""Role-based skill assessments: start, autosave, submit, result with strong/weak topics, certificate and verify."""
from datetime import datetime, timedelta

from app.assessment_bank import QUESTIONS, ROLES, SUBJECTS
from app.core import SessionLocal
from app.models import AssessmentAttempt
from tests.test_z_features import c, login, new_candidate  # noqa: F401


def test_bank_is_consistent():
    for sid, s in SUBJECTS.items():
        assert len(s["questions"]) >= 30, sid  # a pool bigger than one test, so retakes differ
        assert len({q[1] for q in s["questions"]}) == len(s["questions"]), f"duplicate question text in {sid}"
        for t in s["topics"]:
            assert sum(1 for q in s["questions"] if q[0] == t) >= 6, (sid, t)
    assert all(r["subjects"] for r in ROLES)


def shown_answers(attempt, right_topics=None):
    """Pick the shown option index: correct for questions in right_topics (all if None), wrong otherwise."""
    out = {}
    for q in attempt["questions"]:
        bank = QUESTIONS[q["id"]]
        correct_text = bank["options"][bank["answer"]]
        want_right = right_topics is None or bank["topic"] in right_topics
        idx = q["options"].index(correct_text)
        out[q["id"]] = idx if want_right else (idx + 1) % 4
    return out


def test_full_flow_pass_certificate_verify(c):  # noqa: F811
    h = new_candidate(c, "assess1@example.com")
    cat = c.get("/api/assessments/catalog", headers=h).json()
    fe = next(r for r in cat["roles"] if r["id"] == "frontend")
    assert any(s["id"] == "javascript" for s in fe["subjects"])
    assert c.post("/api/assessments/start", headers=h, json={"role": "frontend", "subject": "java"}).status_code == 422  # not a frontend subject

    aid = c.post("/api/assessments/start", headers=h, json={"role": "frontend", "subject": "javascript"}).json()["id"]
    a = c.get(f"/api/assessments/{aid}", headers=h).json()
    assert a["status"] == "in_progress" and len(a["questions"]) == 15 and a["minutes"] == 15 and 880 < a["seconds_left"] <= 900
    assert "answer" not in a["questions"][0] and "explain" not in a["questions"][0]  # no answers leak before submit
    # starting again resumes the same attempt
    assert c.post("/api/assessments/start", headers=h, json={"role": "frontend", "subject": "javascript"}).json() == {"id": aid, "resumed": True}

    # right on 'types', 'functions', 'async' (4 each); wrong on 'arrays' (3) -> 12/15 = 80%
    ans = shown_answers(a, {"types", "functions", "async"})
    first = a["questions"][0]["id"]
    assert c.put(f"/api/assessments/{aid}/answers", headers=h, json={"answers": {first: ans[first]}}).json()["answered"] == 1
    again = c.get(f"/api/assessments/{aid}", headers=h).json()
    assert again["questions"][0]["selected"] == ans[first]  # autosave survives a refresh

    r = c.post(f"/api/assessments/{aid}/submit", headers=h, json={"answers": ans}).json()
    # the 15 questions are drawn from a bigger pool, so each topic has 3 or 4 of them: 11 or 12 right, 73% to 80%
    n_right = sum(1 for q in a["questions"] if QUESTIONS[q["id"]]["topic"] != "arrays")
    assert r["score"] == n_right and n_right in (11, 12) and r["percent"] == round(100 * n_right / 15) and r["grade"] == "Merit" and r["passed"]
    assert c.post(f"/api/assessments/{aid}/submit", headers=h, json={"answers": ans}).status_code == 409

    res = c.get(f"/api/assessments/{aid}/result", headers=h).json()
    assert set(res["strong"]) == {"Data types & coercion", "Functions, scope & closures", "Async (Promises & async/await)"}
    assert res["weak"] == ["Arrays & objects"]
    assert len(res["review"]) == 15 and all("explain" in x for x in res["review"])

    pdf = c.get(f"/api/assessments/{aid}/certificate", headers=h)
    assert pdf.status_code == 200 and pdf.content[:5] == b"%PDF-" and pdf.headers["content-type"] == "application/pdf"
    code = res["certificate_code"]
    v = c.get(f"/api/assessments/verify/{code}").json()  # public, no login
    assert v["valid"] and v["role_name"] == "Frontend Developer" and v["subject_name"] == "JavaScript" and v["percent"] == r["percent"]
    assert c.get("/api/assessments/verify/AIT-NOPE").status_code == 404

    hist = c.get("/api/assessments/history", headers=h).json()
    assert hist[0]["id"] == aid and hist[0]["passed"]


def test_fail_no_certificate_and_privacy(c):  # noqa: F811
    h = new_candidate(c, "assess2@example.com")
    other = new_candidate(c, "assess3@example.com")
    aid = c.post("/api/assessments/start", headers=h, json={"role": "data-analyst", "subject": "sql"}).json()["id"]
    a = c.get(f"/api/assessments/{aid}", headers=h).json()
    assert c.get(f"/api/assessments/{aid}", headers=other).status_code == 404  # someone else's attempt
    assert c.get(f"/api/assessments/{aid}/result", headers=h).status_code == 409  # not finished yet
    r = c.post(f"/api/assessments/{aid}/submit", headers=h, json={"answers": shown_answers(a, {"basics"})}).json()
    n_right = sum(1 for q in a["questions"] if QUESTIONS[q["id"]]["topic"] == "basics")  # 3 or 4 of the 15, by the random draw
    assert r["percent"] == round(100 * n_right / 15) and not r["passed"] and r["grade"] == "Not passed"
    assert c.get(f"/api/assessments/{aid}/certificate", headers=h).status_code == 403
    res = c.get(f"/api/assessments/{aid}/result", headers=h).json()
    assert res["strong"] == ["Querying basics"] and len(res["weak"]) == 3 and res["certificate_code"] is None


def test_timeout_grades_saved_answers_and_daily_limit(c):  # noqa: F811
    h = new_candidate(c, "assess4@example.com")
    aid = c.post("/api/assessments/start", headers=h, json={"role": "devops", "subject": "git"}).json()["id"]
    a = c.get(f"/api/assessments/{aid}", headers=h).json()
    c.put(f"/api/assessments/{aid}/answers", headers=h, json={"answers": shown_answers(a)})  # all correct, never submitted
    db = SessionLocal()
    row = db.get(AssessmentAttempt, aid)
    row.expires_at = datetime.utcnow() - timedelta(minutes=10)
    db.commit()
    db.close()
    late = c.get(f"/api/assessments/{aid}", headers=h).json()
    assert late["status"] == "submitted" and late["timed_out"] and late["percent"] == 100
    for _ in range(2):
        nid = c.post("/api/assessments/start", headers=h, json={"role": "devops", "subject": "git"}).json()["id"]
        c.post(f"/api/assessments/{nid}/submit", headers=h, json={"answers": {}})
    r = c.post("/api/assessments/start", headers=h, json={"role": "devops", "subject": "git"})
    assert r.status_code == 429


def test_recruiter_cannot_take(c):  # noqa: F811
    h = login(c, "recruiter@awake.in", "Recruiter@123")
    assert c.get("/api/assessments/catalog", headers=h).status_code == 403


# ---------------------------------------------------------------------------------------------
# tailored tests: questions chosen from the JD and the candidate's resume
# ---------------------------------------------------------------------------------------------
def make_job(title, description, skills):
    from app.models import Company, Job, JobSkill
    from app.services import get_skill

    db = SessionLocal()
    j = Job(company_id=db.query(Company).first().id, title=title, description=description, status="published", posted_at=datetime.utcnow())
    j.skills = [JobSkill(skill=get_skill(db, s)) for s in skills]
    db.add(j)
    db.commit()
    jid = j.id
    db.close()
    return jid


def bank_subjects(attempt):
    from app.assessment_bank import QUESTIONS as Q
    return [Q[q["id"]]["subject"] for q in attempt["questions"]]


def test_plan_weights_jd_and_resume():
    from app import assessment_fit as fit

    class J:  # a job stand-in: plan() only needs the title when the JD names no skill
        title = "Frontend Developer"

    pl = fit.plan(J(), "We need React, JavaScript and CSS. Git is a plus.", ["react"], "Built apps in React and Python", ["react", "python"])
    ids = [s["id"] for s in pl["subjects"]]
    assert ids[0] == "react" and pl["subjects"][0]["why"] == "In the job and on your resume"
    assert set(ids) == {"react", "javascript", "html-css", "git"}  # python is on the resume but the job does not ask for it
    alloc = fit.allocate(pl["subjects"], 15)
    assert sum(alloc.values()) == 15 and min(alloc.values()) >= 2 and alloc["react"] == max(alloc.values())
    # no skill in the JD: the bank role closest to the job title decides
    assert "react" in [s["id"] for s in fit.plan(J(), "Great team, good pay.", [], "", [])["subjects"]]
    # no job: the resume decides
    assert {s["id"] for s in fit.plan(None, "", (), "SQL reports in Excel and Power BI", [])["subjects"]} == {"sql", "excel-office", "data-analysis"}


def test_job_assessment_follows_jd_and_resume(c):  # noqa: F811
    h = new_candidate(c, "assess5@example.com", skills=("react", "javascript", "python"))
    jid = make_job("React Frontend Developer", "Build UIs with React and JavaScript. Good HTML and CSS. Use Git daily.", ["react", "javascript"])
    plan = c.get(f"/api/assessments/for-job/{jid}", headers=h).json()
    assert [s["name"] for s in plan["subjects"]][:2] == ["React", "JavaScript"] and "python" not in plan["jd_skills"]
    assert any(j["id"] == jid for j in c.get("/api/assessments/for-me", headers=h).json()["jobs"]) is False  # not applied or saved yet
    c.post(f"/api/jobs/{jid}/save", headers=h)
    me = c.get("/api/assessments/for-me", headers=h).json()
    assert next(j for j in me["jobs"] if j["id"] == jid)["subjects"][0]["name"] == "React" and me["resume_test"]["available"]

    r = c.post("/api/assessments/start", headers=h, json={"job_id": jid}).json()
    a = c.get(f"/api/assessments/{r['id']}", headers=h).json()
    subs = bank_subjects(a)
    assert len(subs) == 15 and set(subs) <= {"react", "javascript", "html-css", "git"} and "python" not in subs
    assert subs.count("react") >= subs.count("git") and a["role_name"].startswith("React Frontend Developer") and a["subject_name"].startswith("Job-fit")
    assert c.post("/api/assessments/start", headers=h, json={"job_id": jid}).json() == {"id": r["id"], "resumed": True}

    res_ = c.post(f"/api/assessments/{r['id']}/submit", headers=h, json={"answers": shown_answers(a)}).json()
    assert res_["percent"] == 100 and res_["passed"]
    res = c.get(f"/api/assessments/{r['id']}/result", headers=h).json()
    assert {t["topic"] for t in res["topics"]} <= {"React", "JavaScript", "HTML & CSS", "Git & Version Control"} and res["learn_url"]
    assert c.get(f"/api/assessments/{r['id']}/certificate", headers=h).content[:5] == b"%PDF-"
    assert c.post("/api/assessments/start", headers=h, json={"job_id": 999999}).status_code == 404


def test_resume_assessment_and_llm_questions(c, monkeypatch):  # noqa: F811
    from app import ai

    bare = new_candidate(c, "assess6@example.com", complete=False)
    assert c.post("/api/assessments/start", headers=bare, json={"mode": "resume"}).status_code == 422  # nothing to tailor to

    h = new_candidate(c, "assess7@example.com", skills=("sql", "excel", "power bi"))
    gen = {"questions": [{"skill": "SQL", "text": f"In a sales report, which SQL clause filters grouped rows? ({i})", "options": ["WHERE", "HAVING", "ORDER BY", "LIMIT"],
                          "answer": 1, "explain": "HAVING filters after GROUP BY."} for i in range(5)] + [{"text": "bad", "options": ["a"], "answer": 9}]}
    monkeypatch.setattr(ai, "_llm_json", lambda system, user: gen)
    aid = c.post("/api/assessments/start", headers=h, json={"mode": "resume"}).json()["id"]
    a = c.get(f"/api/assessments/{aid}", headers=h).json()
    gen_ids = [q["id"] for q in a["questions"] if q["id"].startswith("gen-")]
    assert len(a["questions"]) == 15 and len(gen_ids) == 5 and "answer" not in a["questions"][0]
    assert set(bank_subjects({"questions": [q for q in a["questions"] if not q["id"].startswith("gen-")]})) <= {"sql", "excel-office", "data-analysis", "python"}  # python: from the profile summary
    answers = {}
    for q in a["questions"]:
        answers[q["id"]] = q["options"].index("HAVING") if q["id"].startswith("gen-") else shown_answers({"questions": [q]})[q["id"]]
    for index in range(14):
        step = c.post(f"/api/assessments/{aid}/advance", headers=h, json={"index": index, "answers": answers})
        assert step.status_code == 200
    assert c.post(f"/api/assessments/{aid}/submit", headers=h, json={"answers": answers}).json()["percent"] == 100
    res = c.get(f"/api/assessments/{aid}/result", headers=h).json()
    assert any(t["topic"] == "SQL" and t["total"] == 5 for t in res["topics"]) and res["role_name"] == "Based on your resume"


def test_resume_retries_are_unlimited(c):
    h = new_candidate(c, "resume-retries@example.com", skills=("sql", "excel"))
    attempts = set()
    for _ in range(5):
        start = c.post("/api/assessments/start", headers=h, json={"mode": "resume"})
        assert start.status_code == 200
        aid = start.json()["id"]
        assert aid not in attempts
        attempts.add(aid)
        assert c.post(f"/api/assessments/{aid}/submit", headers=h, json={"answers": {}}).status_code == 200


def test_career_goal_assessment(c, monkeypatch):
    import docx
    import io
    from app import ai
    monkeypatch.setattr(ai, "_llm_json", lambda *args, **kwargs: None)
    h = new_candidate(c, "career-goals@example.com")
    for field, evidence, term in [
        ("Accounts", "Accountant with Tally, GST and bank reconciliation experience", "invoice"),
        ("Digital Marketing", "Digital marketing specialist working on SEO, Google Ads and campaigns", "campaign")
    ]:
        doc = docx.Document()
        doc.add_paragraph(evidence)
        buf = io.BytesIO()
        doc.save(buf)
        resume = c.post("/api/candidate/resume", headers=h, files={"file":("cv.docx", buf.getvalue())}).json()
        assert resume["career"]["detected"] == field and resume["career"]["keywords"]
        goal = dict(background=field, target="AI", role="AI Analyst", level="Beginner")
        path = f"/api/candidate/resumes/{resume['id']}/goal"
        assert c.put(path, headers=h, json=goal).status_code == 200
        plan = c.get("/api/assessments/for-me", headers=h).json()["resume_test"]
        assert plan["goal"]["label"] == field + " with AI"
        aid = c.post("/api/assessments/start", headers=h, json={"mode":"resume"}).json()["id"]
        root = f"/api/assessments/{aid}"
        qs = c.get(root, headers=h).json()["questions"]
        assert len(set(q["id"] for q in qs)) == 15
        assert any(term in q["text"].lower() and "AI" in q["text"] for q in qs)
        assert c.post(root+"/submit", headers=h, json={"answers":{}}).status_code == 200
        result = c.get(root+"/result", headers=h).json()
        assert len(result["review"]) == 15 and field + " with AI" in result["role_name"]


def test_resume_experience_and_clock(c, monkeypatch):
    from app.core import settings
    from app import ai
    monkeypatch.setattr(ai, "_llm_json", lambda *args: None)
    monkeypatch.setattr(settings, "RESUME_QUESTIONS", "5")
    h = new_candidate(c, "marketing-timer@example.com", complete=False)
    assert c.put("/api/candidate/profile", headers=h, json={
        "experience_years": 5, "headline": "Digital Marketing", "skills": ["seo", "digital marketing"]
    }).status_code == 200
    info = c.get("/api/assessments/for-me", headers=h).json()["resume_test"]
    assert info["difficulty"] == "Advanced" and info["count"] == 5
    aid = c.post("/api/assessments/start", headers=h, json={"mode":"resume"}).json()["id"]
    url = f"/api/assessments/{aid}"
    a = c.get(url, headers=h).json()
    assert a["per_question"] and 298 <= a["seconds_left"] <= 300
    qs = a["questions"]
    assert len(qs) == 5 and all(q["id"].startswith("dm-case-") for q in qs)
    step = {"index":0, "answers":{q["id"]:1 for q in qs}}
    assert c.post(url+"/advance", headers=h, json=step).json()["seconds_left"] == 240
    assert c.post(url+"/advance", headers=h, json=step).json()["seconds_left"] > 238
    with SessionLocal() as db:
        attempt = db.get(AssessmentAttempt, aid)
        attempt.expires_at -= timedelta(seconds=61)
        db.commit()
    c.put(url+"/answers", headers=h, json={"answers":{q["id"]:2 for q in qs}})
    assert [q["selected"] for q in c.get(url, headers=h).json()["questions"]] == [1,None,2,None,None]
    with SessionLocal() as db:
        db.get(AssessmentAttempt, aid).expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.commit()
    assert c.get(url, headers=h).json()["timed_out"]
