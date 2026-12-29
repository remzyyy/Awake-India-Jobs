from datetime import datetime, timedelta
from typing import List, Optional
from urllib.parse import quote

import re
import secrets
import time

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core import SessionLocal, current_user, get_db, require_role, settings
from app.insights import now_ist
from app.models import Application, CandidateProfile, Interview, User
from app.services import notify, set_status

router = APIRouter(prefix="/api", tags=["interviews"])
rec = require_role("recruiter")
cand = require_role("candidate")
ACTIVE = ("proposed", "reschedule_requested", "confirmed")


def _parse(s: str) -> datetime:
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        raise HTTPException(422, "Use a valid date and time")
    return dt.replace(tzinfo=None, second=0, microsecond=0)


def _utc(dt: datetime) -> datetime:
    return dt - timedelta(hours=5, minutes=30)


JOIN_EARLY = timedelta(minutes=15)  # the room opens 15 minutes before the interview
JOIN_LATE = timedelta(minutes=60)  # and stays open for an hour after the planned end


def join_window(iv: Interview):
    if not iv.scheduled_at:
        return None, None
    return iv.scheduled_at - JOIN_EARLY, iv.scheduled_at + timedelta(minutes=iv.duration_min) + JOIN_LATE


def join_url(iv: Interview) -> str:
    return f"{settings.PUBLIC_URL.rstrip('/')}/interviews/{iv.id}/room"


def iv_out(iv: Interview) -> dict:
    a = iv.application
    d = {"id": iv.id, "application_id": a.id, "job": {"id": a.job.id, "title": a.job.title}, "company": a.job.company.name, "status": iv.status,
         "slots": iv.slots, "scheduled_at": iv.scheduled_at.isoformat() if iv.scheduled_at else None, "duration_min": iv.duration_min, "mode": iv.mode,
         "location": iv.location, "notes": iv.notes, "candidate_message": iv.candidate_message, "candidate": a.candidate.name if not (a.job.company.blind_mode and a.status in ("Applied", "Viewed")) else f"Candidate #{a.id}"}
    if iv.mode == "Portal":
        opens, closes = join_window(iv)
        d.update({"portal_room": True, "room_url": join_url(iv), "opens_at": opens.isoformat() if opens else None, "closes_at": closes.isoformat() if closes else None,
                  "can_join": bool(iv.status == "confirmed" and opens and opens <= now_ist() <= closes)})
    if iv.scheduled_at:
        s, e = _utc(iv.scheduled_at), _utc(iv.scheduled_at) + timedelta(minutes=iv.duration_min)
        d["google_calendar_url"] = ("https://calendar.google.com/calendar/render?action=TEMPLATE&text=" + quote(f"Interview: {a.job.title} at {a.job.company.name}")
                                    + f"&dates={s:%Y%m%dT%H%M%SZ}/{e:%Y%m%dT%H%M%SZ}&details=" + quote(f"{iv.mode} interview. {iv.notes}") + "&location=" + quote(iv.location))
    return d


def _owned(db: Session, user: User, iid: int) -> Interview:
    iv = db.get(Interview, iid)
    if not iv:
        raise HTTPException(404, "Interview not found")
    a = iv.application
    if user.id not in (a.candidate_id, a.job.company.owner_id):
        raise HTTPException(404, "Interview not found")
    return iv


class ScheduleIn(BaseModel):
    slots: List[str] = Field(min_length=1, max_length=5)
    duration_min: int = Field(default=30, ge=15, le=240)
    mode: str = Field(default="Video", pattern="^(Video|Portal|Phone|Onsite)$")
    location: str = Field(default="", max_length=300)
    notes: str = Field(default="", max_length=1000)


@router.post("/recruiter/applications/{app_id}/interview")
def schedule(app_id: int, body: ScheduleIn, user: User = Depends(rec), db: Session = Depends(get_db)):
    a = db.get(Application, app_id)
    if not a or a.job.company.owner_id != user.id:
        raise HTTPException(404, "Application not found")
    if a.status in ("Rejected", "Offer"):
        raise HTTPException(400, f"Cannot schedule an interview for an application in '{a.status}'")
    now = now_ist()
    slots = sorted({_parse(s) for s in body.slots})
    if any(s <= now for s in slots):
        raise HTTPException(422, "Interview times must be in the future (India time)")
    if any(s > now + timedelta(days=90) for s in slots):
        raise HTTPException(422, "Pick times within the next 90 days")
    iv = db.query(Interview).filter(Interview.application_id == a.id, Interview.status.in_(ACTIVE)).first()
    if not iv:
        iv = Interview(application_id=a.id)
        db.add(iv)
    iv.slots, iv.duration_min, iv.mode, iv.location, iv.notes = [s.isoformat() for s in slots], body.duration_min, body.mode, body.location, body.notes
    if body.mode == "Portal":
        db.flush()
        iv.room = iv.room or secrets.token_urlsafe(14).replace("-", "x").replace("_", "y")  # unguessable room name
        iv.location = join_url(iv)  # shown in the calendar invite and the reminders
    iv.status, iv.scheduled_at, iv.candidate_message, iv.reminded_24h, iv.reminded_1h = "proposed", None, "", False, False
    if a.status != "Interview":
        set_status(db, a, "Interview", user)
    nice = ", ".join(s.strftime("%d %b %I:%M %p") for s in slots)
    notify(db, a.candidate_id, f"Interview invitation: {a.job.title}", f"{a.job.company.name} proposed: {nice} (IST). Open Interviews to confirm a time.", "/interviews", "interview", email=True)
    db.commit()
    return iv_out(iv)


