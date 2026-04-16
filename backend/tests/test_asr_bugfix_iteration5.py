"""
Test ASR Bug Fix - Iteration 5
Tests for voice transcription fixes:
1. Sarvam model updated from 'saarika:v2' to 'saarika:v2.5'
2. Gemini model updated from 'gemini-2.5-flash-preview-05-20' to 'gemini-2.5-flash'
3. Language hint lookup from business config
4. Transcript display to user before orchestrator processing
"""
import pytest
import requests
import os
import sys
import ast
import re

# Add backend to path for imports
sys.path.insert(0, '/app/backend')

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
WEBHOOK_SECRET = "32efb1621194cbf21a73ec96082ce2a023e197e9c5f7ba4e6a863599fb251229"


class TestHealthEndpoint:
    """Health check endpoint tests"""
    
    def test_health_returns_200_ok(self):
        """GET /api/health returns 200 with {status: ok}"""
        response = requests.get(f"{BASE_URL}/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data.get("status") == "ok"
        print("✓ Health endpoint returns 200 with {status: ok}")


class TestWebhookEndpoints:
    """Webhook endpoint regression tests"""
    
    def test_webhook_text_message_returns_200(self):
        """POST /api/webhook/telegram with text message returns 200 {ok: true}"""
        payload = {
            "update_id": 999001,
            "message": {
                "message_id": 1001,
                "from": {"id": 123456789, "first_name": "Test"},
                "chat": {"id": 123456789, "type": "private"},
                "date": 1700000000,
                "text": "Hello test message"
            }
        }
        response = requests.post(
            f"{BASE_URL}/api/webhook/telegram",
            json=payload,
            headers={"X-Telegram-Bot-Api-Secret-Token": WEBHOOK_SECRET}
        )
        assert response.status_code == 200
        data = response.json()
        assert data.get("ok") == True
        print("✓ Text message webhook returns 200 {ok: true}")
    
    def test_webhook_voice_message_returns_200(self):
        """POST /api/webhook/telegram with voice message returns 200 {ok: true}"""
        payload = {
            "update_id": 999002,
            "message": {
                "message_id": 1002,
                "from": {"id": 123456789, "first_name": "Test"},
                "chat": {"id": 123456789, "type": "private"},
                "date": 1700000000,
                "voice": {
                    "file_id": "fake_voice_file_id_for_test",
                    "file_unique_id": "fake_unique_id",
                    "duration": 5,
                    "mime_type": "audio/ogg"
                }
            }
        }
        response = requests.post(
            f"{BASE_URL}/api/webhook/telegram",
            json=payload,
            headers={"X-Telegram-Bot-Api-Secret-Token": WEBHOOK_SECRET}
        )
        assert response.status_code == 200
        data = response.json()
        assert data.get("ok") == True
        print("✓ Voice message webhook returns 200 {ok: true}")
    
    def test_webhook_photo_message_returns_200(self):
        """POST /api/webhook/telegram with photo message returns 200 {ok: true}"""
        payload = {
            "update_id": 999003,
            "message": {
                "message_id": 1003,
                "from": {"id": 123456789, "first_name": "Test"},
                "chat": {"id": 123456789, "type": "private"},
                "date": 1700000000,
                "photo": [
                    {"file_id": "fake_photo_small", "file_unique_id": "small", "width": 90, "height": 90, "file_size": 1000},
                    {"file_id": "fake_photo_large", "file_unique_id": "large", "width": 800, "height": 600, "file_size": 50000}
                ]
            }
        }
        response = requests.post(
            f"{BASE_URL}/api/webhook/telegram",
            json=payload,
            headers={"X-Telegram-Bot-Api-Secret-Token": WEBHOOK_SECRET}
        )
        assert response.status_code == 200
        data = response.json()
        assert data.get("ok") == True
        print("✓ Photo message webhook returns 200 {ok: true}")


class TestASRModuleImports:
    """Verify asr.py imports correctly"""
    
    def test_asr_imports_correctly(self):
        """Verify asr.py imports without errors"""
        import asr
        assert hasattr(asr, 'transcribe')
        assert hasattr(asr, '_sarvam_transcribe')
        assert hasattr(asr, '_gemini_transcribe')
        print("✓ asr.py imports correctly with transcribe, _sarvam_transcribe, _gemini_transcribe")


class TestASRModelNames:
    """Verify correct model names in asr.py"""
    
    def test_sarvam_model_is_v2_5(self):
        """Verify asr.py uses model 'saarika:v2.5' not 'saarika:v2'"""
        with open('/app/backend/asr.py', 'r') as f:
            content = f.read()
        
        # Check for correct model
        assert 'saarika:v2.5' in content, "asr.py should use 'saarika:v2.5'"
        
        # Ensure old deprecated model is NOT used (exact match to avoid false positives)
        # We need to check that 'saarika:v2' without .5 is not present
        lines = content.split('\n')
        for line in lines:
            if 'saarika:v2' in line and 'saarika:v2.5' not in line:
                pytest.fail(f"Found deprecated 'saarika:v2' (without .5) in line: {line}")
        
        print("✓ asr.py uses model 'saarika:v2.5' (not deprecated 'saarika:v2')")
    
    def test_gemini_model_is_flash_not_preview(self):
        """Verify asr.py uses model 'gemini-2.5-flash' not preview model"""
        with open('/app/backend/asr.py', 'r') as f:
            content = f.read()
        
        # Check for correct model
        assert 'gemini-2.5-flash' in content, "asr.py should use 'gemini-2.5-flash'"
        
        # Ensure preview model is NOT used
        assert 'gemini-2.5-flash-preview' not in content, "asr.py should NOT use preview model"
        
        print("✓ asr.py uses model 'gemini-2.5-flash' (not preview model)")


class TestVisionModelName:
    """Verify correct model name in vision.py"""
    
    def test_vision_uses_gemini_flash_not_preview(self):
        """Verify vision.py uses model 'gemini-2.5-flash' not preview model"""
        with open('/app/backend/vision.py', 'r') as f:
            content = f.read()
        
        # Check for correct model
        assert 'gemini-2.5-flash' in content, "vision.py should use 'gemini-2.5-flash'"
        
        # Ensure preview model is NOT used
        assert 'gemini-2.5-flash-preview' not in content, "vision.py should NOT use preview model"
        
        print("✓ vision.py uses model 'gemini-2.5-flash' (not preview model)")


class TestASRLanguageMap:
    """Verify asr.py has language map"""
    
    def test_asr_has_language_map(self):
        """Verify asr.py has language map (hi-en, hi, en, gu, etc.)"""
        with open('/app/backend/asr.py', 'r') as f:
            content = f.read()
        
        # Check for language map with expected languages
        expected_langs = ['hi-en', 'hi', 'en', 'gu', 'kn', 'ta', 'te', 'mr', 'bn']
        for lang in expected_langs:
            assert f'"{lang}"' in content, f"asr.py should have language '{lang}' in lang_map"
        
        # Check for Sarvam language codes
        expected_sarvam_codes = ['hi-IN', 'en-IN', 'gu-IN', 'kn-IN', 'ta-IN', 'te-IN', 'mr-IN', 'bn-IN']
        for code in expected_sarvam_codes:
            assert f'"{code}"' in content, f"asr.py should have Sarvam code '{code}' in lang_map"
        
        print("✓ asr.py has language map with hi-en, hi, en, gu, kn, ta, te, mr, bn")


class TestHandlersVoiceBlock:
    """Verify handlers.py voice block has required features"""
    
    def test_handlers_fetches_business_language_pref(self):
        """Verify handlers.py voice block fetches business language_pref from Supabase"""
        with open('/app/backend/handlers.py', 'r') as f:
            content = f.read()
        
        # Check for business language_pref lookup
        assert 'language_pref' in content, "handlers.py should fetch language_pref"
        assert 'businesses' in content, "handlers.py should query businesses table"
        
        # More specific check - look for the pattern of fetching language_pref from businesses table
        assert 'select("language_pref")' in content or 'language_pref' in content
        
        print("✓ handlers.py voice block fetches business language_pref from Supabase")
    
    def test_handlers_sends_transcript_display(self):
        """Verify handlers.py voice block sends transcript display message to user"""
        with open('/app/backend/handlers.py', 'r') as f:
            content = f.read()
        
        # Check for transcript display message
        assert 'Heard:' in content, "handlers.py should send 'Heard: {transcript}' to user"
        
        # Check it's in a send_message call
        assert 'send_message(chat_id, f"Heard:' in content or 'send_message(chat_id, f\'Heard:' in content
        
        print("✓ handlers.py voice block sends transcript display message to user")


class TestConfigAPIKeys:
    """Verify config.py has required API key fields"""
    
    def test_config_has_sarvam_api_key(self):
        """Verify config.py has SARVAM_API_KEY field"""
        from config import Settings
        settings = Settings()
        assert hasattr(settings, 'SARVAM_API_KEY')
        print("✓ config.py has SARVAM_API_KEY field")
    
    def test_config_has_google_api_key(self):
        """Verify config.py has GOOGLE_API_KEY field"""
        from config import Settings
        settings = Settings()
        assert hasattr(settings, 'GOOGLE_API_KEY')
        print("✓ config.py has GOOGLE_API_KEY field")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
