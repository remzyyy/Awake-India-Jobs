"""Interactive Meta setup. Only reads sender metadata, never sends a message."""
import os
import re
import secrets
import tempfile
from getpass import getpass
from pathlib import Path

import httpx
from dotenv import set_key


def configure():
    env = Path(__file__).resolve().with_name(".env")
    original = env.read_bytes() if env.exists() else b""
    phone = input("Meta Phone Number ID (digits only): ").strip()
    if not re.fullmatch("[0-9]{5,25}", phone):
        raise SystemExit("Invalid Phone Number ID.")
    token = getpass("System user access token (hidden): ").strip()
    if not token or not token.isascii() or not token.isprintable():
        raise SystemExit("Invalid token.")
    try:
        result = httpx.get(f"https://graph.facebook.com/v24.0/{phone}",
                           params={"fields": "id,display_phone_number"},
                           headers={"Authorization": "Bearer " + token}, timeout=15)
        result.raise_for_status()
        data = result.json()
        number = re.sub("[^0-9]", "", data["display_phone_number"])
        if data["id"] != phone or not number:
            raise ValueError
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise SystemExit("Sender verification failed. Check network, ID, token and Meta permissions. No changes saved.")
    print("Sender verified, number ending in", number[-4:])
    secret = getpass("Meta App Secret (hidden): ").strip()
    template = input("Approved template name with 3 body fields (title, summary, link): ").strip()
    lang = input("Approved language code [en]: ").strip() or "en"
    if not re.fullmatch("[a-z0-9_]+", template) or not re.fullmatch("[a-z]{2,3}(_[A-Z]{2})?", lang):
        raise SystemExit("Invalid template name or language.")
    if not re.fullmatch("[A-Za-z0-9_-]{16,}", secret):
        raise SystemExit("Invalid App Secret.")
    verify = secrets.token_urlsafe(32)
    values = dict(PHONE_ID=phone, TOKEN=token, APP_SECRET=secret, VERIFY_TOKEN=verify,
                  BUSINESS_NUMBER=number, UPDATE_TEMPLATE=template, UPDATE_LANGUAGE=lang)
    with tempfile.TemporaryDirectory(dir=env.parent) as tmp:
        updated = Path(tmp) / ".env"
        updated.write_bytes(original)
        for key, value in values.items():
            set_key(str(updated), "WHATSAPP_" + key, value)
        if (env.read_bytes() if env.exists() else b"") != original:
            raise SystemExit("Settings changed during setup. Run again.")
        os.replace(updated, env)
    print("Saved locally. Restart backend and configure Meta webhook at /api/whatsapp/webhook.")
    print("Private webhook verify token (replaces previous value):", verify)


if __name__ == "__main__":
    configure()
