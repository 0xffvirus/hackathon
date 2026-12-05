"""Voice notes: ElevenLabs speech-to-text on the audio file itself.

The transcript is cached by the audio's hash, so the same note is transcribed once.
Without ELEVENLABS_API_KEY and without a cached transcript, the caller falls back
to the pack's transcript and says so.
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.request
import uuid
from pathlib import Path

from . import docs

AUDIO = (".opus", ".ogg", ".m4a", ".mp3", ".wav")
URL = "https://api.elevenlabs.io/v1/speech-to-text"
MODEL = os.environ.get("ELEVENLABS_STT_MODEL", "scribe_v1")


def cache_path(audio: Path) -> Path:
    return docs.CACHE / f"{hashlib.sha1(audio.read_bytes()).hexdigest()}.stt.txt"


def transcribe(audio: Path, root: Path) -> dict | None:
    """Text of a voice note, from ElevenLabs. None when it cannot be transcribed here."""
    hit = cache_path(audio)
    src = {"file": docs.rel(audio, root), "row": 1}
    if hit.exists():
        return {"text": hit.read_text(encoding="utf-8").strip(), "by": "ElevenLabs speech-to-text", "source": src}
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        return None
    edge = uuid.uuid4().hex
    body = (f"--{edge}\r\nContent-Disposition: form-data; name=\"model_id\"\r\n\r\n{MODEL}\r\n"
            f"--{edge}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{audio.name}\"\r\n"
            "Content-Type: application/octet-stream\r\n\r\n").encode() + audio.read_bytes() + f"\r\n--{edge}--\r\n".encode()
    req = urllib.request.Request(URL, body, {"xi-api-key": key, "Content-Type": f"multipart/form-data; boundary={edge}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            text = json.loads(r.read()).get("text", "").strip()
    except Exception:
        return None
    if not text:
        return None
    hit.parent.mkdir(parents=True, exist_ok=True)
    hit.write_text(text, encoding="utf-8")
    return {"text": text, "by": "ElevenLabs speech-to-text", "source": src}
