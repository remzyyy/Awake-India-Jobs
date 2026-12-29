import os
import uuid
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app import ai
from app.core import current_user, get_db, optional_user, require_role, settings
from app.models import Application, CandidateProfile, Company, ConversationPin, Job, JobAlert, Message, Notification, User
from app.routers.jobs import apply_filters, public_jobs, run_search
from app.services import job_dict, notify, send_email, whatsapp_update

router = APIRouter(prefix="/api", tags=["social"])


# ---------- notifications ----------
@router.get("/notifications")
def notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.id.desc()).limit(50).all()
    unread = db.query(Notification).filter(Notification.user_id == user.id, Notification.read == False).count()  # noqa: E712
    messages_unread = db.query(Message).filter(Message.recipient_id == user.id, Message.read == False).count()  # noqa: E712
    return {"unread": unread, "messages_unread": messages_unread,
            "items": [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "link": n.link, "read": n.read, "at": n.created_at} for n in rows]}


@router.post("/notifications/read")
def mark_read(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == user.id).update({"read": True})
    db.commit()
    return {"ok": True}


# ---------- job alerts ----------
class AlertIn(BaseModel):
    keywords: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=100)
    work_mode: str = Field(default="", pattern="^(|Onsite|Remote|Hybrid)$")
    min_salary: Optional[float] = Field(default=None, ge=0)
    frequency: str = Field(default="instant", pattern="^(instant|daily|weekly)$")


def alert_out(a: JobAlert):
    return {"id": a.id, "keywords": a.keywords, "location": a.location, "work_mode": a.work_mode, "min_salary": a.min_salary, "frequency": a.frequency, "active": a.active}


@router.get("/alerts")
def list_alerts(user: User = Depends(require_role("candidate")), db: Session = Depends(get_db)):
    return [alert_out(a) for a in db.query(JobAlert).filter(JobAlert.user_id == user.id).all()]


@router.post("/alerts")
def create_alert(body: AlertIn, user: User = Depends(require_role("candidate")), db: Session = Depends(get_db)):
    if db.query(JobAlert).filter(JobAlert.user_id == user.id).count() >= 10:
        raise HTTPException(400, "You can have at most 10 job alerts")
    a = JobAlert(user_id=user.id, **body.model_dump())
    db.add(a)
    db.commit()
    return alert_out(a)


@router.delete("/alerts/{aid}")
def delete_alert(aid: int, user: User = Depends(require_role("candidate")), db: Session = Depends(get_db)):
    a = db.get(JobAlert, aid)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Alert not found")
    db.delete(a)
    db.commit()
    return {"ok": True}


# ---------- messaging ----------
class MessageIn(BaseModel):
    recipient_id: int
    body: str = Field(min_length=1, max_length=3000)
    job_id: Optional[int] = None


def _can_message(db: Session, sender: User, rec: User) -> bool:
    """Recruiters can message candidates; candidates can reply only where a conversation exists
    or after applying to one of the recruiter's jobs. Admins are never message targets."""
    if sender.role == "recruiter" and rec.role == "candidate":
        prof = db.query(CandidateProfile).filter(CandidateProfile.user_id == rec.id).first()
        if prof and prof.allow_messages is False:  # privacy: only people who applied to this recruiter can be messaged
            return db.query(Application).join(Job).filter(Application.candidate_id == rec.id, Job.company.has(owner_id=sender.id)).count() > 0
        return True
    if sender.role == "candidate" and rec.role == "recruiter":
        if db.query(Message).filter(Message.sender_id == rec.id, Message.recipient_id == sender.id).first():
            return True
        return db.query(Application).join(Job).filter(Application.candidate_id == sender.id, Job.company.has(owner_id=rec.id)).count() > 0
    return False


def _recipient(db: Session, user: User, recipient_id: int) -> User:
    rec = db.get(User, recipient_id)
    if not rec or rec.id == user.id or not _can_message(db, user, rec):
        raise HTTPException(403, "You cannot message this user")
    return rec


def _deliver(db: Session, user: User, rec: User, text: str, job_id: Optional[int], file: Optional[dict] = None) -> Message:
    m = Message(sender_id=user.id, recipient_id=rec.id, body=text, job_id=job_id, **(file or {}))
    db.add(m)
    link = f"/messages?with={user.id}"
    preview = text or f"Sent a file: {file['attachment_name']}"
    notify(db, rec.id, f"New message from {user.name}", preview[:120], link, "message")
    _email_message_alert(db, user, rec, preview, job_id, link)
    db.commit()
    return m


