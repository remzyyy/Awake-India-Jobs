"""Adzuna lists the same job under several categories, and agencies repost it: only one copy goes live.
Also: a city searched by its old or new name finds both, and the home page numbers come from live jobs."""
import uuid

from app import job_import
from app.core import SessionLocal
from app.models import Job, JobSource
from tests.test_z_features import c  # noqa: F401
from tests.test_zz_job_import import _fake_board, _row

CO = "Agency" + uuid.uuid4().hex[:6]


def test_adzuna_duplicates_are_skipped(c, monkeypatch):
    rows = [_row("a1", "Sales Associate", "Pune, Maharashtra", company=CO),
            _row("a2", "SALES ASSOCIATE", "Pune, Maharashtra", company=CO),  # same job, new id: an agency repost
            _row("a3", "Store Manager", "Bengaluru, Karnataka", company=CO)]
    monkeypatch.setitem(job_import.FETCHERS, "adzuna", _fake_board(rows))
    with SessionLocal() as s:
        a = JobSource(kind="adzuna", handle="t-" + uuid.uuid4().hex[:6], company_name="")
        b = JobSource(kind="adzuna", handle="t-" + uuid.uuid4().hex[:6], company_name="")
        s.add_all([a, b])
        s.commit()
        assert job_import.run_source(s, a, notify_alerts=False)["added"] == 2
        assert job_import.run_source(s, b, notify_alerts=False)["added"] == 0  # second category feed: same jobs
        live = s.query(Job).join(Job.company).filter(Job.status == "published", Job.title.ilike("%associate%"),
                                                    Job.company.has(name=CO)).count()
        assert live == 1

    # "Bangalore" finds the job posted as "Bengaluru"
    found = c.get("/api/jobs", params={"q": "Store Manager", "location": "Bangalore"}).json()
    assert any(j["company"]["name"] == CO for j in found["items"])
    stats = c.get("/api/jobs/home-stats").json()
    assert stats["jobs"] > 0 and all(x["name"] != "Bengaluru" for x in stats["top_cities"])
    # agency feeds alone never make the "top companies hiring" list
    assert all(x["name"] != CO for x in stats["top_companies"])
