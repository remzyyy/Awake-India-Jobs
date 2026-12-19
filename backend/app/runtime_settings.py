"""Admin-editable settings kept in the database. A saved value overrides .env without a restart."""
from sqlalchemy.orm import Session

from app.core import settings
from app.models import AppSetting

EDITABLE = ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET")
_env_values = {k: getattr(settings, k) for k in EDITABLE}  # what .env gave us, used again when the admin clears a value


def load(db: Session) -> None:
    """Apply saved values to the live settings (called at startup)."""
    rows = {r.key: r.value for r in db.query(AppSetting).filter(AppSetting.key.in_(EDITABLE)).all()}
    for k in EDITABLE:
        setattr(settings, k, rows[k] if rows.get(k) else _env_values[k])


def save(db: Session, key: str, value: str) -> None:
    """Store a value; an empty value removes it so the .env value applies again."""
    if key not in EDITABLE:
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