@router.post("/messages")
def send_message(body: MessageIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rec = _recipient(db, user, body.recipient_id)
    text = body.body.strip()
    # a double click can send the same request twice: ignore an identical message sent in the last few seconds
    dup = (db.query(Message).filter(Message.sender_id == user.id, Message.recipient_id == rec.id, Message.body == text,
                                    Message.created_at >= datetime.utcnow() - timedelta(seconds=5)).order_by(Message.id.desc()).first())
    if dup:
        return {"id": dup.id}
    return {"id": _deliver(db, user, rec, text, body.job_id).id}


ATTACH_TYPES = {"pdf", "doc", "docx", "txt", "jpg", "jpeg", "png", "webp"}
ATTACH_DIR = os.path.join(settings.UPLOAD_DIR, "messages")


@router.post("/messages/file")
async def send_file(recipient_id: int = Form(...), body: str = Form(default="", max_length=3000), job_id: Optional[int] = Form(default=None),
                    file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Send one file (PDF, Word, text or image, up to MAX_UPLOAD_MB), with an optional note."""
    rec = _recipient(db, user, recipient_id)
    name = os.path.basename(file.filename or "").strip()[:200] or "file"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ATTACH_TYPES:
        raise HTTPException(400, "You can send PDF, Word, text or image files (JPG, PNG, WEBP)")
    data = await file.read(settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(400, f"File is too large (max {settings.MAX_UPLOAD_MB} MB)")
    if not data:
        raise HTTPException(400, "This file is empty")
    os.makedirs(ATTACH_DIR, exist_ok=True)
    path = os.path.join(ATTACH_DIR, f"{uuid.uuid4().hex}.{ext}")
    with open(path, "wb") as fh:
        fh.write(data)
    m = _deliver(db, user, rec, body.strip(), job_id, {"attachment_path": path, "attachment_name": name, "attachment_size": len(data)})
    return {"id": m.id}


@router.get("/messages/{mid}/file")
def message_file(mid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.get(Message, mid)
    if not m or user.id not in (m.sender_id, m.recipient_id) or not m.attachment_path or not os.path.exists(m.attachment_path):
        raise HTTPException(404, "File not found")
    # always a download, never rendered as a page by the browser
    return FileResponse(m.attachment_path, filename=m.attachment_name, headers={"X-Content-Type-Options": "nosniff"})


@router.post("/messages/pin/{other_id}")
def pin_conversation(other_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.query(ConversationPin).filter(ConversationPin.user_id == user.id, ConversationPin.other_id == other_id).first():
        db.add(ConversationPin(user_id=user.id, other_id=other_id))
        db.commit()
    return {"pinned": True}


@router.delete("/messages/pin/{other_id}")
def unpin_conversation(other_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.query(ConversationPin).filter(ConversationPin.user_id == user.id, ConversationPin.other_id == other_id).delete()
    db.commit()
    return {"pinned": False}


def _msg_out(m: Message, me: int) -> dict:
    d = {"id": m.id, "mine": m.sender_id == me, "body": m.body, "at": m.created_at}
    if m.attachment_path:
        d["file"] = {"name": m.attachment_name, "size": m.attachment_size}
    return d


def _email_message_alert(db: Session, sender: User, rec: User, text: str, job_id: Optional[int], link: str):
    """Email the recipient the full message, who sent it, and a link that opens the conversation."""
    who = sender.name
    company = db.query(Company).filter(Company.owner_id == sender.id).first() if sender.role == "recruiter" else None
    if company:
        who = f"{sender.name} ({company.name})"
    job = db.get(Job, job_id) if job_id else None
    lines = [f"Hi {rec.name},", "", f"{who} sent you a message on Awake India Jobs"
             + (f" about the job \"{job.title}\"." if job else "."), "", "-" * 40, text, "-" * 40, "",
             f"Reply here: {settings.PUBLIC_URL.rstrip('/')}{link}", "",
             "You got this email because someone messaged you on Awake India Jobs."]
    send_email(db, rec.email, f"New message from {who}", "\n".join(lines))
    whatsapp_update(db, rec, "", "", link, "message")


@router.get("/messages/threads")
def threads(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Message).filter(or_(Message.sender_id == user.id, Message.recipient_id == user.id)).order_by(Message.id.desc()).all()
    pinned = {r[0] for r in db.query(ConversationPin.other_id).filter(ConversationPin.user_id == user.id)}
    seen, out = set(), []
    for m in rows:
        other = m.recipient_id if m.sender_id == user.id else m.sender_id
        if other in seen:
            continue
        seen.add(other)
        o = db.get(User, other)
        unread = sum(1 for x in rows if x.sender_id == other and x.recipient_id == user.id and not x.read)
        job, _ = _job_context(db, user, o, rows)
        out.append({"user_id": other, **_party(db, o), "job_title": job.title if job else None,
                    "last": (m.body or (f"📎 {m.attachment_name}" if m.attachment_name else ""))[:80],
                    "mine": m.sender_id == user.id, "at": m.created_at, "unread": unread, "pinned": other in pinned})
    out.sort(key=lambda t: not t["pinned"])  # stable: pinned chats first, each group still newest first
    return out


def _job_context(db: Session, me: User, other: Optional[User], rows) -> tuple:
    """The job a chat is about: the latest message that names a job, else the candidate's latest application to the recruiter's company."""
    if not other:
        return None, None
    pair = {me.id, other.id}
    jid = next((m.job_id for m in rows if m.job_id and {m.sender_id, m.recipient_id} == pair), None)
    cand, rec = (me, other) if me.role == "candidate" else (other, me) if other.role == "candidate" else (None, None)
    company = db.query(Company).filter(Company.owner_id == rec.id).first() if rec and rec.role == "recruiter" else None
    app = None
    if cand:
        q = db.query(Application).filter(Application.candidate_id == cand.id)
        if jid:
            app = q.filter(Application.job_id == jid).first()
        elif company:
            app = q.join(Job, Job.id == Application.job_id).filter(Job.company_id == company.id).order_by(Application.id.desc()).first()
            jid = app.job_id if app else None
    job = db.get(Job, jid) if jid else None
    return job, app


def _party(db: Session, o: Optional[User]) -> dict:
    """Who is on the other side of a chat: name, role, photo and (for recruiters) their company."""
    from app.services import photo_url
    if not o:
        return {"name": "Deleted user", "role": "", "company": None, "photo_url": None}
    company = db.query(Company).filter(Company.owner_id == o.id).first() if o.role == "recruiter" else None
    return {"name": o.name or o.email, "role": o.role, "company": company.name if company else None,
            "photo_url": photo_url(o.profile) if o.role == "candidate" and not getattr(o.profile, "hide_photo", False) else None}


@router.get("/messages/with/{other_id}")
def conversation(other_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = (db.query(Message).filter(or_((Message.sender_id == user.id) & (Message.recipient_id == other_id),
                                         (Message.sender_id == other_id) & (Message.recipient_id == user.id))).order_by(Message.id).all())
    for m in rows:
        if m.recipient_id == user.id and not m.read:
            m.read = True
    # opening the chat also clears the "new message" bell notifications
    db.query(Notification).filter(Notification.user_id == user.id, Notification.kind == "message",
                                  Notification.link == f"/messages?with={other_id}",
                                  Notification.read == False).update({"read": True}, synchronize_session=False)  # noqa: E712
    db.commit()
    o = db.get(User, other_id)
    job, app = _job_context(db, user, o, list(reversed(rows)))
    return {"user": {"id": other_id, **_party(db, o)},
            "job": job_dict(job) if job else None,
            "application": {"status": app.status, "applied_at": app.created_at} if app else None,
            "pinned": db.query(ConversationPin).filter(ConversationPin.user_id == user.id, ConversationPin.other_id == other_id).first() is not None,
            "messages": [_msg_out(m, user.id) for m in rows]}


# ---------- assistant ("Ask AI") ----------
class ChatTurn(BaseModel):
    role: str = Field(pattern="^(user|bot)$")
    text: str = Field(max_length=600)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)
    context: dict = Field(default_factory=dict)


@router.post("/ai/chat")
def chat(body: ChatIn, user=Depends(optional_user), db: Session = Depends(get_db)):
    """Conversational assistant: jobs, companies, salaries, your profile, how-to help and career advice (English, Hindi, Hinglish).
    The client sends the recent history and the context it got last time, so follow-ups like "in Pune" work. No free-form SQL is ever run."""
    from app.assistant import answer

    ctx = body.context if isinstance(body.context, dict) else {}
    f = ctx.get("filters")
    ctx = {"filters": f if isinstance(f, dict) else None, "page": int(ctx.get("page", 1)) if str(ctx.get("page", 1)).isdigit() else 1, "hi": bool(ctx.get("hi"))}
    if ctx["filters"] is None:
        ctx.pop("filters")
    return answer(db, user, body.message, [t.model_dump() for t in body.history], ctx)