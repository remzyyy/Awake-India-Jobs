"""Offline speech for the local assessment player."""
import json
from functools import lru_cache
from pathlib import Path
from threading import Lock

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, Field


class VoiceLine(BaseModel):
    text: str = Field(min_length=1, max_length=240)


_lock = Lock()


@lru_cache(maxsize=1)
def _voice():
    from piper_tts import PiperVoice
    path = Path(__file__).resolve().parents[1] / "voices" / "en_US-ljspeech-medium.onnx"
    return PiperVoice.load(path, include_alignments=True)


def narrate(body: VoiceLine, request: Request):
    if not request.client or request.client.host not in {"127.0.0.1", "::1"}:
        raise HTTPException(403, "Local voice only")
    if not _lock.acquire(timeout=2):
        raise HTTPException(503, "Voice busy")
    try:
        from piper_tts import SynthesisConfig
        config = SynthesisConfig(length_scale=1.02, volume=0.91)
        pcm = bytearray()
        sounds = []
        text = body.text.replace("[[", " ").replace("]]", " ")
        for clip in _voice().synthesize(text, syn_config=config, include_alignments=True):
            rate = clip.sample_rate
            for sound in clip.phoneme_alignments or []:
                sounds.append([sound.phoneme, int(sound.num_samples)])
            pcm.extend(clip.audio_int16_bytes)
            if len(pcm) > rate * 60:
                raise HTTPException(422, "Speech too long")
        if not pcm or not sounds:
            raise HTTPException(422, "No speech")
        header = json.dumps([rate, sounds]).encode("ascii")
        return Response(header + b"\n" + pcm, media_type="application/octet-stream",
                        headers={"Cache-Control": "no-store"})
    except (ImportError, FileNotFoundError) as exc:
        raise HTTPException(503, "Local voice unavailable") from exc
    finally:
        _lock.release()
