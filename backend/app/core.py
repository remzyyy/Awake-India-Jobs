"""Config, database, security helpers."""
import time
import secrets
from collections import defaultdict, deque
from datetime import datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    DATABASE_URL: str = "sqlite:///./awake.db"
    SECRET_KEY: str = "dev-secret-change-me-in-production-0123456789"
    TOKEN_MINUTES: int = 60 * 24
    RESUME_QUESTIONS: str = "15"
    AI_PROVIDER: str = "gpt"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_BASE_URL: str = ""  # optional: any OpenAI-compatible API, e.g. Gemini https://generativelanguage.googleapis.com/v1beta/openai/ or Groq https://api.groq.com/openai/v1
    ASSISTANT_WEB_FALLBACK: bool = True  # Ask AI answers general questions from Wikipedia when no OpenAI key is set (or the LLM fails)
    GOOGLE_CLIENT_ID: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    MAIL_FROM: str = "no-reply@awakeindiatech.local"
    MAIL_FROM_NAME: str = "Awake India Jobs"  # sender name shown in the inbox for every email
    SUPPORT_EMAIL: str = ""  # Help Center questions for the team are emailed here (default: MAIL_FROM)
    # Jobs from company careers pages (Greenhouse, Lever, Ashby) and the Adzuna India feed
    JOB_IMPORT_ENABLED: bool = True
    JOB_IMPORT_EVERY_HOURS: float = 6
    ADZUNA_APP_ID: str = ""  # free key from developer.adzuna.com; without it the Adzuna feed is skipped
    ADZUNA_APP_KEY: str = ""
    ADZUNA_PAGES: int = 5  # 50 jobs per page; every page is one API call per category (13 feeds x 5 pages x 2 runs = 130 calls a day)
    ADZUNA_EVERY_HOURS: float = 12  # with ADZUNA_PAGES=5: ~130 calls a day, ~3,900 a month (plan limit: 500 a day, 5,000 a month)
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_MB: int = 5
    DEV_OTP_IN_RESPONSE: bool = True  # set False in production (also disables the WhatsApp simulator)
    PUBLIC_URL: str = "http://localhost:5180"  # where the website is reachable, used in calendar invites
    JITSI_DOMAIN: str = "meet.jit.si"  # video server for in-portal interviews. meet.jit.si is for demos: use your own Jitsi server in production
    JITSI_APP_ID: str = ""  # optional: with a secret, rooms use signed tokens (self-hosted Jitsi with JWT auth)
    JITSI_APP_SECRET: str = ""
    RATE_LIMIT_ENABLED: bool = True
    DAILY_APPLY_LIMIT: int = 10  # applications per rolling 24 hours
    MIN_PROFILE_TO_APPLY: int = 40  # profile strength (%) required to apply
    SIGNUP_EMAIL_OTP: bool = True  # new accounts must enter a code sent to their email before the account is created
    CANDIDATE_LOGIN_OTP: bool = False  # True = candidates must also enter an email/WhatsApp code after the password
    WEBAUTHN_RP_ID: str = ""  # passkey domain, e.g. awakeindia.in (default: host of PUBLIC_URL)
    WEBAUTHN_ORIGINS: str = ""  # comma-separated site origins allowed for passkeys (default: PUBLIC_URL)
    WHATSAPP_OTP_TEMPLATE: str = ""  # approved Meta template name for OTP (needed outside the 24h chat window)
    VOICE_SERVER_URL: str = ""
    VOICE_BRIDGE_TOKEN: str = ""
    WHATSAPP_TOKEN: str = ""  # Meta WhatsApp Cloud API access token
    WHATSAPP_PHONE_ID: str = ""
    WHATSAPP_UPDATE_TEMPLATE: str = ""
    WHATSAPP_UPDATE_LANGUAGE: str = "en"
    WHATSAPP_PLACEMENT_TEMPLATE: str = ""
    WHATSAPP_PLACEMENT_LANGUAGE: str = "en"
    WHATSAPP_VERIFY_TOKEN: str = "awake-verify"
    WHATSAPP_APP_SECRET: str = ""
    WHATSAPP_BUSINESS_NUMBER: str = ""  # e.g. 919876543210, enables the "Apply on WhatsApp" button
    GITHUB_TOKEN: str = ""  # optional, raises GitHub API rate limit
    RAZORPAY_KEY_ID: str = ""  # rzp_test_... or rzp_live_...; without keys, dev mode offers a test payment that charges nothing
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""  # optional: set the same secret on the Razorpay webhook (event payment.captured)
    RESUME_PREMIUM_PRICE: int = 99  # rupees, one-time, unlocks every premium resume template


