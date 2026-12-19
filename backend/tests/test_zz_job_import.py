"""Jobs copied from company careers pages: import, India filter, categories, apply on company site, admin sources."""
import uuid

from app import job_import
from app.job_categories import categorize
from app.job_import import html_to_text, in_india, parse_board_url
from tests.test_z_features import c, login, new_candidate  # noqa: F401  (c is the shared client fixture)


CO = "Testco" + uuid.uuid4().hex[:6]


def _fake_board(rows):
    def fetch(handle, company):
        return [{**r, "description": html_to_text(r["description"])} for r in rows]  # real fetchers convert the HTML
    return fetch


def _row(i, title, location="Bengaluru, India", **kw):
    return {"id": f"x{i}", "title": title, "company": kw.pop("company", CO), "location": location,
            "description": kw.pop("description", f"<p>We need a <strong>{title}</strong>.</p><ul><li>Python and SQL</li><li>2+ years</li></ul>"),
            "url": f"https://jobs.example.com/{i}", "department": "", "posted": None, "job_type": "", "country": "", **kw}


def test_helpers():
    assert in_india("Hybrid in Bangalore, India") and in_india("Pune, Maharashtra") and in_india("Remote - India")
    assert not in_india("Remote, United States") and not in_india("Remote") and not in_india("Berlin, Germany")
    assert in_india("", "IN")
    assert parse_board_url("https://jobs.lever.co/paytm") == ("lever", "paytm")
    assert parse_board_url("boards.greenhouse.io/stripe") == ("greenhouse", "stripe")
    assert parse_board_url("https://job-boards.greenhouse.io/groww/jobs/123") == ("greenhouse", "groww")
    assert parse_board_url("https://jobs.ashbyhq.com/atlan") == ("ashby", "atlan")
    assert parse_board_url("ashby:atlan") == ("ashby", "atlan")
    assert parse_board_url("adzuna-company: Infosys") == ("adzuna", "company:Infosys")
    assert parse_board_url("https://example.com/careers") is None
    t = html_to_text("&lt;h3&gt;About&lt;/h3&gt;&lt;ul&gt;&lt;li&gt;Sell&lt;/li&gt;&lt;/ul&gt;")
    assert "**About**" in t and "- Sell" in t
    assert categorize("Field Sales Executive") == "Sales & Business Development"
    assert categorize("Digital Marketing Manager") == "Marketing & Content"
    assert categorize("Senior Software Engineer") == "Engineering & IT"
    assert categorize("Customer Support Associate") == "Customer Support"
    assert categorize("Accountant") == "Finance & Accounts"
    assert categorize("Something", "Human Resources") == "HR & Recruiting"


def test_import_apply_and_admin(c, monkeypatch):
    rows = [_row(1, "Field Sales Executive"), _row(2, "Backend Developer", "Remote - India"),
            _row(3, "Marketing Lead", "London, United Kingdom"), _row(4, "Customer Support Associate", "Noida")]
    monkeypatch.setitem(job_import.FETCHERS, "lever", _fake_board(rows))
    a = login(c, "admin@awake.in", "Admin@12345")
    handle = "testco" + uuid.uuid4().hex[:6]
    r = c.post("/api/admin/job-sources", json={"board": f"https://jobs.lever.co/{handle}", "company_name": CO}, headers=a)
    assert r.status_code == 200, r.text
    src = r.json()
    assert src["kind"] == "lever" and src["handle"] == handle
    assert src["result"]["added"] == 3 and src["live_jobs"] == 3  # London is not in India
    assert c.post("/api/admin/job-sources", json={"board": f"lever:{handle}"}, headers=a).status_code == 409
    assert c.post("/api/admin/job-sources", json={"board": "https://example.com/jobs"}, headers=a).status_code == 400

    found = c.get("/api/jobs", params={"q": CO}).json()
    assert found["total"] == 3
    sales = next(j for j in found["items"] if j["title"] == "Field Sales Executive")
    assert sales["easy_apply"] is False and sales["apply_url"] == "https://jobs.example.com/1" and sales["source"] == "lever"
    assert sales["category"] == "Sales & Business Development"
    remote = next(j for j in found["items"] if j["title"] == "Backend Developer")
    assert remote["work_mode"] == "Remote" and remote["category"] == "Engineering & IT"
    detail = c.get(f"/api/jobs/{sales['id']}").json()
    assert "**Field Sales Executive**" in detail["description"] and "- Python and SQL" in detail["description"]

    by_cat = c.get("/api/jobs", params={"q": CO, "category": "Customer Support"}).json()
    assert [j["title"] for j in by_cat["items"]] == ["Customer Support Associate"]
    cats = {x["name"]: x["count"] for x in c.get("/api/jobs/categories").json()}
    assert cats["Sales & Business Development"] >= 1 and "Other" in cats

    # candidates apply on the company's site, not through the portal

    cand = new_candidate(c, f"imp{uuid.uuid4().hex[:8]}@example.com")
    r = c.post(f"/api/jobs/{sales['id']}/apply", json={}, headers=cand)
    assert r.status_code == 400 and "careers page" in r.json()["detail"]

    # the company removes a job -> it closes here on the next refresh
    monkeypatch.setitem(job_import.FETCHERS, "lever", _fake_board(rows[1:]))
    res = c.post(f"/api/admin/job-sources/{src['id']}/run", headers=a).json()
    assert res["result"] == {"added": 0, "updated": 2, "closed": 1, "error": None}
    assert c.get(f"/api/jobs/{sales['id']}").status_code == 404

    # a failing board keeps its jobs and shows the error
    def boom(h, n):
        raise RuntimeError("board down")
    monkeypatch.setitem(job_import.FETCHERS, "lever", boom)
    res = c.post(f"/api/admin/job-sources/{src['id']}/run", headers=a).json()
    assert res["last_error"] == "board down" and res["live_jobs"] == 2

    lst = c.get("/api/admin/job-sources", headers=a).json()
    assert any(s["id"] == src["id"] for s in lst["items"]) and lst["imported_live"] >= 2

    # switching it off hides its jobs; deleting removes the source
    off = c.post(f"/api/admin/job-sources/{src['id']}/toggle", headers=a).json()
    assert off["active"] is False and off["live_jobs"] == 0
    assert c.get("/api/jobs", params={"q": CO}).json()["total"] == 0
    assert c.delete(f"/api/admin/job-sources/{src['id']}", headers=a).json() == {"ok": True}
    assert c.get("/api/admin/job-sources", headers=cand).status_code == 403


def test_platform_jobs_get_a_category(c):
    jobs = c.get("/api/jobs", params={"per_page": 50}).json()["items"]
    platform = [j for j in jobs if j["source"] == "platform"]
    assert platform and all(j["easy_apply"] for j in platform)
    assert all(j["category"] for j in platform)
