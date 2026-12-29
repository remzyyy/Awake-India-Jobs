import hashlib
import random
import re
import secrets
from datetime import datetime, timedelta
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.core import current_user, get_db, hash_password, make_token, settings, verify_password
from app.models import Company, OtpCode, RevokedSession, User
from app.services import audit, get_profile, send_email, send_whatsapp_otp

router = APIRouter(prefix="/api/auth", tags=["auth"])
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _email(v: str) -> str:
    v = v.strip().lower()
    if not EMAIL_RE.match(v) or len(v) > 254:
        raise ValueError("Invalid email address")
    return v


class EmailModel(BaseModel):
    email: str

    @field_validator("email")
    @classmethod
    def _check_email(cls, v):
        return _email(v)


class RegisterIn(EmailModel):
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=100)
    role: str = "candidate"
    company_name: Optional[str] = Field(default=None, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=20)
    heard_from: Optional[str] = Field(default=None, max_length=60)
    marketing_consent: bool = False
    code: Optional[str] = Field(default=None, max_length=6)  # email verification code from /register/code

    @field_validator("role")
    @classmethod
    def role_ok(cls, v):
        if v not in ("candidate", "recruiter"):
            raise ValueError("Role must be candidate or recruiter")
        return v


class LoginIn(EmailModel):
    password: str


class OtpReq(EmailModel):
    pass


class OtpVerify(EmailModel):
    code: str = Field(min_length=6, max_length=6)


IST = timedelta(hours=5, minutes=30)


def _ist_now() -> str:
    return f"{datetime.utcnow() + IST:%d %b %Y, %I:%M %p} IST"


def _login_code_filter():
    from sqlalchemy import or_

    return or_(OtpCode.purpose.is_(None), OtpCode.purpose == "login")


class GoogleIn(BaseModel):
    id_token: str


def _norm_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower().replace("&", "and"))


def _site_domain(url: str) -> str:
    d = re.sub(r"^https?://", "", (url or "").lower()).split("/")[0]
    return d[4:] if d.startswith("www.") else d


def _domain_matches(email: str, website: str) -> bool:
    site = _site_domain(website)
    mail = email.lower().split("@")[-1]
    return bool(site) and (mail == site or mail.endswith("." + site))


def user_out(u: User) -> dict:
    from app.services import photo_url

    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "photo_url": photo_url(u.profile)}


def session(u: User) -> dict:
    return {"token": make_token(u.id, u.role), "user": user_out(u)}


ACCOUNT_EXISTS = "An account with this email already exists. Log in instead, or use \"Forgot password\"."


@router.post("/register/code")
def register_code(body: OtpReq, db: Session = Depends(get_db)):
    """Step 1 of signup: email a 6-digit code that proves the person owns the address."""
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(409, ACCOUNT_EXISTS)
    code = f"{random.SystemRandom().randint(0, 999999):06d}"
    db.add(OtpCode(email=body.email, code=code, purpose="signup", expires_at=datetime.utcnow() + timedelta(minutes=10)))
    send_email(db, body.email, f"{code} is your Awake India Jobs verification code",
               f"Welcome to Awake India Jobs!\n\nYour email verification code is {code}. It expires in 10 minutes.\n\n"
               "If you did not try to create an account, you can ignore this email.\n\nAwake India Jobs")
    db.commit()
    out = {"message": f"We sent a 6-digit code to {body.email}"}
    if settings.DEV_OTP_IN_RESPONSE:
        out["dev_code"] = code
    return out


def _check_signup_code(db: Session, email: str, code: Optional[str]) -> None:
    if not code:
        raise HTTPException(400, "Enter the 6-digit code we sent to your email")
    row = (db.query(OtpCode).filter(OtpCode.email == email, OtpCode.purpose == "signup", OtpCode.used == False)  # noqa: E712
           .order_by(OtpCode.id.desc()).first())
    if not row or row.expires_at < datetime.utcnow() or (row.attempts or 0) >= 5:
        raise HTTPException(400, "This code has expired. Ask for a new code.")
    if row.code != code.strip():
        row.attempts = (row.attempts or 0) + 1
        if row.attempts >= 5:
            row.used = True
        db.commit()
        raise HTTPException(400, "Wrong code. Check the email and try again.")
    row.used = True