settings = Settings()

_is_sqlite = settings.DATABASE_URL.startswith("sqlite")
engine = create_engine(
    settings.DATABASE_URL,
    # timeout: wait up to 30 s for a lock instead of failing after 5 s (the background job import writes in bulk)
    connect_args={"check_same_thread": False, "timeout": 30} if _is_sqlite else {},
)

if _is_sqlite:
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")  # readers no longer wait for a writer
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA busy_timeout=30000")
        cur.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------- passwords / tokens ----------
def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode()[:72], hashed.encode())
    except ValueError:
        return False


def make_token(user_id: int, role: str) -> str:
    exp = datetime.utcnow() + timedelta(minutes=settings.TOKEN_MINUTES)
    return jwt.encode({"jti": secrets.token_hex(24), "sub": str(user_id), "role": role, "exp": exp}, settings.SECRET_KEY, algorithm="HS256")


bearer = HTTPBearer(auto_error=False)


def current_user(cred: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    from app.models import User, RevokedSession

    if not cred:
        raise HTTPException(401, "Not authenticated")
    try:
        data = jwt.decode(cred.credentials, settings.SECRET_KEY, algorithms=["HS256"])
        uid = int(data["sub"])
    except Exception:
        raise HTTPException(401, "Invalid or expired token")
    # Older tokens were identical for the same account and expiry second.
    sid = data.get("jti") or f"legacy-{uid}-{data['exp']}"
    if db.get(RevokedSession, sid):
        raise HTTPException(401, "Signed out")
    user = db.get(User, uid)
    if not user or not user.is_active:
        raise HTTPException(401, "Account not available")
    user.login_session = (sid, datetime.utcfromtimestamp(data["exp"]))
    return user


def optional_user(cred: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    if not cred:
        return None
    try:
        return current_user(cred, db)
    except HTTPException:
        return None


def require_role(*roles):
    def dep(user=Depends(current_user)):
        if user.role not in roles:
            raise HTTPException(403, "You do not have permission for this action")
        return user

    return dep


# ---------- rate limiting (in-memory, per IP) ----------
_hits: dict = defaultdict(deque)


async def rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    if not settings.RATE_LIMIT_ENABLED or request.method == "OPTIONS" or not path.startswith("/api"):
        return await call_next(request)
    if path.startswith("/api/auth") and request.method == "POST":
        # strict limit only where passwords and codes can be guessed or emails triggered (login, signup, OTP, reset);
        # GET /api/auth/me runs on every page view and must not count here
        limit, window, bucket = 20, 60, "auth"
    elif path.startswith("/api/companies/lookup") or path.startswith("/api/companies/import"):
        limit, window, bucket = 20, 60, "lookup"
    elif path.startswith("/api/ai"):
        limit, window, bucket = 30, 60, "ai"
    else:
        limit, window, bucket = 300, 60, "api"
    key = (request.client.host if request.client else "unknown", bucket)
    now = time.time()
    q = _hits[key]
    while q and q[0] < now - window:
        q.popleft()
    if len(q) >= limit:
        return JSONResponse({"detail": "Too many requests. Please slow down."}, status_code=429)
    q.append(now)
    return await call_next(request)


def ensure_columns():
    """Add columns introduced after a database was first created (no data loss)."""
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have:
                    ctype = col.type.compile(engine.dialect)
                    conn.execute(text(f"ALTER TABLE {table.name} ADD COLUMN {col.name} {ctype}"))
            # create_all() skips indexes on tables that already exist, so add any that are missing
            for index in table.indexes:
                index.create(conn, checkfirst=True)
