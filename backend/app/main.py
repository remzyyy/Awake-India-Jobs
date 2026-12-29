import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import models  # noqa: F401
from app.core import Base, SessionLocal, engine, ensure_columns, rate_limit_middleware, settings
from app.routers import admin, assessments, auth, candidate, companies, features, interviews, jobs, mock_interviews, passkeys, recruiter, resume_builder, social, sponsor, support

from app.routers import placements

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("awake")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_columns()
    from app.seed import open_publishing, seed_directory, seed_extras, seed_if_empty

    db = SessionLocal()
    try:
        seed_if_empty(db)
        seed_extras(db)
        seed_directory(db)
        open_publishing(db)
        from app.job_import import seed_sources

        seed_sources(db)
        from app.runtime_settings import load

        load(db)
    finally:
        db.close()
    import asyncio

    from app.services import alert_digest_loop

    task = asyncio.create_task(interviews.reminder_loop())
    tasks = [task, asyncio.create_task(alert_digest_loop()), asyncio.create_task(placements.reminder_loop())]
    if settings.JOB_IMPORT_ENABLED:
        from app.job_import import import_loop

        tasks.append(asyncio.create_task(import_loop()))
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="Awake India Jobs API", version="1.0.0", description="AI job board: candidate, recruiter and admin portals.", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",")], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
app.middleware("http")(rate_limit_middleware)

for r in (auth, assessments, passkeys, candidate, jobs, recruiter, admin, social, companies, features, interviews, sponsor, resume_builder, support, mock_interviews):
    app.include_router(r.router)
app.include_router(resume_builder.hooks)
app.include_router(candidate.photos)
app.include_router(placements.router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers.setdefault("X-Frame-Options", "DENY")  # the JD file preview sets SAMEORIGIN itself
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return resp


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    msgs = [f"{'.'.join(str(x) for x in e['loc'] if x != 'body')}: {e['msg']}" for e in exc.errors()]
    return JSONResponse({"detail": "; ".join(msgs)}, status_code=422)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse({"detail": "Something went wrong on our side. Please try again."}, status_code=500)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    from app.ai import CITIES
    from app.models import STATUSES

    return {"statuses": STATUSES, "cities": [c.title() for c in CITIES if c != "remote"][:14], "whatsapp_number": settings.WHATSAPP_BUSINESS_NUMBER,
            "daily_apply_limit": settings.DAILY_APPLY_LIMIT, "dev": settings.DEV_OTP_IN_RESPONSE}

from app.routers import voice
app.include_router(voice.router)
