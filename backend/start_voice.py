"""Run the supplied Gemini engine locally without exposing its key to the browser."""
import os
import secrets
import subprocess
from getpass import getpass
from pathlib import Path

from dotenv import dotenv_values, set_key

folder = Path(__file__).parent / "voice"
env = folder / ".env"
config = dotenv_values(env, interpolate=False)
key = os.getenv("GEMINI_API_KEY") or config.get("GEMINI_API_KEY")
if not key:
    key = getpass("Gemini API key (hidden, saved in backend/voice/.env): ").strip()
    if not key:
        raise SystemExit("No key entered.")
    set_key(str(env), "GEMINI_API_KEY", key)
if not config.get("VOICE_BRIDGE_TOKEN"):
    set_key(str(env), "VOICE_BRIDGE_TOKEN", secrets.token_urlsafe(36))
print("Keep this window open for live voice. Press Ctrl+C to stop.")
subprocess.run(["node", "voice-server.cjs"], cwd=folder, check=True,
               env={**os.environ, **dotenv_values(env, interpolate=False), "GEMINI_API_KEY": key, "PORT": "8120"})
