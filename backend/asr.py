import io

import httpx
from google import genai
from google.genai import types

from config import settings
from logger import get_logger

log = get_logger("asr")


async def transcribe(audio_bytes: bytes, language_hint: str = "hi-IN") -> dict:
    """Transcribe audio bytes. Tries Sarvam first, falls back to Gemini.
    Returns {"text": "...", "confidence": float, "engine": "sarvam|gemini"}.
    """
    try:
        result = await _transcribe_sarvam(audio_bytes, language_hint)
        if result and result.get("text"):
            return result
        log.warning("sarvam_empty_transcript, falling back to gemini")
    except Exception as e:
        log.warning("sarvam_failed", error=str(e))

    try:
        result = await _transcribe_gemini(audio_bytes)
        if result and result.get("text"):
            return result
        log.warning("gemini_empty_transcript")
    except Exception as e:
        log.warning("gemini_asr_failed", error=str(e))

    return {"text": "", "confidence": 0.0, "engine": "none"}


async def _transcribe_sarvam(audio_bytes: bytes, language_hint: str) -> dict:
    """Sarvam Saarika v2 — multipart/form-data upload."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://api.sarvam.ai/speech-to-text",
            headers={"api-subscription-key": settings.SARVAM_API_KEY},
            data={"model": "saarika:v2", "language_code": language_hint},
            files={"file": ("audio.ogg", io.BytesIO(audio_bytes), "audio/ogg")},
        )
    log.info("sarvam_response", status=resp.status_code, body_preview=resp.text[:300])

    if resp.status_code != 200:
        raise RuntimeError(f"Sarvam HTTP {resp.status_code}: {resp.text[:200]}")

    data = resp.json()
    transcript = data.get("transcript", "")
    return {"text": transcript, "confidence": 0.9, "engine": "sarvam"}


async def _transcribe_gemini(audio_bytes: bytes) -> dict:
    """Gemini Flash fallback for ASR."""
    client = genai.Client(api_key=settings.GOOGLE_API_KEY)
    response = client.models.generate_content(
        model="gemini-2.5-flash-preview-05-20",
        contents=[
            types.Part.from_bytes(data=audio_bytes, mime_type="audio/ogg"),
            "Transcribe this audio exactly as spoken. Hindi/Hinglish/English. Output ONLY the transcript.",
        ],
    )
    transcript = response.text.strip() if response.text else ""
    return {"text": transcript, "confidence": 0.7, "engine": "gemini"}
