import io
import base64

import httpx

from config import settings
from logger import get_logger

log = get_logger("asr")


async def transcribe(audio_bytes: bytes, language_hint: str = "hi-en") -> dict:
    """Transcribe audio. Try Sarvam first, fall back to Gemini."""
    log.info("asr_start", audio_size=len(audio_bytes), language_hint=language_hint)

    # Attempt 1: Sarvam
    if settings.SARVAM_API_KEY:
        try:
            result = await _sarvam_transcribe(audio_bytes, language_hint)
            if result and result.get("text"):
                log.info("asr_sarvam_success", text_length=len(result["text"]))
                return result
            log.warning("asr_sarvam_empty_result", result=result)
        except Exception as e:
            log.error("asr_sarvam_failed", error=str(e), error_type=type(e).__name__)
    else:
        log.warning("asr_sarvam_skipped", reason="no API key")

    # Attempt 2: Gemini Flash
    if settings.GOOGLE_API_KEY:
        try:
            result = await _gemini_transcribe(audio_bytes, language_hint)
            if result and result.get("text"):
                log.info("asr_gemini_success", text_length=len(result["text"]))
                return result
            log.warning("asr_gemini_empty_result", result=result)
        except Exception as e:
            log.error("asr_gemini_failed", error=str(e), error_type=type(e).__name__)
    else:
        log.warning("asr_gemini_skipped", reason="no API key")

    # Both failed
    log.error("asr_all_failed")
    return {"text": "", "confidence": 0.0, "detected_language": language_hint}


async def _sarvam_transcribe(audio_bytes: bytes, language_hint: str) -> dict:
    """Sarvam Saarika v2 — multipart/form-data file upload."""
    lang_map = {
        "hi-en": "hi-IN", "hi": "hi-IN", "en": "en-IN",
        "gu": "gu-IN", "kn": "kn-IN", "ta": "ta-IN",
        "te": "te-IN", "mr": "mr-IN", "bn": "bn-IN",
    }
    sarvam_lang = lang_map.get(language_hint, "hi-IN")

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://api.sarvam.ai/speech-to-text",
            headers={
                "api-subscription-key": settings.SARVAM_API_KEY,
            },
            files={
                "file": ("audio.ogg", io.BytesIO(audio_bytes), "audio/ogg"),
            },
            data={
                "language_code": sarvam_lang,
                "model": "saarika:v2.5",
                "with_timestamps": "false",
            },
        )
        log.info("sarvam_response", status=resp.status_code, body=resp.text[:500])
        resp.raise_for_status()
        data = resp.json()

    # Sarvam response: {"transcript": "..."} or other shapes
    transcript = (data.get("transcript") or
                  data.get("output", {}).get("source_text") or
                  data.get("text") or "")

    return {
        "text": transcript,
        "confidence": data.get("confidence", 0.8),
        "detected_language": language_hint,
    }


async def _gemini_transcribe(audio_bytes: bytes, language_hint: str) -> dict:
    """Gemini 2.5 Flash as ASR fallback — processes audio via inline_data."""
    import google.genai as genai

    client = genai.Client(api_key=settings.GOOGLE_API_KEY)
    b64_audio = base64.b64encode(audio_bytes).decode()

    response = client.models.generate_content(
        model=settings.GEMINI_ASR_MODEL,
        contents=[{
            "parts": [
                {"text": "Transcribe this audio EXACTLY as spoken. "
                 "The speaker likely uses Hindi, Hinglish, Gujarati, "
                 "or English. They are a small business owner in India "
                 "talking about appointments, payments, customers, or "
                 "tasks. Output ONLY the transcript, nothing else. "
                 "No translation, no explanation."},
                {"inline_data": {
                    "mime_type": "audio/ogg",
                    "data": b64_audio,
                }},
            ]
        }],
    )

    transcript = response.text.strip().strip('"').strip("'")
    log.info("gemini_asr_result", transcript_preview=transcript[:200])

    return {
        "text": transcript,
        "confidence": 0.7,
        "detected_language": language_hint,
    }
