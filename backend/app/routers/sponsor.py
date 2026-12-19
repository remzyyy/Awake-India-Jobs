"""Sponsored jobs. Billing is a demo: an invoice is recorded, no money moves and no card or UPI details are collected."""
import re
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core import get_db, require_role
from app.insights import slow_company_ids
from app.models import Company, Job, User
from app.routers.recruiter import my_company, my_job
from app.services import audit, is_sponsored, job_dict, notify

router = APIRouter(prefix="/api/recruiter", tags=["sponsor"])
rec = require_role("recruiter")

PLANS = {
    "basic": {"name": "Basic", "daily": 225, "features": ["Shown with a Sponsored label", "Ranked above unsponsored jobs of the same age"]},
    "standard": {"name": "Standard", "daily": 333, "features": ["Everything in Basic", "Higher placement than Basic", "Shown to more matching candidates"]},
    "premium": {"name": "Premium", "daily": 666, "features": ["Everything in Standard", "Top placement in search", "Invite matched candidates", "Urgently needed label", "Job branding"]},
}
DURATIONS = [None, 7, 14, 30]  # None = runs until you stop it
STATES = ["Andhra Pradesh", "Assam", "Bihar", "Chandigarh", "Chhattisgarh", "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand",
          "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Odisha", "Punjab", "Rajasthan", "Tamil Nadu", "Telangana", "Uttar Pradesh", "Uttarakhand", "West Bengal"]
GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]$")


def budget(plan: str, days: Optional[int]) -> dict:
    d = PLANS[plan]["daily"]
    return {"daily": d, "label": f"₹{d * 7:,} per week" if days is None else f"₹{d * days:,} total", "amount": d * 7 if days is None else d * days, "period": "week" if days is None else "total"}


@router.get("/sponsor/plans")
def plans(user: User = Depends(rec)):
    return {"plans": [{"id": k, **v} for k, v in PLANS.items()], "durations": [{"days": d, "label": "Runs continuously" if d is None else f"{d} days"} for d in DURATIONS],
            "states": STATES, "demo": True,
            "note": "Demo billing: we record an invoice. No card or UPI details are collected and no money is charged."}


class BillingIn(BaseModel):
    address1: str = Field(min_length=3, max_length=200)
    address2: str = Field(default="", max_length=200)
    zip: str = Field(pattern=r"^\d{6}$")
    city: str = Field(min_length=2, max_length=80)
    state: str
    not_registered: bool = False  # not GST registered
    gstin: str = Field(default="", max_length=15)
    deduct_tds: bool = False


@router.get("/billing")
def get_billing(user: User = Depends(rec), db: Session = Depends(get_db)):
    return my_company(db, user).billing or None


@router.put("/billing")
def put_billing(body: BillingIn, user: User = Depends(rec), db: Session = Depends(get_db)):
    if body.state not in STATES:
        raise HTTPException(422, "Choose a state")
    g = body.gstin.strip().upper()
    if not body.not_registered and not GSTIN_RE.match(g):
        raise HTTPException(422, "Enter a valid 15-character GSTIN, or tick 'Not a registered person'")
    c = my_company(db, user)
    c.billing = {**body.model_dump(), "gstin": "" if body.not_registered else g}
    db.commit()
    return c.billing


class SponsorIn(BaseModel):
    plan: str = Field(pattern="^(basic|standard|premium)$")
    days: Optional[int] = None


@router.post("/jobs/{job_id}/sponsor")
def sponsor(job_id: int, body: SponsorIn, user: User = Depends(rec), db: Session = Depends(get_db)):
    j = my_job(db, user, job_id)
    if body.days not in DURATIONS:
        raise HTTPException(422, "Choose a plan duration")
    if j.status != "published":
        raise HTTPException(400, "Publish the job before sponsoring it")
    c = j.company
    if not c.billing:
        raise HTTPException(400, "Add your billing details first")
    j.sponsor_plan, j.sponsor_days, j.sponsor_started = body.plan, body.days, datetime.utcnow()
    j.sponsor_until = None if body.days is None else j.sponsor_started + timedelta(days=body.days)
    b = budget(body.plan, body.days)
    audit(db, user, "job.sponsor", "job", j.id, {"plan": body.plan, "days": body.days, "budget": b["amount"], "invoice": "demo"})
    notify(db, user.id, f"Sponsorship started: {j.title}", f"{PLANS[body.plan]['name']} plan, {b['label']}. An invoice will be sent to your billing address.", f"/recruiter/jobs", "info")
    db.commit()
    return {"job": job_dict(j), "plan": PLANS[body.plan]["name"], "budget": b, "slow_warning": c.id in slow_company_ids()}


@router.post("/jobs/{job_id}/sponsor/stop")
def stop_sponsor(job_id: int, user: User = Depends(rec), db: Session = Depends(get_db)):
    j = my_job(db, user, job_id)
    j.sponsor_plan = j.sponsor_until = j.sponsor_days = j.sponsor_started = None
    db.commit()
    return {"sponsored": is_sponsored(j)}
