"""Admin-editable settings kept in the database. A saved value overrides .env without a restart."""
import os
from pathlib import Path
import logging
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.core import settings
from app.models import AppSetting

INTEGRATIONS = ("RESUME_QUESTIONS", "AI_PROVIDER", "GEMINI_API_KEY", "GEMINI_MODEL", "OPENAI_API_KEY", "OPENAI_MODEL",
                "WHATSAPP_TOKEN", "WHATSAPP_PHONE_ID", "SMTP_USER", "SMTP_PASSWORD", "SMTP_HOST",
                "SMTP_PORT", "MAIL_FROM", "MAIL_FROM_NAME", "SUPPORT_EMAIL")
PRIVATE = {"OPENAI_API_KEY", "GEMINI_API_KEY", "SMTP_PASSWORD", "WHATSAPP_TOKEN"}
EDITABLE = INTEGRATIONS + ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET")
_env_values = {k: getattr(settings, k) for k in EDITABLE}  # what .env gave us, used again when the admin clears a value


def cipher():
    key = Path(settings.UPLOAD_DIR) / ".integration-key"
    key.parent.mkdir(parents=True, exist_ok=True)
    if not key.exists():
        with os.fdopen(os.open(key, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
            f.write(Fernet.generate_key())
    return Fernet(key.read_bytes())


def save_integrations(db, changes):
    for key, value in changes.items():
        if key not in INTEGRATIONS:
            raise ValueError("Unknown setting")
        row = db.get(AppSetting, key)
        if not value:
            if row:
                db.delete(row)
            continue
        if key in PRIVATE:
            value = cipher().encrypt(value.encode()).decode()
        if row:
            row.value = value
        else:
            db.add(AppSetting(key=key, value=value))
    db.commit()
    load(db)


def load(db: Session) -> None:
    """Apply saved values to the live settings (called at startup)."""
    rows = {r.key: r.value for r in db.query(AppSetting).filter(AppSetting.key.in_(EDITABLE)).all()}
    for k in EDITABLE:
        value = rows.get(k) or _env_values[k]
        if k in PRIVATE and rows.get(k):
            try:
                value = cipher().decrypt(value.encode()).decode()
            except InvalidToken:
                logging.getLogger(__name__).error("Cannot read %s. Restore the integration key or save new credentials.", k)
                value = ""
        setattr(settings, k, int(value) if k == "SMTP_PORT" else value)


def save(db: Session, key: str, value: str) -> None:
    """Store a value; an empty value removes it so the .env value applies again."""
    if key not in EDITABLE or key in INTEGRATIONS:
        raise ValueError("Unknown setting")
    row = db.get(AppSetting, key)
    if value:
        if row:
            row.value = value
        else:
            db.add(AppSetting(key=key, value=value))
    elif row:
        db.delete(row)
    db.commit()
    setattr(settings, key, value or _env_values[key])


def source(db: Session, key: str) -> str:
    row = db.get(AppSetting, key)
    return "admin panel" if row and row.value else (".env file" if _env_values[key] else "not set")
