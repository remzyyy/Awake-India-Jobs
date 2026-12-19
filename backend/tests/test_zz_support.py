"""Help Center and support queries: the AI answers first, then the team (admin) takes over."""
import uuid

from app.core import SessionLocal
from app.models import Notification, User
from tests.test_z_features import c, login, new_candidate  # noqa: F401  (c is the shared client fixture)


def _mail(name):
    return f"{name}-{uuid.uuid4().hex[:8]}@example.com"


def _admin_notes():
    with SessionLocal() as db:
        admin = db.query(User).filter(User.email == "admin@awake.in").first()
        return db.query(Notification).filter(Notification.user_id == admin.id, Notification.kind == "support").count()


def test_help_center_is_public(c):  # noqa: F811
    home = c.get("/api/help").json()
    assert home["topics"] and home["popular"] and home["guides"]
    assert all(t["articles"] > 0 for t in home["topics"])
    hits = c.get("/api/help/articles", params={"q": "forgot password"}).json()
    assert hits[0]["slug"] == "forgot-password"
    art = c.get("/api/help/articles/forgot-password").json()
    assert "Forgot password" in art["body"] and isinstance(art["related"], list)
    assert c.get("/api/help/articles/nope").status_code == 404
    assert c.post("/api/support/tickets", json={"message": "hello there"}).status_code == 401


def test_ai_answers_then_user_escalates_then_team_replies(c):  # noqa: F811
    cand = new_candidate(c, _mail("support1"))
    before = _admin_notes()
    t = c.post("/api/support/tickets", headers=cand, json={"message": "How do I upload my resume?"}).json()
    assert t["status"] == "ai_answered"
    assert [m["sender"] for m in t["messages"]] == ["user", "ai"]
    assert any(a["slug"] == "upload-resume" for a in t["messages"][1]["articles"])
    assert _admin_notes() == before  # nobody bothered yet

    t = c.post(f"/api/support/tickets/{t['id']}/escalate", headers=cand).json()
    assert t["status"] == "open" and _admin_notes() == before + 1

    adm = login(c, "admin@awake.in", "Admin@12345")
    inbox = c.get("/api/support/admin/tickets", headers=adm, params={"status": "open"}).json()
    assert any(x["id"] == t["id"] for x in inbox["items"]) and inbox["counts"]["open"] >= 1
    assert c.get("/api/support/admin/tickets", headers=cand).status_code == 403

    t = c.post(f"/api/support/tickets/{t['id']}/messages", headers=adm, json={"body": "Use a PDF under 5 MB, then press Fill profile."}).json()
    assert t["status"] == "answered" and t["messages"][-1]["sender"] == "team"
    mine = c.get("/api/support/tickets", headers=cand).json()
    assert mine[0]["id"] == t["id"] and mine[0]["user_unread"]
    assert not c.get(f"/api/support/tickets/{t['id']}", headers=cand).json()["user_unread"]

    # a follow-up goes back to the team; closing works
    t = c.post(f"/api/support/tickets/{t['id']}/messages", headers=cand, json={"body": "Thanks, one more thing"}).json()
    assert t["status"] == "open"
    assert c.post(f"/api/support/tickets/{t['id']}/resolve", headers=cand).json()["status"] == "closed"


def test_payment_question_goes_straight_to_team_and_tickets_are_private(c):  # noqa: F811
    cand = new_candidate(c, _mail("support2"))
    other = new_candidate(c, _mail("support3"))
    t = c.post("/api/support/tickets", headers=cand, json={"message": "Paise kat gaye but premium template unlock nahi hua, refund chahiye"}).json()
    assert t["status"] == "open" and t["escalated_reason"] == "Payment or refund"
    assert "team" in t["messages"][1]["body"].lower()
    assert c.get(f"/api/support/tickets/{t['id']}", headers=other).status_code == 404
    assert c.post(f"/api/support/tickets/{t['id']}/messages", headers=other, json={"body": "hi"}).status_code == 404


def test_new_team_query_is_emailed_to_the_owner(c):  # noqa: F811
    from app.core import settings
    from app.models import EmailOutbox

    old = settings.SUPPORT_EMAIL
    settings.SUPPORT_EMAIL = "owner-inbox@example.com"
    try:
        cand = new_candidate(c, _mail("support4"))
        t = c.post("/api/support/tickets", headers=cand, json={"message": "Refund chahiye, payment fail ho gaya"}).json()
        with SessionLocal() as db:
            mail = db.query(EmailOutbox).filter(EmailOutbox.to == "owner-inbox@example.com").order_by(EmailOutbox.id.desc()).first()
        assert mail and f"#{t['id']}" in mail.subject and "Refund chahiye" in mail.body and f"ticket={t['id']}" in mail.body
    finally:
        settings.SUPPORT_EMAIL = old


def test_search_page_has_summary_kinds_and_partial_words(c):  # noqa: F811
    r = c.get("/api/help/search", params={"q": "forgot password"}).json()
    assert r["top"] == "forgot-password" and r["summary"] and r["results"][0]["kind"] == "How To"
    assert c.get("/api/help/search", params={"q": "passw"}).json()["results"]  # partial word still finds articles
    assert c.get("/api/help/search", params={"q": ""}).json() == {"q": "", "summary": "", "top": None, "results": []}


def test_any_skill_is_suggested_and_empty_searches_show_related_jobs(c):  # noqa: F811
    vals = [x["value"].lower() for x in c.get("/api/jobs/suggest", params={"q": "tal"}).json()]
    assert "tally" in vals  # non-tech skill with no job still suggested
    r = c.get("/api/jobs", params={"q": "zzqxwv"}).json()
    assert r["total"] == 0 and r["related"]["items"] and "latest jobs" in r["related"]["note"]
    assert "related" not in c.get("/api/jobs").json()
    assert c.get("/api/jobs/locations", params={"q": "shiml"}).json()[0].startswith("Shimla")
