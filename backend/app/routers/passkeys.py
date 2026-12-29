"""Passkey (WebAuthn) login: fingerprint, face or device PIN.

An extra fast way to log in. Password + OTP login is unchanged. The device keeps the private key and checks the
fingerprint itself; the server stores only the public key and verifies a signature over a one-time challenge.
"""
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from webauthn import (generate_authentication_options, generate_registration_options, options_to_json,
                      verify_authentication_response, verify_registration_response)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.structs import (AuthenticatorAttachment, AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor, ResidentKeyRequirement,
                                      UserVerificationRequirement)

from app.core import current_user, get_db, settings
from app.models import OtpCode, Passkey, User
from app.routers.auth import require_relogin_code, send_login_alert, session
from app.services import audit

router = APIRouter(prefix="/api/auth/passkey", tags=["passkey"])
log = logging.getLogger("awake.passkey")
CHALLENGE_MINUTES = 5
MAX_PASSKEYS = 10


def rp_id() -> str:
    return settings.WEBAUTHN_RP_ID or urlparse(settings.PUBLIC_URL).hostname or "localhost"


def origins() -> list:
    return [o.strip().rstrip("/") for o in (settings.WEBAUTHN_ORIGINS or settings.PUBLIC_URL).split(",") if o.strip()]


def _new_challenge(db: Session, challenge: bytes, purpose: str, email: str = ""):
    db.add(OtpCode(email=email, code=bytes_to_base64url(challenge), purpose=purpose,
                   expires_at=datetime.utcnow() + timedelta(minutes=CHALLENGE_MINUTES)))
    db.commit()


def _take_challenge(db: Session, credential: dict, purpose: str, email: Optional[str] = None) -> bytes:
    """Find the challenge the browser signed and burn it, so a response can never be replayed."""
    try:
        client = json.loads(base64url_to_bytes(credential["response"]["clientDataJSON"]))
        ch = str(client["challenge"])
    except Exception:
        raise HTTPException(400, "Invalid passkey response")
    q = db.query(OtpCode).filter(OtpCode.code == ch, OtpCode.purpose == purpose, OtpCode.used == False)  # noqa: E712
    if email is not None:
        q = q.filter(OtpCode.email == email)
    row = q.first()
    if not row or row.expires_at < datetime.utcnow():
        raise HTTPException(400, "This request has expired. Please try again.")
    row.used = True
    db.commit()
    return base64url_to_bytes(ch)


class CredentialIn(BaseModel):
    credential: Dict[str, Any]


class RegisterIn(CredentialIn):
    name: str = Field(default="Passkey", max_length=60)


# ---------- add a passkey (logged in) ----------
@router.post("/register/options")
def register_options(user: User = Depends(current_user), db: Session = Depends(get_db)):
    mine = db.query(Passkey).filter(Passkey.user_id == user.id).all()
    if len(mine) >= MAX_PASSKEYS:
        raise HTTPException(400, f"You can save up to {MAX_PASSKEYS} passkeys. Remove one first.")
    opts = generate_registration_options(
        rp_id=rp_id(), rp_name="Awake India Jobs", user_id=str(user.id).encode(), user_name=user.email,
        user_display_name=user.name or user.email,
        authenticator_selection=AuthenticatorSelectionCriteria(resident_key=ResidentKeyRequirement.REQUIRED,
                                                               user_verification=UserVerificationRequirement.REQUIRED),
        exclude_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p.credential_id)) for p in mine],
    )
    _new_challenge(db, opts.challenge, "pk_reg", user.email)
    return json.loads(options_to_json(opts))


@router.post("/register/verify")
def register_verify(body: RegisterIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    challenge = _take_challenge(db, body.credential, "pk_reg", user.email)
    try:
        v = verify_registration_response(credential=body.credential, expected_challenge=challenge, expected_rp_id=rp_id(),
                                         expected_origin=origins(), require_user_verification=True)
    except Exception as e:
        log.warning("Passkey registration failed for user %s (rp_id=%s, origins=%s): %s", user.id, rp_id(), origins(), e)
        if "origin" in str(e).lower():
            raise HTTPException(400, f"Passkeys are set up for {', '.join(origins())}. Open the site at that address and try again.")
        raise HTTPException(400, "The passkey could not be verified. Please try again.")
    cid = bytes_to_base64url(v.credential_id)
    if db.query(Passkey).filter(Passkey.credential_id == cid).first():
        raise HTTPException(409, "This passkey is already saved")
    pk = Passkey(user_id=user.id, credential_id=cid, public_key=bytes_to_base64url(v.credential_public_key),
                 sign_count=v.sign_count, name=(body.name or "Passkey").strip()[:60] or "Passkey")
    db.add(pk)
    audit(db, user, "passkey_added", "passkey", None, {"name": pk.name})
    db.commit()
    return _out(pk)


# ---------- log in with a passkey ----------
@router.post("/login/options")
def login_options(db: Session = Depends(get_db)):
    # no email needed: the device shows the passkeys it has saved for this site
    opts = generate_authentication_options(rp_id=rp_id(), user_verification=UserVerificationRequirement.REQUIRED)
    _new_challenge(db, opts.challenge, "pk_auth")
    return json.loads(options_to_json(opts))


@router.post("/login/verify")
def login_verify(body: CredentialIn, db: Session = Depends(get_db)):
    challenge = _take_challenge(db, body.credential, "pk_auth")
    pk = db.query(Passkey).filter(Passkey.credential_id == str(body.credential.get("id", ""))).first()
    u = pk and db.get(User, pk.user_id)
    if not pk or not u:
        raise HTTPException(401, "This passkey is not registered. Log in with your password and add it in Settings.")
    handle = (body.credential.get("response") or {}).get("userHandle")
    try:
        if handle and base64url_to_bytes(handle) != str(u.id).encode():
            raise ValueError("user handle mismatch")
        v = verify_authentication_response(credential=body.credential, expected_challenge=challenge, expected_rp_id=rp_id(),
                                           expected_origin=origins(), credential_public_key=base64url_to_bytes(pk.public_key),
                                           credential_current_sign_count=pk.sign_count or 0, require_user_verification=True)
    except Exception:
        raise HTTPException(401, "The passkey could not be verified. Please try again.")
    if not u.is_active:
        raise HTTPException(403, "This account has been suspended")
    pk.sign_count, pk.last_used_at = v.new_sign_count, datetime.utcnow()
    if u.otp_after_logout:
        return require_relogin_code(db, u)
    send_login_alert(db, u, f"your passkey (fingerprint / face / device PIN) \"{pk.name}\"")
    db.commit()
    return session(u)


# ---------- manage ----------
def _out(p: Passkey) -> dict:
    return {"id": p.id, "name": p.name, "created_at": p.created_at.isoformat() if p.created_at else None,
            "last_used_at": p.last_used_at.isoformat() if p.last_used_at else None}


@router.get("/list")
def list_passkeys(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [_out(p) for p in db.query(Passkey).filter(Passkey.user_id == user.id).order_by(Passkey.id)]


@router.delete("/{passkey_id}")
def delete_passkey(passkey_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.query(Passkey).filter(Passkey.id == passkey_id, Passkey.user_id == user.id).first()
    if not p:
        raise HTTPException(404, "Passkey not found")
    db.delete(p)
    audit(db, user, "passkey_removed", "passkey", passkey_id, {"name": p.name})
    db.commit()
    return {"ok": True}
