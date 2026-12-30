"""Authenticated, bounded browser-to-voice relay."""
import asyncio
import base64
import json
import secrets
from pathlib import Path

from dotenv import dotenv_values
from fastapi import APIRouter, WebSocket
from fastapi.security import HTTPAuthorizationCredentials
from websockets.asyncio.client import connect

from app.core import SessionLocal, current_user, settings

router = APIRouter(prefix="/api/voice")
active = set()
languages = json.loads((Path(__file__).resolve().parents[2] / "voice" / "languages.json").read_text())


@router.get("/languages")
def voice_languages():
    return languages


def bridge():
    if settings.VOICE_SERVER_URL:
        if settings.VOICE_SERVER_URL.startswith("wss://"):
            return settings.VOICE_SERVER_URL, settings.VOICE_BRIDGE_TOKEN
        return "", ""
    env = Path(__file__).resolve().parents[2] / "voice" / ".env"
    token = settings.VOICE_BRIDGE_TOKEN or dotenv_values(env, interpolate=False).get("VOICE_BRIDGE_TOKEN")
    return "ws://127.0.0.1:8120/media-stream", token


@router.websocket("/live")
async def live(ws: WebSocket):
    await ws.accept()
    owner = None
    code = 1008
    try:
        hello = await asyncio.wait_for(ws.receive_json(), 8)
        with SessionLocal() as db:
            user = current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=hello["token"]), db)
            if user.role != "candidate" or user.id in active or len(active) >= 12:
                return
            owner = user.id
            active.add(owner)
        url, token = bridge()
        if not token:
            code = 4404
            return
        code = 1011
        async with connect(url, additional_headers={"Authorization": "Bearer " + token},
                           open_timeout=8, close_timeout=1, max_size=1048576) as upstream:
            interview = hello.get("mode") == "interview"
            feedback = hello.get("mode") == "feedback"
            language = str(hello.get("language", "auto"))
            await upstream.send(json.dumps({"event": "start", "start": {
                "interview": interview, "feedback": feedback,
                "language": language if language in languages else "auto",
                "callId": secrets.token_hex(16), "review": str(hello.get("review", ""))[:5000]}}))
            await ws.send_json({"event": "connected"})

            async def microphone():
                loop = asyncio.get_running_loop()
                allowed = loop.time()
                while True:
                    chunk = await ws.receive_bytes()
                    if not 0 < len(chunk) <= 3200 or len(chunk) % 2:
                        return
                    now = loop.time()
                    allowed = max(now, allowed) + len(chunk) / 32000
                    if allowed > now + 2:
                        return
                    await upstream.send(json.dumps({"event": "media", "media": {
                        "sampleRate": 16000, "payload": base64.b64encode(chunk).decode()}}))

            async def playback():
                async for raw in upstream:
                    msg = json.loads(raw)
                    if msg["event"] == "hangup":
                        return
                    if (interview or feedback) and msg["event"] == "turnComplete":
                        await ws.send_json({"event": "turnComplete"})
                        continue
                    if msg["event"] in ("playAudio", "clearAudio"):
                        await ws.send_json(msg)

            tasks = [asyncio.create_task(fn()) for fn in (microphone, playback)]
            try:
                await asyncio.wait(tasks, timeout=600, return_when=asyncio.FIRST_COMPLETED)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
            code = 1000
    except Exception:
        # Never include credentials, assessment text or audio in client errors.
        pass
    finally:
        if owner is not None:
            active.discard(owner)
        try:
            await ws.close(code)
        except (RuntimeError, OSError):
            pass
