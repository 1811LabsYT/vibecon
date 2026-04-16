"""Tests for generate_image tool — mocks Gemini API."""
import pytest
from unittest.mock import MagicMock, patch


@pytest.mark.asyncio
@patch("tools.generate_image.genai", create=True)
async def test_no_api_key(mock_genai, salon_business, test_message):
    from tools.generate_image import generate_image
    with patch("tools.generate_image.settings") as mock_settings:
        mock_settings.GOOGLE_API_KEY = ""
        mock_settings.GEMINI_IMAGE_MODEL = "gemini-3.1-flash"
        result = await generate_image(
            business_id=salon_business["id"],
            source_message_id=test_message["id"],
            occasion="Diwali")
    assert result.get("error") == "not_configured"


@pytest.mark.asyncio
async def test_generate_image_imports():
    """Verify the tool imports and registers correctly."""
    from tools.generate_image import generate_image
    assert callable(generate_image)


@pytest.mark.asyncio
async def test_generate_image_uses_settings_model():
    """Verify generate_image references settings.GEMINI_IMAGE_MODEL."""
    import inspect
    from tools.generate_image import generate_image
    source = inspect.getsource(generate_image)
    assert "settings.GEMINI_IMAGE_MODEL" in source


@pytest.mark.asyncio
async def test_generate_image_uses_generate_content():
    """Verify it uses generate_content not generate_images."""
    import inspect
    from tools.generate_image import generate_image
    source = inspect.getsource(generate_image)
    assert "generate_content" in source
    assert "generate_images" not in source


@pytest.mark.asyncio
async def test_generate_image_response_modalities():
    """Verify IMAGE modality is in the config."""
    import inspect
    from tools.generate_image import generate_image
    source = inspect.getsource(generate_image)
    assert 'response_modalities' in source
    assert '"IMAGE"' in source