@router.get("/recruiter/interviews")
def recruiter_interviews(user: User = Depends(rec), db: Session = Depends(get_db)):
    rows = (db.query(Interview).join(Application, Application.id == Interview.application_id)
            .filter(Interview.status != "cancelled").order_by(Interview.id.desc()).all())
    return [iv_out(iv) for iv in rows if iv.application.job.company.owner_id == user.id]


@router.get("/interviews")
def my_interviews(user: User = Depends(cand), db: Session = Depends(get_db)):
    rows = (db.query(Interview).join(Application, Application.id == Interview.application_id)
            .filter(Application.candidate_id == user.id).order_by(Interview.id.desc()).all())
    return [iv_out(iv) for iv in rows]


class ConfirmIn(BaseModel):
    slot: str


@router.post("/interviews/{iid}/confirm")
def confirm(iid: int, body: ConfirmIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    iv = _owned(db, user, iid)
    if iv.application.candidate_id != user.id or iv.status not in ("proposed", "reschedule_requested"):
        raise HTTPException(400, "This interview cannot be confirmed now")
    chosen = _parse(body.slot)
    if chosen.isoformat() not in iv.slots:
        raise HTTPException(400, "Pick one of the proposed times")
    if chosen <= now_ist():
        raise HTTPException(400, "That time has already passed")
    iv.scheduled_at, iv.status = chosen, "confirmed"
    a = iv.application
    from app.routers.placements import track
    track(db, a, iv)
    notify(db, a.job.company.owner_id, f"Interview confirmed: {user.name}", f"{a.job.title} on {chosen:%d %b, %I:%M %p} IST", f"/recruiter/jobs/{a.job_id}/pipeline", "interview", email=True)
    notify(db, user.id, f"Interview confirmed: {a.job.title}", f"{chosen:%d %b %Y, %I:%M %p} IST with {a.job.company.name}. We will remind you 24 hours and 1 hour before.", "/interviews", "interview")
    db.commit()
    return iv_out(iv)


class RescheduleIn(BaseModel):
    message: str = Field(default="", max_length=500)


@router.post("/interviews/{iid}/reschedule")
def reschedule(iid: int, body: RescheduleIn, user: User = Depends(cand), db: Session = Depends(get_db)):
    iv = _owned(db, user, iid)
    if iv.application.candidate_id != user.id or iv.status not in ACTIVE:
        raise HTTPException(400, "This interview cannot be rescheduled now")
    iv.status, iv.candidate_message, iv.scheduled_at = "reschedule_requested", body.message.strip(), None
    iv.reminded_24h = iv.reminded_1h = False
    a = iv.application
    notify(db, a.job.company.owner_id, f"Reschedule requested: {user.name}", body.message or "The candidate asked for different times.", f"/recruiter/jobs/{a.job_id}/pipeline", "interview", email=True)
    db.commit()
    return iv_out(iv)


@router.post("/interviews/{iid}/cancel")
def cancel(iid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    iv = _owned(db, user, iid)
    if iv.status not in ACTIVE:
        raise HTTPException(400, "Already closed")
    iv.status = "cancelled"
    a = iv.application
    other = a.job.company.owner_id if user.id == a.candidate_id else a.candidate_id
    notify(db, other, f"Interview cancelled: {a.job.title}", f"{user.name} cancelled the interview.", "/interviews" if other == a.candidate_id else f"/recruiter/jobs/{a.job_id}/pipeline", "interview", email=True)
    db.commit()
    return iv_out(iv)


@router.post("/recruiter/interviews/{iid}/complete")
def complete(iid: int, user: User = Depends(rec), db: Session = Depends(get_db)):
    iv = _owned(db, user, iid)
    iv.status = "completed"
    from app.routers.placements import track
    track(db, iv.application, iv)
    db.commit()
    return iv_out(iv)


@router.get("/interviews/{iid}/room")
def room(iid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Everything the page needs to open the video room. Only the candidate and the recruiter of this interview, only when it is confirmed, only around the interview time."""
    iv = _owned(db, user, iid)
    if iv.mode != "Portal" or not iv.room:
        raise HTTPException(400, "This interview is not held in the portal video room")
    if iv.status != "confirmed" or not iv.scheduled_at:
        raise HTTPException(400, "The room opens after the candidate confirms a time")
    opens, closes = join_window(iv)
    now = now_ist()
    if now < opens:
        raise HTTPException(423, f"The room opens at {opens:%d %b, %I:%M %p} IST (15 minutes before the interview)")
    if now > closes:
        raise HTTPException(410, "This interview time has passed and the room is closed")
    a = iv.application
    is_mod = user.id == a.job.company.owner_id
    name = "awake-" + re.sub(r"[^A-Za-z0-9]", "", iv.room)
    token = None
    if settings.JITSI_APP_ID and settings.JITSI_APP_SECRET:
        token = jwt.encode({"aud": "jitsi", "iss": settings.JITSI_APP_ID, "sub": settings.JITSI_DOMAIN, "room": name, "exp": int(time.time()) + 4 * 3600,
                            "context": {"user": {"name": user.name, "email": user.email, "moderator": is_mod}}}, settings.JITSI_APP_SECRET, algorithm="HS256")
    return {"domain": settings.JITSI_DOMAIN, "room": name, "jwt": token, "moderator": is_mod, "display_name": user.name,
            "subject": f"Interview: {a.job.title} at {a.job.company.name}", "closes_at": closes.isoformat(),
            "demo_server": settings.JITSI_DOMAIN == "meet.jit.si" and not token}


@router.get("/interviews/{iid}/ics")
def ics(iid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    iv = _owned(db, user, iid)
    if not iv.scheduled_at:
        raise HTTPException(400, "No confirmed time yet")
    a = iv.application
    s, e = _utc(iv.scheduled_at), _utc(iv.scheduled_at) + timedelta(minutes=iv.duration_min)
    esc = lambda x: (x or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")  # noqa: E731
    body = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Awake India Jobs//Interviews//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "BEGIN:VEVENT",
        f"UID:interview-{iv.id}@awakeindiatech", f"DTSTAMP:{datetime.utcnow():%Y%m%dT%H%M%SZ}", f"DTSTART:{s:%Y%m%dT%H%M%SZ}", f"DTEND:{e:%Y%m%dT%H%M%SZ}",
        f"SUMMARY:{esc('Interview: ' + a.job.title + ' at ' + a.job.company.name)}", f"DESCRIPTION:{esc(iv.mode + ' interview. ' + iv.notes)}", f"LOCATION:{esc(iv.location)}",
        "BEGIN:VALARM", "TRIGGER:-PT1H", "ACTION:DISPLAY", "DESCRIPTION:Interview in 1 hour", "END:VALARM", "END:VEVENT", "END:VCALENDAR", ""])
    return Response(body, media_type="text/calendar", headers={"Content-Disposition": f'attachment; filename="interview-{iv.id}.ics"'})


# ---------------------------------------------------------------- reminders
def run_reminders(db: Session) -> int:
    """Send a reminder 24 hours and 1 hour before every confirmed interview (once each)."""
    now, sent = now_ist(), 0
    for iv in db.query(Interview).filter(Interview.status == "confirmed", Interview.scheduled_at.isnot(None)).all():
        left = iv.scheduled_at - now
        if left <= timedelta(0):
            continue
        for flag, limit, label in (("reminded_1h", timedelta(hours=1), "in 1 hour"), ("reminded_24h", timedelta(hours=24), "tomorrow")):
            if left <= limit and not getattr(iv, flag):
                setattr(iv, flag, True)
                a = iv.application
                txt = f"{a.job.title} at {a.job.company.name}: {iv.scheduled_at:%d %b, %I:%M %p} IST ({iv.mode}). {iv.location}"
                notify(db, a.candidate_id, f"Interview reminder ({label})", txt, "/interviews", "interview", email=True)
                notify(db, a.job.company.owner_id, f"Interview reminder ({label})", f"{a.candidate.name}: {txt}", f"/recruiter/jobs/{a.job_id}/pipeline", "interview")
                sent += 1
                if flag == "reminded_1h":
                    iv.reminded_24h = True  # no 24h reminder after the 1h one
                break
    db.commit()
    return sent


async def reminder_loop():
    import asyncio

    while True:
        try:
            def work():
                with SessionLocal() as s:
                    run_reminders(s)

            await asyncio.to_thread(work)
        except Exception:
            pass
        await asyncio.sleep(60)
