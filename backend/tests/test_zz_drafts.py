from tests.test_z_features import c, new_candidate  # noqa: F401


def test_application_draft_flow(c):
    h = new_candidate(c, "drafty@example.com")
    jid = c.get("/api/jobs").json()["items"][0]["id"]
    assert c.get(f"/api/jobs/{jid}/draft", headers=h).json()["draft"] is None
    assert c.put(f"/api/jobs/{jid}/draft", headers=h, json={"cover_note": "  "}).status_code == 400
    assert c.put(f"/api/jobs/{jid}/draft", headers=h, json={"cover_note": "v1"}).status_code == 200
    assert c.put(f"/api/jobs/{jid}/draft", headers=h, json={"cover_note": "v2"}).status_code == 200  # update, not duplicate
    assert c.get(f"/api/jobs/{jid}/draft", headers=h).json()["draft"]["cover_note"] == "v2"
    assert len(c.get("/api/drafts", headers=h).json()) == 1
    assert c.post(f"/api/jobs/{jid}/apply", headers=h, json={"cover_note": "v2"}).status_code == 200
    assert c.get(f"/api/jobs/{jid}/draft", headers=h).json()["draft"] is None  # cleared after applying
    assert c.put(f"/api/jobs/{jid}/draft", headers=h, json={"cover_note": "late"}).status_code == 409
