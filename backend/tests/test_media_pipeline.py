"""Tests for media pipeline — mocks Telegram download, Sarvam, Gemini."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import httpx
import respx


@pytest.mark.asyncio
@respx.mock
async def test_download_telegram_file():
    from config import settings
    token = settings.TELEGRAM_BOT_TOKEN
    respx.post(f"https://api.telegram.org/bot{token}/getFile").mock(
        return_value=httpx.Response(200, json={
            "ok": True, "result": {"file_path": "voice/test.ogg"}}))
    respx.get(f"https://api.telegram.org/file/bot{token}/voice/test.ogg").mock(
        return_value=httpx.Response(200, content=b"fake_audio_data"))

    from media import download_telegram_file
    file_bytes, file_path = await download_telegram_file("test_file_id")
    assert file_bytes == b"fake_audio_data"
    assert file_path == "voice/test.ogg"


@pytest.mark.asyncio
@respx.mock
async def test_sarvam_transcription():
    respx.post("https://api.sarvam.ai/speech-to-text").mock(
        return_value=httpx.Response(200, json={"transcript": "Priya ka haircut done"}))

    from asr import _sarvam_transcribe
    result = await _sarvam_transcribe(b"fake_audio", "hi-en")
    assert result["text"] == "Priya ka haircut done"
    assert result["confidence"] > 0


@pytest.mark.asyncio
@respx.mock
async def test_sarvam_failure_returns_error():
    respx.post("https://api.sarvam.ai/speech-to-text").mock(
        return_value=httpx.Response(500, json={"error": "server error"}))

    from asr import _sarvam_transcribe
    with pytest.raises(Exception):
        await _sarvam_transcribe(b"fake_audio", "hi-en")


@pytest.mark.asyncio
@respx.mock
async def test_transcribe_fallback_chain():
    """If Sarvam fails, should try Gemini."""
    respx.post("https://api.sarvam.ai/speech-to-text").mock(
        return_value=httpx.Response(500, json={"error": "down"}))

    with patch("asr._gemini_transcribe", new_callable=AsyncMock) as mock_gemini:
        mock_gemini.return_value = {"text": "fallback text", "confidence": 0.7, "detected_language": "hi-en"}
        from asr import transcribe
        result = await transcribe(b"fake_audio", "hi-en")
        assert result["text"] == "fallback text"
        mock_gemini.assert_called_once()


@pytest.mark.asyncio
@respx.mock
async def test_both_asr_fail():
    respx.post("https://api.sarvam.ai/speech-to-text").mock(
        return_value=httpx.Response(500, json={"error": "down"}))

    with patch("asr._gemini_transcribe", new_callable=AsyncMock) as mock_gemini:
        mock_gemini.side_effect = Exception("Gemini down too")
        from asr import transcribe
        result = await transcribe(b"fake_audio", "hi-en")
        assert result["text"] == ""
        assert result["confidence"] == 0.0


@pytest.mark.asyncio
async def test_vision_extract():
    with patch("vision.genai") as mock_genai:
        mock_client = MagicMock()
        mock_genai.Client.return_value = mock_client
        mock_response = MagicMock()
        mock_response.text = '{"type": "bill", "description": "test bill", "ocr_text": "Rs 500", "extracted": {"amount": 500}}'
        mock_client.models.generate_content.return_value = mock_response

        from vision import extract_from_image
        result = await extract_from_image(b"fake_image")
        assert result["type"] == "bill"
        assert result["extracted"]["amount"] == 500
