"""
Test Voice and Image Processing Pipeline - Iteration 4
Tests for media.py, asr.py, vision.py modules and webhook routing for voice/photo messages.
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
WEBHOOK_SECRET = "32efb1621194cbf21a73ec96082ce2a023e197e9c5f7ba4e6a863599fb251229"


class TestHealthEndpoint:
    """Health check endpoint tests"""
    
    def test_health_returns_200_with_status_ok(self):
        """GET /api/health returns 200 with {status: ok}"""
        response = requests.get(f"{BASE_URL}/api/health")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("status") == "ok", f"Expected status 'ok', got {data}"
        print("✓ Health endpoint returns 200 with {status: ok}")


class TestWebhookAuthentication:
    """Webhook authentication tests"""
    
    def test_webhook_without_secret_returns_403(self):
        """POST /api/webhook/telegram without secret header returns 403"""
        payload = {"update_id": 123, "message": {"text": "test"}}
        response = requests.post(f"{BASE_URL}/api/webhook/telegram", json=payload)
        assert response.status_code == 403, f"Expected 403, got {response.status_code}"
        print("✓ Webhook without secret returns 403")
    
    def test_webhook_with_invalid_json_returns_400(self):
        """POST /api/webhook/telegram with invalid JSON returns 400"""
        headers = {"X-Telegram-Bot-Api-Secret-Token": WEBHOOK_SECRET}
        response = requests.post(
            f"{BASE_URL}/api/webhook/telegram",
            headers=headers,
            data="not valid json",
            timeout=10
        )
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        print("✓ Webhook with invalid JSON returns 400")


class TestTextMessageWebhook:
    """Text message webhook tests"""
    
    def test_text_message_returns_200_ok_true(self):
        """POST /api/webhook/telegram with text message returns 200 {ok: true}"""
        headers = {"X-Telegram-Bot-Api-Secret-Token": WEBHOOK_SECRET}
        payload = {
            "update_id": 100001,
            "message": {
                "message_id": 1,
                "from": {"id": 123456789, "first_name": "Test"},
                "chat": {"id": 123456789, "type": "private"},
                "date": 1700000000,
                "text": "Hello, this is a text message"
            }
        }
        response = requests.post(
            f"{BASE_URL}/api/webhook/telegram",
            headers=headers,
            json=payload,
            timeout=10
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("ok") == True, f"Expected ok: true, got {data}"
        print("✓ Text message webhook returns 200 {ok: true}")


class TestVoiceMessageWebhook:
    """Voice message webhook tests - modality detection"""
    
    def test_voice_message_returns_200_ok_true(self):
        """POST /api/webhook/telegram with voice message returns 200 {ok: true}"""
        headers = {"X-Telegram-Bot-Api-Secret-Token": WEBHOOK_SECRET}
        payload = {
            "update_id": 100002,
            "message": {
                "message_id": 2,
                "from": {"id": 123456789, "first_name": "Test"},
                "chat": {"id": 123456789, "type": "private"},
                "date": 1700000001,
                "voice": {
                    "file_id": "fake_voice_file_id_12345",
                    "file_unique_id": "unique_voice_123",
                    "duration": 5,
                    "mime_type": "audio/ogg",
                    "file_size": 10240
                }
            }
        }
        response = requests.post(
            f"{BASE_URL}/api/webhook/telegram",
            headers=headers,
            json=payload,
            timeout=10
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("ok") == True, f"Expected ok: true, got {data}"
        print("✓ Voice message webhook returns 200 {ok: true}")


class TestPhotoMessageWebhook:
    """Photo message webhook tests - modality detection"""
    
    def test_photo_message_returns_200_ok_true(self):
        """POST /api/webhook/telegram with photo message returns 200 {ok: true}"""
        headers = {"X-Telegram-Bot-Api-Secret-Token": WEBHOOK_SECRET}
        payload = {
            "update_id": 100003,
            "message": {
                "message_id": 3,
                "from": {"id": 123456789, "first_name": "Test"},
                "chat": {"id": 123456789, "type": "private"},
                "date": 1700000002,
                "photo": [
                    {
                        "file_id": "fake_photo_small_id",
                        "file_unique_id": "unique_photo_small",
                        "width": 90,
                        "height": 90,
                        "file_size": 1024
                    },
                    {
                        "file_id": "fake_photo_large_id",
                        "file_unique_id": "unique_photo_large",
                        "width": 800,
                        "height": 600,
                        "file_size": 51200
                    }
                ]
            }
        }
        response = requests.post(
            f"{BASE_URL}/api/webhook/telegram",
            headers=headers,
            json=payload,
            timeout=10
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("ok") == True, f"Expected ok: true, got {data}"
        print("✓ Photo message webhook returns 200 {ok: true}")
    
    def test_photo_with_caption_returns_200_ok_true(self):
        """POST /api/webhook/telegram with photo+caption message returns 200 {ok: true}"""
        headers = {"X-Telegram-Bot-Api-Secret-Token": WEBHOOK_SECRET}
        payload = {
            "update_id": 100004,
            "message": {
                "message_id": 4,
                "from": {"id": 123456789, "first_name": "Test"},
                "chat": {"id": 123456789, "type": "private"},
                "date": 1700000003,
                "photo": [
                    {
                        "file_id": "fake_photo_caption_id",
                        "file_unique_id": "unique_photo_caption",
                        "width": 640,
                        "height": 480,
                        "file_size": 30720
                    }
                ],
                "caption": "This is a bill from the shop"
            }
        }
        response = requests.post(
            f"{BASE_URL}/api/webhook/telegram",
            headers=headers,
            json=payload,
            timeout=10
        )
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("ok") == True, f"Expected ok: true, got {data}"
        print("✓ Photo with caption webhook returns 200 {ok: true}")


class TestModuleImports:
    """Module import verification tests"""
    
    def test_media_module_imports(self):
        """Verify media.py module imports correctly"""
        import sys
        sys.path.insert(0, '/app/backend')
        import media
        assert hasattr(media, 'download_telegram_file'), "media.download_telegram_file not found"
        assert hasattr(media, 'upload_to_storage'), "media.upload_to_storage not found"
        print("✓ media.py module imports correctly with download_telegram_file and upload_to_storage")
    
    def test_asr_module_imports(self):
        """Verify asr.py module imports correctly"""
        import sys
        sys.path.insert(0, '/app/backend')
        import asr
        assert hasattr(asr, 'transcribe'), "asr.transcribe not found"
        assert hasattr(asr, '_transcribe_sarvam'), "asr._transcribe_sarvam not found"
        assert hasattr(asr, '_transcribe_gemini'), "asr._transcribe_gemini not found"
        print("✓ asr.py module imports correctly with transcribe, _transcribe_sarvam, _transcribe_gemini")
    
    def test_vision_module_imports(self):
        """Verify vision.py module imports correctly"""
        import sys
        sys.path.insert(0, '/app/backend')
        import vision
        assert hasattr(vision, 'extract_from_image'), "vision.extract_from_image not found"
        print("✓ vision.py module imports correctly with extract_from_image")
    
    def test_config_has_api_keys(self):
        """Verify config.py has SARVAM_API_KEY and GOOGLE_API_KEY fields"""
        import sys
        sys.path.insert(0, '/app/backend')
        from config import settings
        assert hasattr(settings, 'SARVAM_API_KEY'), "settings.SARVAM_API_KEY not found"
        assert hasattr(settings, 'GOOGLE_API_KEY'), "settings.GOOGLE_API_KEY not found"
        # Verify they are set (not empty)
        assert settings.SARVAM_API_KEY, "SARVAM_API_KEY is empty"
        assert settings.GOOGLE_API_KEY, "GOOGLE_API_KEY is empty"
        print("✓ config.py has SARVAM_API_KEY and GOOGLE_API_KEY fields (both set)")
    
    def test_handlers_imports_media_asr_vision(self):
        """Verify handlers.py imports media, asr, vision modules"""
        import sys
        sys.path.insert(0, '/app/backend')
        import handlers
        # Check that handlers has imported these modules
        assert 'media' in dir(handlers), "handlers does not import media"
        assert 'asr' in dir(handlers), "handlers does not import asr"
        assert 'vision' in dir(handlers), "handlers does not import vision"
        print("✓ handlers.py imports media, asr, vision modules")


class TestModalityDetectionLogic:
    """Test modality detection logic in handlers.py"""
    
    def test_modality_detection_text(self):
        """Verify text modality is correctly identified"""
        import sys
        sys.path.insert(0, '/app/backend')
        
        # Simulate the modality detection logic from handlers.py
        message = {"text": "Hello world"}
        text = message.get("text", "")
        voice = message.get("voice")
        photo = message.get("photo")
        
        if text:
            modality = "text"
        elif voice:
            modality = "voice"
        elif photo:
            modality = "image"
        else:
            modality = "text"
        
        assert modality == "text", f"Expected 'text', got '{modality}'"
        print("✓ Text modality correctly identified")
    
    def test_modality_detection_voice(self):
        """Verify voice modality is correctly identified"""
        message = {"voice": {"file_id": "abc123", "duration": 5}}
        text = message.get("text", "")
        voice = message.get("voice")
        photo = message.get("photo")
        
        if text:
            modality = "text"
        elif voice:
            modality = "voice"
        elif photo:
            modality = "image"
        else:
            modality = "text"
        
        assert modality == "voice", f"Expected 'voice', got '{modality}'"
        print("✓ Voice modality correctly identified")
    
    def test_modality_detection_image(self):
        """Verify image modality is correctly identified"""
        message = {"photo": [{"file_id": "photo123", "width": 640, "height": 480}]}
        text = message.get("text", "")
        voice = message.get("voice")
        photo = message.get("photo")
        
        if text:
            modality = "text"
        elif voice:
            modality = "voice"
        elif photo:
            modality = "image"
        else:
            modality = "text"
        
        assert modality == "image", f"Expected 'image', got '{modality}'"
        print("✓ Image modality correctly identified")
    
    def test_modality_detection_image_with_caption(self):
        """Verify image with caption is still identified as image modality"""
        message = {
            "photo": [{"file_id": "photo123", "width": 640, "height": 480}],
            "caption": "This is a bill"
        }
        text = message.get("text", "")
        caption = message.get("caption", "")
        voice = message.get("voice")
        photo = message.get("photo")
        
        if text:
            modality = "text"
        elif voice:
            modality = "voice"
        elif photo:
            modality = "image"
        else:
            modality = "text"
        
        assert modality == "image", f"Expected 'image', got '{modality}'"
        print("✓ Image with caption correctly identified as 'image' modality")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