@router.post("/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(409, ACCOUNT_EXISTS)
    if body.role == "recruiter" and not (body.company_name or "").strip():
        raise HTTPException(422, "Add a company name")
    if settings.SIGNUP_EMAIL_OTP:
        _check_signup_code(db, body.email, body.code)
    phone = "".join(ch for ch in (body.phone or "") if ch.isdigit())[-10:]
    if body.role == "recruiter":
        if not (body.company_name or "").strip():
            raise HTTPException(422, "Add a company name")
        if body.phone is not None and len(phone) != 10:
            raise HTTPException(422, "Enter a valid 10-digit phone number")
    u = User(email=body.email, password_hash=hash_password(body.password), name=body.name.strip(), role=body.role, phone=phone,
             heard_from=(body.heard_from or None), marketing_consent=body.marketing_consent)
    db.add(u)
    db.flush()
    if u.role == "recruiter":
        name = re.sub(r"\s+", " ", body.company_name or f"{u.name}'s Company").strip()
        key = _norm_name(name)
        listed = next((c for c in db.query(Company).all() if _norm_name(c.name) == key or key in {_norm_name(a) for a in (c.aliases or "").split(",") if a.strip()}), None)
        if listed is None:
            db.add(Company(owner_id=u.id, name=name, status="approved", source="platform", verified=False, sector=""))
        elif listed.owner_id is None and _domain_matches(body.email, listed.website):
            listed.owner_id, listed.verified, listed.source = u.id, True, "platform"  # same domain as the company website: ownership proven
        else:
            db.rollback()
            raise HTTPException(409, f"{listed.name} is already listed on the portal. To manage it, register with your company email address"
                                     + (f" (an address ending in @{_site_domain(listed.website)})" if listed.website else "") + ", or use a different company name.")
    else:
        get_profile(db, u)
    send_email(db, u.email, "Welcome to Awake India Jobs", f"Hi {u.name}, your account is ready.")
    db.commit()
    return session(u)


def expire_login_codes(db, email):
    db.query(OtpCode).filter(OtpCode.email == email, OtpCode.used.is_(False),
                             _login_code_filter()).update({"used": True}, synchronize_session=False)


@router.post("/logout")
def logout(user: User = Depends(current_user), db: Session = Depends(get_db)):
    sid, expires = user.login_session
    db.query(RevokedSession).filter(RevokedSession.expires_at < datetime.utcnow()).delete(synchronize_session=False)
    db.add(RevokedSession(session_id=sid, expires_at=expires))
    if user.role in ("candidate", "recruiter"):
        user.otp_after_logout = True
        expire_login_codes(db, user.email)
    db.commit()
    return {"signed_out": True}


def require_relogin_code(db, u):
    out = _send_login_code(db, u.email, u)
    db.commit()
    return {"otp_required": True, "email": u.email, **out}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.email == body.email).first()
    if not u or not u.password_hash or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    if not u.is_active:
        raise HTTPException(403, "This account has been suspended")
    if u.otp_after_logout:
        return require_relogin_code(db, u)
    if u.role == "candidate" and settings.CANDIDATE_LOGIN_OTP:
        # just reset the password from an emailed link: email ownership is already proven, so skip the code once
        skip = (db.query(OtpCode).filter(OtpCode.email == u.email, OtpCode.purpose == "otp_skip", OtpCode.used == False,  # noqa: E712
                                         OtpCode.expires_at >= datetime.utcnow()).first())
        if skip:
            skip.used = True
            send_email(db, u.email, "You logged in to Awake India Jobs",
                       f"Hi {u.name},\n\nYou logged in to Awake India Jobs on {_ist_now()} with your new password.\n\n"
                       "If this was not you, reset your password right away using \"Forgot password\" on "
                       f"{settings.PUBLIC_URL}/login.\n\nAwake India Jobs")
            db.commit()
            return session(u)
        # password is only step one: a code goes to the email (and WhatsApp when a phone is saved)
        out = _send_login_code(db, u.email, u)
        db.commit()
        return {"otp_required": True, "email": u.email, **out}
    send_login_alert(db, u, "your email and password")
    db.commit()
    return session(u)


