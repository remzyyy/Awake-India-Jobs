"""Help Center and support queries.

Flow: a user asks a question -> the support AI answers from the help articles (and the LLM, if configured) ->
if the user says it did not help, or the AI is not sure, or the question needs a person (payments, account changes, complaints),
the ticket goes to the Awake India Tech team (every admin is notified) -> an admin replies from Admin panel -> Support.
"""
import re
from datetime import datetime, timedelta
from email.utils import parseaddr
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import help_data
from app.ai import provider
from app.assistant import _hi
from app.core import current_user, get_db, require_role, settings
from app.models import SupportMessage, SupportTicket, User
from app.services import audit, notify, send_email

router = APIRouter(tags=["help & support"])
adm = require_role("admin")
DAILY_TICKET_LIMIT = 10
STATUSES = ("ai_answered", "open", "answered", "closed")

# ---------------------------------------------------------------------------------------------- article search
STOP = set(("the a an of in at for to is are am was be me my i you your with and or on about how what why when where which who can could would do does did not "
            "it this that there have has get got please help want need kya hai hain ka ki ke se mein me ko kaise kyu kyun nahi nhi ho raha rahi raha karna "
            "karu karun kar sakta sakti mera meri mere mujhe hum aap").split())
SYN = {"pwd": "password", "pass": "password", "otp": "code", "cv": "resume", "naukri": "job", "jobs": "job", "paisa": "payment", "paise": "payment",
       "refund": "refunds", "login": "sign", "signin": "sign", "log": "sign", "app": "website", "site": "website", "internship": "internships",
       "training": "training", "course": "training", "courses": "training", "interview": "interviews", "apply": "apply", "applied": "apply"}


def _words(text: str) -> list:
    out = []
    for w in re.findall(r"[a-z0-9]+", (text or "").lower()):
        w = SYN.get(w, w)
        if w not in STOP and len(w) > 1:
            if len(w) > 5:  # tiny stemmer: uploading/uploaded -> upload
                w = re.sub(r"(ing|ed)$", "", w)
            out.append(w.rstrip("s") if len(w) > 4 else w)
    return out


_INDEX = [(a, set(_words(a["title"])), set(_words(a["summary"])), set(_words(a["body"])), set(_words(help_data.topic_title(a["topic"]))))
          for a in help_data.ARTICLES]


def search_articles(q: str, topic: str = "", limit: int = 20, prefix: bool = False) -> list:
    """Score help articles for a query. prefix=True (the search box) also counts partial words: "det" finds "details"."""
    qw = set(_words(q))
    scored = []
    for a, title, summary, body, tname in _INDEX:
        if topic and a["topic"] != topic:
            continue
        if not qw:
            scored.append((0, a))
            continue
        s = 0.0
        for w in qw:
            for weight, words in ((3, title), (2, summary), (1, body), (2, tname)):
                if w in words:
                    s += weight
                elif prefix and len(w) >= 2 and any(x.startswith(w) for x in words):
                    s += weight * 0.5
        if s:
            scored.append((s / (len(qw) ** 0.5), a))
    scored.sort(key=lambda x: -x[0])
    return [dict(a, score=round(s, 2)) for s, a in scored[:limit]]


def kind_of(a: dict) -> str:
    if a["guide"]:
        return "Guide"
    if a["topic"] == "technical":
        return "Troubleshooting"
    if re.match(r"(how|creating|uploading|setting|changing|joining|posting|updating|closing|searching|finding|i forgot)\b", a["title"].lower()):
        return "How To"
    return "Overview"


def _plain(text: str) -> str:
    lines = [re.sub(r"\*+", "", ln).strip(" -•").strip() for ln in (text or "").splitlines()]
    out = []
    for ln in lines:
        if not ln or (ln.endswith(":") is False and len(ln) < 25 and not ln.endswith(".")):
            continue  # skip headings like "Create your account"
        out.append(ln if ln.endswith((".", "!", "?", ":")) else ln + ".")
    return " ".join(out)


_SUMMARY_CACHE: dict = {}


