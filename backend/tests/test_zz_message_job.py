"""A chat between a candidate and a recruiter shows the job it is about, with the application date."""
from tests.test_z_features import c, login, new_candidate  # noqa: F401  (c is the shared client fixture)


def test_conversation_carries_job_context(c):  # noqa: F811
    cand = new_candidate(c, "msgjob@example.com")
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    cand_id = c.get("/api/auth/me", headers=cand).json()["id"]
    rec_id = c.get("/api/auth/me", headers=rec).json()["id"]
    job = next(j for j in c.get("/api/recruiter/jobs", headers=rec).json() if j["status"] == "published")
    assert c.post(f"/api/jobs/{job['id']}/apply", headers=cand, json={}).status_code == 200

    # no job_id on the message: the job comes from the candidate's application to the recruiter's company
    assert c.post("/api/messages", headers=cand, json={"recipient_id": rec_id, "body": "Hello, I applied."}).status_code == 200
    convo = c.get(f"/api/messages/with/{rec_id}", headers=cand).json()
    assert convo["job"]["id"] == job["id"] and convo["job"]["title"] == job["title"]
    assert convo["application"]["applied_at"] and convo["user"]["role"] == "recruiter" and convo["user"]["company"]

    thread = next(t for t in c.get("/api/messages/threads", headers=rec).json() if t["user_id"] == cand_id)
    assert thread["job_title"] == job["title"] and thread["mine"] is False
    assert c.get(f"/api/messages/with/{cand_id}", headers=rec).json()["job"]["id"] == job["id"]


def test_message_shows_in_bell_and_badges_the_chat_icon(c):  # noqa: F811
    cand = new_candidate(c, "msgnotif@example.com")
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    cand_id = c.get("/api/auth/me", headers=cand).json()["id"]
    rec_id = c.get("/api/auth/me", headers=rec).json()["id"]
    assert c.post("/api/messages", headers=rec, json={"recipient_id": cand_id, "body": "Are you free today?"}).status_code == 200

    r = c.get("/api/notifications", headers=cand).json()
    assert r["items"][0]["kind"] == "message" and r["messages_unread"] == 1
    c.get(f"/api/messages/with/{rec_id}", headers=cand)  # opening the chat marks it read
    r = c.get("/api/notifications", headers=cand).json()
    assert r["messages_unread"] == 0 and r["items"][0]["read"] is True