def send_login_alert(db: Session, u: User, method: str) -> None:
    """Tell the account owner about a sign-in so they can react if it was not them."""
    send_email(db, u.email, "You logged in to Awake India Jobs",
               f"Hi {u.name},\n\nYou logged in to Awake India Jobs on {_ist_now()} using {method}.\n\n"
               "If this was you, no action is needed. If this was not you, reset your password right away "
               f"using \"Forgot password\" on {settings.PUBLIC_URL}/login.\n\nAwake India Jobs")


def _send_login_code(db: Session, email: str, user: Optional[User]) -> dict:
    expire_login_codes(db, email)
    relogin = user and user.otp_after_logout
    code = f"{random.SystemRandom().randint(0, 999999):06d}"
    db.add(OtpCode(email=email, code=code, purpose="login", expires_at=datetime.utcnow() + timedelta(minutes=10)))
    send_email(db, email, "Your Awake India Jobs login code", f"Your one-time code is {code}. It expires in 10 minutes. If you did not try to log in, ignore this email and change your password.")
    channels = ["email"]
    if user and not relogin and send_whatsapp_otp(db, user, code):
        channels.append("whatsapp")
    out = {"message": "A 6-digit code has been sent to your " + " and ".join(channels), "channels": channels}
    if settings.DEV_OTP_IN_RESPONSE and not relogin:
        out["dev_code"] = code  # development convenience only
    return out