def search_summary(q: str, hits: list) -> str:
    """A short 'Top result summary' for the search page: LLM over the top articles if configured, else the best article in plain sentences."""
    if not hits:
        return ""
    key = (q.lower().strip(), tuple(h["slug"] for h in hits[:3]))
    if key in _SUMMARY_CACHE:
        return _SUMMARY_CACHE[key]
    text = ""
    if provider()[0]:
        from app.ai import _llm_json

        ctx = "\n\n".join(f"{h['title']}\n{h['body']}" for h in hits[:3])
        r = _llm_json("Summarise what these help articles say about the user's search, in 3 to 5 plain sentences (no lists, no markdown), "
                      "only from the articles. Return JSON {\"summary\": str}.", f"Search: {q}\n\nArticles:\n{ctx}")
        text = (r or {}).get("summary", "") if isinstance((r or {}).get("summary"), str) else ""
    if not text:
        best = hits[0]
        # whole sentences only, never ending on a question, about 2 to 4 lines long
        text = ""
        for sent in re.split(r"(?<=[.!?])\s+", _plain(best["body"])):
            if len(text) + len(sent) > 420 and text:
                break
            text += sent + " "
        text = text.strip()
        while text.endswith("?") and ". " in text:
            text = text[: text.rstrip("?").rfind(". ") + 1]
        text = text or best["summary"]
    if len(_SUMMARY_CACHE) > 500:
        _SUMMARY_CACHE.clear()
    _SUMMARY_CACHE[key] = text.strip()
    return _SUMMARY_CACHE[key]


def _card(a: dict) -> dict:
    return {"slug": a["slug"], "topic": a["topic"], "topic_title": help_data.topic_title(a["topic"]), "title": a["title"], "summary": a["summary"],
            "popular": a["popular"], "guide": a["guide"], "kind": kind_of(a)}


# ---------------------------------------------------------------------------------------------- the support AI
# questions a person has to handle, whatever the articles say
NEEDS_TEAM = [
    (r"refund|money (was )?(deducted|cut|debited)|paise (kat|cut)|payment (fail|stuck|issue|problem|deducted)|charged twice|double (charge|payment)", "Payment or refund"),
    (r"\b(talk|speak|chat|connect)\b.{0,20}\b(human|person|owner|team|admin|someone|real)|owner se|team se baat|insaan|human se", "Asked for a person"),
    (r"hack(ed)?|someone (else )?(logged|signed) in|account (stolen|compromised)|unauthori[sz]ed", "Account security"),
    (r"change (my )?(login |account )?email|email (change|badal)", "Account email change"),
    (r"complain|complaint|fraud|cheat(ed)?|scam(med)?|harass|abuse|threat|legal|police", "Complaint or safety"),
    (r"\b(fee|fees|batch|admission|enrol+|certificate|stipend|seat|placement)\b", "Training, fees or certificate"),
    (r"bug|crash|error \d{3}|not working|kaam nahi|(khul|open|load|chal) nahi|nahi (khul|chal)|blank page|stuck", "Technical problem"),
]


def _needs_team(text: str) -> Optional[str]:
    low = text.lower()
    return next((why for pat, why in NEEDS_TEAM if re.search(pat, low)), None)


def _llm_answer(question: str, arts: list, hi: bool) -> Optional[dict]:
    if not provider()[0]:
        return None
    from app.ai import _llm_json

    context = "\n\n".join(f"[{a['slug']}] {a['title']}\n{a['body']}" for a in arts[:4])
    system = ("You are the support assistant of Awake India Jobs (by Awake India Tech). Answer the user's question about the website or app "
              "ONLY from the help articles given. Reply in the user's language (English, Hindi or Hinglish), at most 8 short lines, using '- ' bullets. "
              "Never invent policies, prices, dates, phone numbers or links. If the articles do not answer the question, or it needs a person "
              "(payments, account changes, complaints, training fees, a bug), set confident to false. "
              'Return JSON: {"answer": str, "confident": bool, "articles": [slugs you used]}')
    r = _llm_json(system, f"Help articles:\n{context}\n\nUser question:\n{question}")
    if not r or not isinstance(r.get("answer"), str) or not r["answer"].strip():
        return None
    return {"answer": r["answer"].strip()[:2000], "confident": bool(r.get("confident")), "articles": [s for s in r.get("articles") or [] if isinstance(s, str)][:3]}


