import asyncio
import json
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routers import voice


def test_voice_relay(monkeypatch):
    app = FastAPI()
    app.include_router(voice.router)
    events = []

    class Bridge:
        async def __aenter__(self):
            self.received = asyncio.Event()
            return self

        async def __aexit__(self, *args):
            pass

        async def send(self, data):
            events.append(json.loads(data))
            if len(events) == 2:
                self.received.set()

        async def __aiter__(self):
            if events[-1]["start"]["interview"] or events[-1]["start"]["feedback"]:
                yield json.dumps({"event":"turnComplete"})
                return
            await self.received.wait()
            yield json.dumps({"event":"playAudio","media":{"sampleRate":24000,"payload":"AAA="}})
            yield json.dumps({"event":"clearAudio"})
            yield json.dumps({"event":"hangup"})

    def connect(url, **kwargs):
        assert kwargs["additional_headers"]["Authorization"] == "Bearer secret"
        return Bridge()

    monkeypatch.setattr(voice, "connect", connect)
    monkeypatch.setattr(voice, "bridge", lambda: ("wss://test", "secret"))
    monkeypatch.setattr(voice, "current_user", lambda cred, db: SimpleNamespace(id=1, role=cred.credentials))
    with TestClient(app) as client:
        with client.websocket_connect("/api/voice/live") as ws:
            ws.send_json({"token":"admin"})
            assert ws.receive()["code"] == 1008
        with client.websocket_connect("/api/voice/live") as ws:
            ws.send_json({"token":"candidate", "review":"Test review", "language":"hi"})
            assert ws.receive_json()["event"] == "connected"
            ws.send_bytes(bytes(1280))
            assert ws.receive_json()["media"]["sampleRate"] == 24000
            assert ws.receive_json()["event"] == "clearAudio"
            assert ws.receive()["code"] == 1000
        with client.websocket_connect("/api/voice/live") as ws:
            ws.send_json({"token":"candidate", "mode":"interview", "language":"hi", "review":"Question"})
            assert ws.receive_json()["event"] == "connected"
            assert ws.receive_json()["event"] == "turnComplete"
            assert ws.receive()["code"] == 1000
        with client.websocket_connect("/api/voice/live") as ws:
            ws.send_json({"token":"candidate", "mode":"feedback", "review":"You scored 90 percent."})
            assert ws.receive_json()["event"] == "connected"
            assert ws.receive_json()["event"] == "turnComplete"
            assert ws.receive()["code"] == 1000
    assert events[-1]["start"]["feedback"] is True
    assert events[-2]["start"]["interview"] is True
    assert events[0]["start"]["language"] == "hi"
    assert events[0]["start"]["review"] == "Test review"
    assert events[1]["media"]["sampleRate"] == 16000
    assert not voice.active