@router.post("/otp/request")
def otp_request(body: OtpReq, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    out = _send_login_code(db, body.email, user if user and user.is_active else None)
    db.commit()
    return out


@router.post("/otp/verify")
def otp_verify(body: OtpVerify, db: Session = Depends(get_db)):
    row = (db.query(OtpCode).filter(OtpCode.email == body.email, OtpCode.used == False, _login_code_filter())  # noqa: E712
           .order_by(OtpCode.id.desc()).first())
    if not row or row.expires_at < datetime.utcnow() or (row.attempts or 0) >= 5:
        raise HTTPException(401, "Invalid or expired code")
    if row.code != body.code:
        row.attempts = (row.attempts or 0) + 1
        if row.attempts >= 5:
            row.used = True  # too many wrong guesses: request a new code
        db.commit()
        raise HTTPException(401, "Invalid or expired code")
    consumed = db.query(OtpCode).filter(OtpCode.id == row.id, OtpCode.used.is_(False),
                                        OtpCode.attempts < 5, OtpCode.expires_at >= datetime.utcnow()
                                        ).update({"used": True}, synchronize_session=False)
    if not consumed:
        raise HTTPException(401, "Invalid or expired code")
    u = db.query(User).filter(User.email == body.email).first()
    if not u:  # first-time OTP login creates a candidate account
        u = User(email=body.email, name=body.email.split("@")[0], role="candidate")
        db.add(u)
        db.flush()
        get_profile(db, u)
    if not u.is_active:
        raise HTTPException(403, "This account has been suspended")
    if u.otp_after_logout:
        u.otp_after_logout = False
        db.query(OtpCode).filter_by(email=u.email, purpose="otp_skip", used=False).update({"used": True})
    send_email(db, u.email, "You logged in to Awake India Jobs",
               f"Hi {u.name},\n\nYour login to Awake India Jobs was verified on {_ist_now()}.\n\n"
               "If this was you, no action is needed. If this was not you, reset your password right away "
               f"using \"Forgot password\" on {settings.PUBLIC_URL}/login.\n\nAwake India Jobs")
    db.commit()
    return session(u)


GENERIC_RESET_MSG = "If an account exists for this email, we have sent a link to reset your password"
RESET_LINK_MINUTES = 30
BAD_LINK = "This reset link is invalid or has expired. Please ask for a new one."


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _reset_row(db: Session, token: str):
    """Open reset row for a link token, or None. Only the SHA-256 of the token is stored."""
    row = (db.query(OtpCode).filter(OtpCode.code == _hash_token(token), OtpCode.purpose == "reset", OtpCode.used == False)  # noqa: E712
           .first())
    return row if row and row.expires_at >= datetime.utcnow() else None


@router.post("/password/forgot")
def password_forgot(body: OtpReq, db: Session = Depends(get_db)):
    """Email a reset link. The reply is the same whether or not the account exists, so emails cannot be probed."""
    u = db.query(User).filter(User.email == body.email).first()
    out = {"message": GENERIC_RESET_MSG}
    if not u or not u.is_active:
        return out
    now = datetime.utcnow()
    recent = (db.query(OtpCode).filter(OtpCode.email == body.email, OtpCode.purpose == "reset", OtpCode.used == False,  # noqa: E712
                                       OtpCode.expires_at > now + timedelta(minutes=RESET_LINK_MINUTES - 1)).first())
    if recent:  # one link per minute per email
        return out
    # only the newest link works
    db.query(OtpCode).filter(OtpCode.email == body.email, OtpCode.purpose == "reset", OtpCode.used == False).update({"used": True})  # noqa: E712
    token = secrets.token_urlsafe(32)
    db.add(OtpCode(email=body.email, code=_hash_token(token), purpose="reset", expires_at=now + timedelta(minutes=RESET_LINK_MINUTES)))
    link = f"{settings.PUBLIC_URL.rstrip('/')}/reset-password?token={token}"
    send_email(db, u.email, "Reset your Awake India Jobs password",
               f"Hi {u.name},\n\nWe received a request to reset your password. Open this link to create a new one:\n\n{link}\n\n"
               f"The link works once and expires in {RESET_LINK_MINUTES} minutes.\n\n"
               "If you did not ask to reset your password, ignore this email. Your password will not change.\n\nAwake India Jobs")
    db.commit()
    if settings.DEV_OTP_IN_RESPONSE:
        out["dev_link"] = link  # development convenience only
    return out


class TokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class ResetIn(TokenIn):
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/password/reset/check")
def password_reset_check(body: TokenIn, db: Session = Depends(get_db)):
    """Lets the reset page say up front whether the link still works."""
    row = _reset_row(db, body.token)
    if not row:
        raise HTTPException(400, BAD_LINK)
    name, _, domain = row.email.partition("@")
    return {"ok": True, "email": (name[:2] + "***@" + domain) if len(name) > 2 else ("***@" + domain)}


@router.post("/password/reset")
def password_reset(body: ResetIn, db: Session = Depends(get_db)):
    row = _reset_row(db, body.token)
    u = row and db.query(User).filter(User.email == row.email).first()
    if not row or not u or not u.is_active:
        raise HTTPException(400, BAD_LINK)
    # burn every open code and link for this email (login and reset)
    db.query(OtpCode).filter(OtpCode.email == row.email, OtpCode.used == False).update({"used": True})  # noqa: E712
    u.password_hash = hash_password(body.new_password)
    # the first password login in the next 30 minutes does not need a login code
    db.add(OtpCode(email=row.email, code="", purpose="otp_skip", expires_at=datetime.utcnow() + timedelta(minutes=RESET_LINK_MINUTES)))
    audit(db, u, "password_reset", "user", u.id)
    send_email(db, u.email, "Your Awake India Jobs password was changed",
               f"Hi {u.name},\n\nYour password was changed on {_ist_now()}.\n\n"
               "If you did not do this, reset it again right away and contact support.\n\nAwake India Jobs")
    db.commit()
    return {"ok": True, "message": "Password updated. You can now log in with your new password."}


@router.post("/google")
def google_login(body: GoogleIn, db: Session = Depends(get_db)):
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(501, "Google login is not configured (set GOOGLE_CLIENT_ID)")
    try:
        r = httpx.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": body.id_token}, timeout=10)
        info = r.json()
    except Exception:
        raise HTTPException(502, "Could not reach Google")
    if r.status_code != 200 or info.get("aud") != settings.GOOGLE_CLIENT_ID or info.get("email_verified") not in ("true", True):
        raise HTTPException(401, "Invalid Google token")
    email = info["email"].lower()
    u = db.query(User).filter(User.email == email).first()
    if not u:
        u = User(email=email, name=info.get("name", email.split("@")[0]), role="candidate")
        db.add(u)
        db.flush()
        get_profile(db, u)
    if not u.is_active:
        raise HTTPException(403, "This account has been suspended")
    if u.otp_after_logout:
        return require_relogin_code(db, u)
    db.commit()
    return session(u)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


class PasswordIn(BaseModel):
    current_password: str = ""
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/change-password")
def change_password(body: PasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.password_hash and not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return {"ok": True}


class NameIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


@router.put("/me")
def update_me(body: NameIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.name = body.name.strip()
    db.commit()
    return user_out(user)