def ai_reply(question: str, topic: str = "") -> dict:
    """-> {body, articles: [slugs], escalate: bool, reason: str}"""
    hi = _hi(question)
    arts = search_articles(question, limit=4)
    if topic and not arts:
        arts = search_articles(question, topic, limit=4)
    best = arts[0] if arts and arts[0]["score"] >= 2.5 else None
    team = _needs_team(question)

    llm = _llm_answer(question, arts, hi) if arts else None
    if llm:
        slugs = llm["articles"] or [a["slug"] for a in arts[:2]]
        if llm["confident"] and not team:
            return {"body": llm["answer"], "articles": slugs, "escalate": False, "reason": ""}
        hand = ("\n\nMaine aapka sawaal **Awake India Tech team** ko bhej diya hai. Wo yahin jawab denge, aur aapko notification aur email milega."
                if hi else "\n\nI have also sent your question to the **Awake India Tech team**. They will reply here, and you will get a notification and an email.")
        return {"body": llm["answer"] + hand, "articles": slugs, "escalate": True, "reason": team or "AI was not sure"}

    if team:
        intro = (f"Ye sawaal (**{team}**) hamari team khud dekhegi, isliye maine ise **Awake India Tech team** ko bhej diya hai. Wo yahin jawab denge, aur aapko notification aur email milega."
                 if hi else f"This kind of question (**{team}**) needs a person, so I have sent it to the **Awake India Tech team**. They will reply here, and you will get a notification and an email.")
        if best:
            intro += ("\n\nTab tak ye article madad kar sakta hai:" if hi else "\n\nMeanwhile, this article may help:") + f"\n\n**{best['title']}**\n{best['body']}"
        return {"body": intro, "articles": [best["slug"]] if best else [], "escalate": True, "reason": team}

    if best:
        intro = "Ye jawab hamare Help Center se hai:" if hi else "Here is what our Help Center says:"
        tail = ("\n\nAgar isse problem solve nahi hui, to neeche **Team se baat karein** dabaiye." if hi
                else "\n\nIf this did not solve it, press **Talk to the team** below and a person will reply.")
        return {"body": f"{intro}\n\n**{best['title']}**\n{best['body']}{tail}", "articles": [a["slug"] for a in arts[:3]], "escalate": False, "reason": ""}

    body = ("Mujhe iska pakka jawab Help Center mein nahi mila, isliye maine aapka sawaal **Awake India Tech team** ko bhej diya hai. Wo yahin jawab denge."
            if hi else "I could not find a sure answer in the Help Center, so I have sent your question to the **Awake India Tech team**. They will reply here.")
    return {"body": body, "articles": [a["slug"] for a in arts[:2]], "escalate": True, "reason": "No matching help article"}


# ---------------------------------------------------------------------------------------------- serialisers
def _msg(m: SupportMessage, team_names: dict) -> dict:
    arts = [_card(a) for s in (m.articles or []) for a in help_data.ARTICLES if a["slug"] == s]
    who = {"user": "You", "ai": "Awake AI assistant", "team": team_names.get(m.author_id) or "Awake India Tech team"}[m.sender]
    return {"id": m.id, "sender": m.sender, "author": who, "body": m.body, "articles": arts, "at": m.created_at}


def _ticket(t: SupportTicket, full: bool = False, db: Session = None) -> dict:
    last = t.messages[-1] if t.messages else None
    d = {"id": t.id, "subject": t.subject, "topic": t.topic, "topic_title": help_data.topic_title(t.topic) if t.topic else "", "status": t.status,
         "escalated_reason": t.escalated_reason, "user_unread": t.user_unread, "created_at": t.created_at, "updated_at": t.updated_at,
         "last": {"sender": last.sender, "body": last.body[:160]} if last else None, "count": len(t.messages),
         "user": {"id": t.user.id, "name": t.user.name, "email": t.user.email, "role": t.user.role} if t.user else None}
    if full:
        ids = {m.author_id for m in t.messages if m.sender == "team" and m.author_id}
        names = {u.id: (u.name or "Awake India Tech team") + " (Awake India Tech)" for u in db.query(User).filter(User.id.in_(ids)).all()} if ids else {}
        d["messages"] = [_msg(m, names) for m in t.messages]
    return d


