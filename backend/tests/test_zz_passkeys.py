"""Passkey login end to end, with a software authenticator standing in for the fingerprint sensor."""
import hashlib
import json
import os
import struct

import cbor2
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url

from app.core import settings
from tests.test_z_features import c, new_candidate  # noqa: F401

ORIGIN = (settings.WEBAUTHN_ORIGINS or settings.PUBLIC_URL).split(",")[0].strip().rstrip("/")
RP_ID = "localhost"


class SoftAuthenticator:
    """Acts like a phone: holds a private key and signs challenges after a (pretend) fingerprint check."""

    def __init__(self, user_verified=True):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.cred_id = os.urandom(32)
        self.count = 0
        self.uv = user_verified
        self.user_handle = None

    def _flags(self, attested=False):
        return 0x01 | (0x04 if self.uv else 0) | (0x40 if attested else 0)

    def create(self, options):
        self.user_handle = options["user"]["id"]
        nums = self.key.public_key().public_numbers()
        cose = cbor2.dumps({1: 2, 3: -7, -1: 1, -2: nums.x.to_bytes(32, "big"), -3: nums.y.to_bytes(32, "big")})
        auth = (hashlib.sha256(RP_ID.encode()).digest() + bytes([self._flags(True)]) + struct.pack(">I", self.count)
                + b"\0" * 16 + struct.pack(">H", len(self.cred_id)) + self.cred_id + cose)
        client = json.dumps({"type": "webauthn.create", "challenge": options["challenge"], "origin": ORIGIN, "crossOrigin": False}).encode()
        cid = bytes_to_base64url(self.cred_id)
        return {"id": cid, "rawId": cid, "type": "public-key", "clientExtensionResults": {},
                "response": {"clientDataJSON": bytes_to_base64url(client),
                             "attestationObject": bytes_to_base64url(cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": auth}))}}

    def get(self, options, origin=ORIGIN):
        self.count += 1
        auth = hashlib.sha256(RP_ID.encode()).digest() + bytes([self._flags()]) + struct.pack(">I", self.count)
        client = json.dumps({"type": "webauthn.get", "challenge": options["challenge"], "origin": origin, "crossOrigin": False}).encode()
        sig = self.key.sign(auth + hashlib.sha256(client).digest(), ec.ECDSA(hashes.SHA256()))
        cid = bytes_to_base64url(self.cred_id)
        return {"id": cid, "rawId": cid, "type": "public-key", "clientExtensionResults": {},
                "response": {"clientDataJSON": bytes_to_base64url(client), "authenticatorData": bytes_to_base64url(auth),
                             "signature": bytes_to_base64url(sig), "userHandle": self.user_handle}}


def add(c, h, dev, name="Test phone"):
    opts = c.post("/api/auth/passkey/register/options", headers=h).json()
    return c.post("/api/auth/passkey/register/verify", headers=h, json={"credential": dev.create(opts), "name": name})


def passkey_login(c, dev, **kw):
    opts = c.post("/api/auth/passkey/login/options").json()
    return c.post("/api/auth/passkey/login/verify", json={"credential": dev.get(opts, **kw)})


def test_passkey_register_login_and_remove(c):
    settings.CANDIDATE_LOGIN_OTP = True  # passkey login must not ask for an OTP even when OTP is on
    h = new_candidate(c, "passkey@example.com")
    dev = SoftAuthenticator()
    r = add(c, h, dev)
    assert r.status_code == 200, r.text
    assert c.get("/api/auth/passkey/list", headers=h).json()[0]["name"] == "Test phone"

    r = passkey_login(c, dev)
    assert r.status_code == 200, r.text
    assert r.json()["token"] and r.json()["user"]["email"] == "passkey@example.com"
    assert c.get("/api/auth/passkey/list", headers=h).json()[0]["last_used_at"]

    # password + OTP still works as before
    assert c.post("/api/auth/login", json={"email": "passkey@example.com", "password": "Password123"}).json()["otp_required"]

    # removing the passkey stops it from working
    pid = c.get("/api/auth/passkey/list", headers=h).json()[0]["id"]
    assert c.delete(f"/api/auth/passkey/{pid}", headers=h).status_code == 200
    assert passkey_login(c, dev).status_code == 401


def test_passkey_rejects_bad_responses(c):
    h = new_candidate(c, "passkey2@example.com")
    dev = SoftAuthenticator()
    assert add(c, h, dev).status_code == 200
    # unknown device
    assert passkey_login(c, SoftAuthenticator()).status_code == 401
    # a fake website cannot use the passkey
    assert passkey_login(c, dev, origin="https://evil.example").status_code == 401
    # a response can be used only once (replay)
    opts = c.post("/api/auth/passkey/login/options").json()
    cred = dev.get(opts)
    assert c.post("/api/auth/passkey/login/verify", json={"credential": cred}).status_code == 200
    assert c.post("/api/auth/passkey/login/verify", json={"credential": cred}).status_code == 400
    # a made-up challenge is refused
    cred = dev.get({"challenge": bytes_to_base64url(os.urandom(32))})
    assert c.post("/api/auth/passkey/login/verify", json={"credential": cred}).status_code == 400
    # a device that skipped the fingerprint check is refused
    no_uv = SoftAuthenticator(user_verified=False)
    assert add(c, h, no_uv).status_code == 400
    # someone else cannot delete my passkey
    other = new_candidate(c, "passkey3@example.com")
    pid = c.get("/api/auth/passkey/list", headers=h).json()[0]["id"]
    assert c.delete(f"/api/auth/passkey/{pid}", headers=other).status_code == 404
    # options and adding need a logged-in user
    assert c.post("/api/auth/passkey/register/options").status_code == 401
    assert base64url_to_bytes(c.post("/api/auth/passkey/login/options").json()["challenge"])


def test_passkey_after_logout_requires_code(c):
    h = new_candidate(c, "logout-passkey@example.com")
    dev = SoftAuthenticator()
    assert add(c, h, dev).status_code == 200
    assert c.post("/api/auth/logout", headers=h).status_code == 200
    challenge = passkey_login(c, dev).json()
    assert challenge["otp_required"] and "token" not in challenge
