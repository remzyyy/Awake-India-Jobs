"""Messages can carry a file (only the two people in the chat can download it), and a chat can be pinned to the top."""
from tests.test_z_features import c, login, new_candidate  # noqa: F401  (c is the shared client fixture)


def test_send_and_download_file(c):  # noqa: F811
    cand = new_candidate(c, "msgfile@example.com")
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    other = new_candidate(c, "msgfile-other@example.com")
    cand_id = c.get("/api/auth/me", headers=cand).json()["id"]
    rec_id = c.get("/api/auth/me", headers=rec).json()["id"]

    r = c.post("/api/messages/file", headers=rec, data={"recipient_id": cand_id, "body": "Please sign this"},
               files={"file": ("offer.pdf", b"%PDF-1.4 test", "application/pdf")})
    assert r.status_code == 200
    mid = r.json()["id"]

    msg = c.get(f"/api/messages/with/{rec_id}", headers=cand).json()["messages"][-1]
    assert msg["file"] == {"name": "offer.pdf", "size": 13} and msg["body"] == "Please sign this"
    dl = c.get(f"/api/messages/{mid}/file", headers=cand)
    assert dl.status_code == 200 and dl.content == b"%PDF-1.4 test" and "attachment" in dl.headers["content-disposition"]
    assert c.get(f"/api/messages/{mid}/file", headers=other).status_code == 404

    # a file alone, without text, is fine; a disallowed type is not
    assert c.post("/api/messages/file", headers=cand, data={"recipient_id": rec_id},
                  files={"file": ("photo.png", b"\x89PNG data", "image/png")}).status_code == 200
    t = next(t for t in c.get("/api/messages/threads", headers=rec).json() if t["user_id"] == cand_id)
    assert t["last"] == "📎 photo.png"
    assert c.post("/api/messages/file", headers=cand, data={"recipient_id": rec_id},
                  files={"file": ("run.exe", b"MZ", "application/octet-stream")}).status_code == 400


def test_pin_moves_chat_to_top(c):  # noqa: F811
    rec = login(c, "recruiter@awake.in", "Recruiter@123")
    a = new_candidate(c, "pin-a@example.com")
    b = new_candidate(c, "pin-b@example.com")
    a_id = c.get("/api/auth/me", headers=a).json()["id"]
    b_id = c.get("/api/auth/me", headers=b).json()["id"]
    c.post("/api/messages", headers=rec, json={"recipient_id": a_id, "body": "older"})
    c.post("/api/messages", headers=rec, json={"recipient_id": b_id, "body": "newer"})
    assert c.get("/api/messages/threads", headers=rec).json()[0]["user_id"] == b_id

    assert c.post(f"/api/messages/pin/{a_id}", headers=rec).json() == {"pinned": True}
    top = c.get("/api/messages/threads", headers=rec).json()[0]
    assert top["user_id"] == a_id and top["pinned"] is True
    assert c.get(f"/api/messages/with/{a_id}", headers=rec).json()["pinned"] is True

    c.delete(f"/api/messages/pin/{a_id}", headers=rec)
    assert c.get("/api/messages/threads", headers=rec).json()[0]["user_id"] == b_id