def _notify_team(db: Session, t: SupportTicket, asker: User, text: str):
    link = f"/admin?tab=Support&ticket={t.id}"
    title = f"Support query #{t.id}: {t.subject}"
    admins = db.query(User).filter(User.role == "admin", User.is_active == True).all()  # noqa: E712
    for a in admins:
        notify(db, a.id, title, f"{asker.name or asker.email} asked: {text[:300]}", link, "support", email=True)
    owner = parseaddr(settings.SUPPORT_EMAIL or settings.MAIL_FROM)[1].strip()
    if "@" in owner and not owner.endswith(".local") and owner.lower() not in {a.email.lower() for a in admins}:
        send_email(db, owner, title, f"From: {asker.name or ''} <{asker.email}>\nReason: {t.escalated_reason or 'Needs a person'}\n\n{text[:2000]}\n\n"
                                     f"Reply in Admin panel > Support: {settings.PUBLIC_URL.rstrip('/')}{link}")


def _escalate(db: Session, t: SupportTicket, asker: User, reason: str, text: str):
    t.status, t.escalated_reason = "open", reason
    _notify_team(db, t, asker, text)


def _own(db: Session, tid: int, user: User) -> SupportTicket:
    t = db.get(SupportTicket, tid)
    if not t or (t.user_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Query not found")
    return t


# ---------------------------------------------------------------------------------------------- Help Center (public)
@router.get("/api/help")
def help_home():
    counts = {}
    for a in help_data.ARTICLES:
        counts[a["topic"]] = counts.get(a["topic"], 0) + 1
    return {"topics": [dict(t, articles=counts.get(t["slug"], 0)) for t in help_data.TOPICS],
            "popular": [_card(a) for a in help_data.ARTICLES if a["popular"]],
            "guides": [_card(a) for a in help_data.ARTICLES if a["guide"]]}


@router.get("/api/help/articles")
def help_articles(q: str = Query("", max_length=200), topic: str = ""):
    if topic and topic not in {t["slug"] for t in help_data.TOPICS}:
        raise HTTPException(404, "Topic not found")
    return [_card(a) for a in search_articles(q, topic, limit=50, prefix=True)]


@router.get("/api/help/search")
def help_search(q: str = Query("", max_length=200)):
    """Search page: a short summary of the best answer, then matching articles (partial words count)."""
    hits = search_articles(q, limit=20, prefix=True) if q.strip() else []
    return {"q": q, "summary": search_summary(q, hits), "top": hits[0]["slug"] if hits else None, "results": [_card(a) for a in hits]}


@router.get("/api/help/articles/{slug}")
def help_article(slug: str):
    a = next((x for x in help_data.ARTICLES if x["slug"] == slug), None)
    if not a:
        raise HTTPException(404, "Article not found")
    related = [_card(x) for x in help_data.ARTICLES if x["topic"] == a["topic"] and x["slug"] != slug][:5]
    return dict(_card(a), body=a["body"], related=related)


# ---------------------------------------------------------------------------------------------- queries (signed-in users)
class AskIn(BaseModel):
    message: str = Field(min_length=5, max_length=3000)
    subject: str = Field("", max_length=140)
    topic: str = Field("", max_length=40)


class ReplyIn(BaseModel):
    body: str = Field(min_length=1, max_length=3000)


@router.post("/api/support/tickets")
def ask(body: AskIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    since = datetime.utcnow() - timedelta(days=1)
    if db.query(SupportTicket).filter(SupportTicket.user_id == user.id, SupportTicket.created_at >= since).count() >= DAILY_TICKET_LIMIT:
        raise HTTPException(429, f"You can ask {DAILY_TICKET_LIMIT} new questions a day. Please add to one of your open queries instead.")
    text = body.message.strip()
    topic = body.topic if body.topic in {t["slug"] for t in help_data.TOPICS} else ""
    subject = body.subject.strip() or (text.split("\n")[0][:80] + ("…" if len(text.split("\n")[0]) > 80 else ""))
    t = SupportTicket(user_id=user.id, subject=subject, topic=topic, status="ai_answered")
    db.add(t)
    db.flush()
    db.add(SupportMessage(ticket_id=t.id, sender="user", author_id=user.id, body=text))
    r = ai_reply(f"{body.subject}\n{text}" if body.subject else text, topic)
    db.add(SupportMessage(ticket_id=t.id, sender="ai", body=r["body"], articles=r["articles"]))
    db.flush()
    if r["escalate"]:
        _escalate(db, t, user, r["reason"], text)
    db.commit()
    db.refresh(t)
    return _ticket(t, True, db)


@router.get("/api/support/tickets")
def my_tickets(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(SupportTicket).filter(SupportTicket.user_id == user.id).order_by(SupportTicket.updated_at.desc()).limit(100).all()
    return [_ticket(t) for t in rows]


@router.get("/api/support/tickets/{tid}")
def get_ticket(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = _own(db, tid, user)
    if t.user_id == user.id and t.user_unread:
        t.user_unread = False
        db.commit()
    return _ticket(t, True, db)


@router.post("/api/support/tickets/{tid}/messages")
def add_message(tid: int, body: ReplyIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = _own(db, tid, user)
    text = body.body.strip()
    now = datetime.utcnow()
    if user.role == "admin" and t.user_id != user.id:  # the team answers
        db.add(SupportMessage(ticket_id=t.id, sender="team", author_id=user.id, body=text))
        t.status, t.user_unread, t.updated_at = "answered", True, now
        notify(db, t.user_id, f"Awake India Tech replied to your query: {t.subject}", text[:400], f"/help/queries/{t.id}", "support", email=True)
        audit(db, user, "support.reply", "support_ticket", t.id, {"subject": t.subject})
    else:  # the asker adds more: a person should read it
        db.add(SupportMessage(ticket_id=t.id, sender="user", author_id=user.id, body=text))
        t.updated_at = now
        if t.status != "open":
            _escalate(db, t, user, "Follow-up from user", text)
    db.commit()
    db.refresh(t)
    return _ticket(t, True, db)


@router.post("/api/support/tickets/{tid}/escalate")
def escalate(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """'The AI answer did not help, let me talk to the team.'"""
    t = _own(db, tid, user)
    if t.status == "open":
        return _ticket(t, True, db)
    hi = any(_hi(m.body) for m in t.messages if m.sender == "user")
    db.add(SupportMessage(ticket_id=t.id, sender="ai", body=(
        "Theek hai. Maine aapka sawaal **Awake India Tech team** ko bhej diya hai. Wo yahin jawab denge, aur aapko notification aur email milega." if hi else
        "Okay. I have sent your question to the **Awake India Tech team**. They will reply here, and you will get a notification and an email.")))
    first = next((m.body for m in t.messages if m.sender == "user"), t.subject)
    _escalate(db, t, user, "AI answer did not help", first)
    t.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(t)
    return _ticket(t, True, db)


@router.post("/api/support/tickets/{tid}/resolve")
def resolve(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = _own(db, tid, user)
    t.status, t.updated_at = "closed", datetime.utcnow()
    if user.role == "admin" and t.user_id != user.id:
        audit(db, user, "support.close", "support_ticket", t.id, {"subject": t.subject})
    db.commit()
    db.refresh(t)
    return _ticket(t, True, db)


# ---------------------------------------------------------------------------------------------- team inbox (admins)
@router.get("/api/support/admin/tickets")
def team_inbox(status: str = "open", q: str = Query("", max_length=100), admin: User = Depends(adm), db: Session = Depends(get_db)):
    qs = db.query(SupportTicket)
    if status in STATUSES:
        qs = qs.filter(SupportTicket.status == status)
    if q:
        like = f"%{q}%"
        qs = qs.join(User, User.id == SupportTicket.user_id).filter(SupportTicket.subject.like(like) | User.email.like(like) | User.name.like(like))
    rows = qs.order_by(SupportTicket.updated_at.asc() if status == "open" else SupportTicket.updated_at.desc()).limit(200).all()
    counts = {s: db.query(SupportTicket).filter(SupportTicket.status == s).count() for s in STATUSES}
    return {"items": [_ticket(t) for t in rows], "counts": counts}
