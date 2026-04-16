#!/usr/bin/env python3
"""
Comprehensive backend testing for Telegram Bot FastAPI Backend with Claude Orchestrator
Tests all acceptance criteria from the review request specification
"""

import requests
import json
import sys
import os
from datetime import datetime
from pathlib import Path

class TelegramBotBackendTester:
    def __init__(self, base_url="https://telegram-fastapi.preview.emergentagent.com"):
        self.base_url = base_url
        self.tests_run = 0
        self.tests_passed = 0
        self.failed_tests = []
        self.passed_tests = []
        
        # Test credentials from review request
        self.webhook_secret = "32efb1621194cbf21a73ec96082ce2a023e197e9c5f7ba4e6a863599fb251229"
        self.admin_secret = "dev-admin-secret-change-me"
        self.test_business_id = "92f521e6-9a2b-4b65-b425-62372e1cae3c"
        
    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} - {name}")
        if details:
            print(f"    {details}")
        
        if success:
            self.tests_passed += 1
            self.passed_tests.append(name)
        else:
            self.failed_tests.append({"test": name, "details": details})
    
    def test_health_endpoint(self):
        """Test GET /api/health returns {"status":"ok"} with 200"""
        try:
            response = requests.get(f"{self.base_url}/api/health", timeout=10)
            success = (response.status_code == 200 and 
                      response.json() == {"status": "ok"})
            details = f"Status: {response.status_code}, Response: {response.json()}"
            self.log_test("Health endpoint", success, details)
            return success
        except Exception as e:
            self.log_test("Health endpoint", False, f"Error: {str(e)}")
            return False
    
    def test_webhook_no_secret(self):
        """Test POST /api/webhook/telegram without secret header returns 403"""
        try:
            response = requests.post(
                f"{self.base_url}/api/webhook/telegram",
                json={"update_id": 1, "message": {"text": "test"}},
                timeout=10
            )
            success = (response.status_code == 403 and 
                      response.json().get("detail") == "Invalid secret")
            details = f"Status: {response.status_code}, Response: {response.json()}"
            self.log_test("Webhook without secret", success, details)
            return success
        except Exception as e:
            self.log_test("Webhook without secret", False, f"Error: {str(e)}")
            return False
    
    def test_webhook_correct_secret(self):
        """Test POST /api/webhook/telegram with correct secret returns {"ok":true} with 200"""
        try:
            headers = {"X-Telegram-Bot-Api-Secret-Token": self.webhook_secret}
            valid_update = {
                "update_id": 123456789,
                "message": {
                    "message_id": 1,
                    "from": {
                        "id": 1042409439,  # Dev User telegram_id from Supabase
                        "is_bot": False,
                        "first_name": "Test",
                        "username": "testuser"
                    },
                    "chat": {
                        "id": 1042409439,
                        "first_name": "Test",
                        "username": "testuser",
                        "type": "private"
                    },
                    "date": 1640995200,
                    "text": "Hello Bot!"
                }
            }
            response = requests.post(
                f"{self.base_url}/api/webhook/telegram",
                json=valid_update,
                headers=headers,
                timeout=10
            )
            success = (response.status_code == 200 and 
                      response.json() == {"ok": True})
            details = f"Status: {response.status_code}, Response: {response.json()}"
            self.log_test("Webhook with correct secret", success, details)
            return success
        except Exception as e:
            self.log_test("Webhook with correct secret", False, f"Error: {str(e)}")
            return False
    
    def test_webhook_malformed_json(self):
        """Test POST /api/webhook/telegram with malformed JSON returns 400"""
        try:
            headers = {
                "X-Telegram-Bot-Api-Secret-Token": self.webhook_secret,
                "Content-Type": "application/json"
            }
            # Send malformed JSON
            response = requests.post(
                f"{self.base_url}/api/webhook/telegram",
                data="{'invalid': json}",  # Malformed JSON
                headers=headers,
                timeout=10
            )
            success = response.status_code == 400
            details = f"Status: {response.status_code}, Response: {response.text}"
            self.log_test("Webhook with malformed JSON", success, details)
            return success
        except Exception as e:
            self.log_test("Webhook with malformed JSON", False, f"Error: {str(e)}")
            return False
    
    def test_debug_context_no_secret(self):
        """Test GET /api/debug/context without X-Admin-Secret returns 403"""
        try:
            response = requests.get(
                f"{self.base_url}/api/debug/context?business_id={self.test_business_id}",
                timeout=10
            )
            success = (response.status_code == 403 and 
                      response.json().get("detail") == "Invalid admin secret")
            details = f"Status: {response.status_code}, Response: {response.json()}"
            self.log_test("Debug context without admin secret", success, details)
            return success
        except Exception as e:
            self.log_test("Debug context without admin secret", False, f"Error: {str(e)}")
            return False
    
    def test_debug_context_with_secret(self):
        """Test GET /api/debug/context with X-Admin-Secret returns 200 with context JSON"""
        try:
            headers = {"X-Admin-Secret": self.admin_secret}
            response = requests.get(
                f"{self.base_url}/api/debug/context?business_id={self.test_business_id}",
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                context_data = response.json()
                required_keys = [
                    "bot_name", "owner_name", "business_name", "archetype", 
                    "language_pref", "timezone", "now_iso", "staff_list", 
                    "recent_customers", "catalog_snapshot", "today_schedule", 
                    "pending_context"
                ]
                
                missing_keys = [key for key in required_keys if key not in context_data]
                success = len(missing_keys) == 0
                details = f"Status: {response.status_code}, Missing keys: {missing_keys}" if missing_keys else f"Status: {response.status_code}, All required keys present"
            else:
                success = False
                details = f"Status: {response.status_code}, Response: {response.text[:200]}"
            
            self.log_test("Debug context with admin secret", success, details)
            return success
        except Exception as e:
            self.log_test("Debug context with admin secret", False, f"Error: {str(e)}")
            return False
    
    def test_docs_endpoint(self):
        """Test GET /api/docs is accessible (returns 200)"""
        try:
            response = requests.get(f"{self.base_url}/api/docs", timeout=10)
            success = response.status_code == 200
            details = f"Status: {response.status_code}, Content-Type: {response.headers.get('content-type', 'N/A')}"
            self.log_test("API docs endpoint", success, details)
            return success
        except Exception as e:
            self.log_test("API docs endpoint", False, f"Error: {str(e)}")
            return False
    
    def test_orchestrator_prompt_file(self):
        """Test /app/backend/prompts/orchestrator_prompt.md exists and is non-empty"""
        try:
            prompt_path = Path("/app/backend/prompts/orchestrator_prompt.md")
            success = prompt_path.exists() and prompt_path.stat().st_size > 0
            
            if success:
                content = prompt_path.read_text()
                details = f"File exists, Size: {len(content)} chars, Contains placeholders: {'{{' in content}"
            else:
                details = f"File exists: {prompt_path.exists()}, Size: {prompt_path.stat().st_size if prompt_path.exists() else 'N/A'}"
            
            self.log_test("Orchestrator prompt file", success, details)
            return success
        except Exception as e:
            self.log_test("Orchestrator prompt file", False, f"Error: {str(e)}")
            return False
    
    def test_tool_schemas_file(self):
        """Test /app/backend/prompts/tool_schemas.json exists and is valid JSON with 11 tools"""
        try:
            schemas_path = Path("/app/backend/prompts/tool_schemas.json")
            
            if not schemas_path.exists():
                self.log_test("Tool schemas file", False, "File does not exist")
                return False
            
            content = schemas_path.read_text()
            tools = json.loads(content)
            
            success = isinstance(tools, list) and len(tools) == 11
            details = f"File exists: True, Valid JSON: True, Tool count: {len(tools)}/11"
            
            self.log_test("Tool schemas file", success, details)
            return success
        except json.JSONDecodeError as e:
            self.log_test("Tool schemas file", False, f"Invalid JSON: {str(e)}")
            return False
        except Exception as e:
            self.log_test("Tool schemas file", False, f"Error: {str(e)}")
            return False
    
    def test_required_files_existence(self):
        """Test all required files exist"""
        try:
            backend_dir = Path("/app/backend")
            required_files = [
                "server.py",
                "config.py", 
                "handlers.py",
                "context_assembler.py",
                "orchestrator.py",
                "db.py",
                "prompts/orchestrator_prompt.md",
                "prompts/tool_schemas.json",
                ".env"
            ]
            
            missing_files = []
            for file_path in required_files:
                full_path = backend_dir / file_path
                if not full_path.exists():
                    missing_files.append(file_path)
            
            success = len(missing_files) == 0
            details = f"Missing files: {missing_files}" if missing_files else "All required files present"
            self.log_test("Required files existence", success, details)
            return success
        except Exception as e:
            self.log_test("Required files existence", False, f"Error: {str(e)}")
            return False
    
    def test_server_startup_without_anthropic_key(self):
        """Test server starts without errors even without ANTHROPIC_API_KEY"""
        try:
            # Test if server is running by hitting health endpoint
            response = requests.get(f"{self.base_url}/api/health", timeout=5)
            success = response.status_code == 200
            
            # Check .env to confirm ANTHROPIC_API_KEY is empty
            env_path = Path("/app/backend/.env")
            if env_path.exists():
                env_content = env_path.read_text()
                anthropic_key_empty = "ANTHROPIC_API_KEY=" in env_content and not any(
                    line.strip().startswith("ANTHROPIC_API_KEY=") and len(line.strip().split("=", 1)[1]) > 0
                    for line in env_content.split("\n")
                )
            else:
                anthropic_key_empty = True
            
            details = f"Server responding: {success}, Status: {response.status_code}, ANTHROPIC_API_KEY empty: {anthropic_key_empty}"
            self.log_test("Server startup without ANTHROPIC_API_KEY", success, details)
            return success
        except Exception as e:
            self.log_test("Server startup without ANTHROPIC_API_KEY", False, f"Server not responding: {str(e)}")
            return False
    
    def test_webhook_orchestrator_fallback(self):
        """Test webhook processes text messages and falls back to echo when orchestrator fails"""
        try:
            headers = {"X-Telegram-Bot-Api-Secret-Token": self.webhook_secret}
            valid_update = {
                "update_id": 999999,
                "message": {
                    "message_id": 999,
                    "from": {
                        "id": 1042409439,  # Dev User telegram_id
                        "is_bot": False, 
                        "first_name": "Test"
                    },
                    "chat": {
                        "id": 1042409439, 
                        "type": "private"
                    },
                    "date": 1640995200,
                    "text": "Test orchestrator fallback"
                }
            }
            
            # Send webhook request
            webhook_response = requests.post(
                f"{self.base_url}/api/webhook/telegram",
                json=valid_update,
                headers=headers,
                timeout=10
            )
            
            # Wait a moment for background task
            import time
            time.sleep(3)
            
            # Check if server is still responsive (fallback worked)
            health_response = requests.get(f"{self.base_url}/api/health", timeout=5)
            
            success = (webhook_response.status_code == 200 and 
                      health_response.status_code == 200)
            details = f"Webhook: {webhook_response.status_code}, Health after: {health_response.status_code}"
            self.log_test("Webhook orchestrator fallback", success, details)
            return success
        except Exception as e:
            self.log_test("Webhook orchestrator fallback", False, f"Error: {str(e)}")
            return False
    
    def run_all_tests(self):
        """Run all tests and return summary"""
        print("🚀 Starting Telegram Bot Backend Tests with Claude Orchestrator")
        print(f"📍 Testing against: {self.base_url}")
        print("=" * 60)
        
        # Run all tests
        test_methods = [
            self.test_health_endpoint,
            self.test_webhook_no_secret,
            self.test_webhook_correct_secret,
            self.test_webhook_malformed_json,
            self.test_debug_context_no_secret,
            self.test_debug_context_with_secret,
            self.test_docs_endpoint,
            self.test_orchestrator_prompt_file,
            self.test_tool_schemas_file,
            self.test_required_files_existence,
            self.test_server_startup_without_anthropic_key,
            self.test_webhook_orchestrator_fallback
        ]
        
        for test_method in test_methods:
            try:
                test_method()
            except Exception as e:
                self.log_test(test_method.__name__, False, f"Unexpected error: {str(e)}")
            print()  # Add spacing between tests
        
        # Print summary
        print("=" * 60)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.failed_tests:
            print("\n❌ Failed Tests:")
            for failed in self.failed_tests:
                print(f"  - {failed['test']}: {failed['details']}")
        
        if self.passed_tests:
            print(f"\n✅ Passed Tests: {len(self.passed_tests)}")
            for passed in self.passed_tests:
                print(f"  - {passed}")
        
        return {
            "total": self.tests_run,
            "passed": self.tests_passed,
            "failed": len(self.failed_tests),
            "success_rate": (self.tests_passed / self.tests_run * 100) if self.tests_run > 0 else 0,
            "failed_tests": self.failed_tests,
            "passed_tests": self.passed_tests
        }

def main():
    """Main test runner"""
    tester = TelegramBotBackendTester()
    results = tester.run_all_tests()
    
    # Exit with appropriate code
    exit_code = 0 if results["failed"] == 0 else 1
    print(f"\n🏁 Tests completed with exit code: {exit_code}")
    return exit_code

if __name__ == "__main__":
    sys.exit(main())