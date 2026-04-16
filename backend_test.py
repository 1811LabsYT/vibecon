#!/usr/bin/env python3
"""
Comprehensive backend testing for Telegram Bot FastAPI Backend
Tests all acceptance criteria from the specification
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
        
        # Test credentials from .env
        self.webhook_secret = "test-webhook-secret"
        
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
    
    def test_webhook_wrong_secret(self):
        """Test POST /api/webhook/telegram with wrong secret returns 403"""
        try:
            headers = {"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"}
            response = requests.post(
                f"{self.base_url}/api/webhook/telegram",
                json={"update_id": 1, "message": {"text": "test"}},
                headers=headers,
                timeout=10
            )
            success = (response.status_code == 403 and 
                      response.json().get("detail") == "Invalid secret")
            details = f"Status: {response.status_code}, Response: {response.json()}"
            self.log_test("Webhook with wrong secret", success, details)
            return success
        except Exception as e:
            self.log_test("Webhook with wrong secret", False, f"Error: {str(e)}")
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
                        "id": 123456789,
                        "is_bot": False,
                        "first_name": "Test",
                        "username": "testuser"
                    },
                    "chat": {
                        "id": 123456789,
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
    
    def test_openapi_endpoint(self):
        """Test GET /api/openapi.json is accessible (returns 200)"""
        try:
            response = requests.get(f"{self.base_url}/api/openapi.json", timeout=10)
            success = response.status_code == 200
            # Verify it's valid JSON
            if success:
                try:
                    json.loads(response.text)
                    details = f"Status: {response.status_code}, Valid JSON: Yes"
                except:
                    success = False
                    details = f"Status: {response.status_code}, Valid JSON: No"
            else:
                details = f"Status: {response.status_code}"
            self.log_test("OpenAPI JSON endpoint", success, details)
            return success
        except Exception as e:
            self.log_test("OpenAPI JSON endpoint", False, f"Error: {str(e)}")
            return False
    
    def test_file_existence(self):
        """Test all required files exist"""
        backend_dir = Path("/app/backend")
        required_files = [
            "server.py",
            "config.py", 
            "db.py",
            "handlers.py",
            "telegram_client.py",
            "logger.py",
            "__init__.py",
            "scripts/set_webhook.py",
            "scripts/seed_dev_business.py",
            ".env.example"
        ]
        
        missing_files = []
        for file_path in required_files:
            full_path = backend_dir / file_path
            if not full_path.exists():
                missing_files.append(file_path)
        
        success = len(missing_files) == 0
        details = f"Missing files: {missing_files}" if missing_files else "All files present"
        self.log_test("Required files existence", success, details)
        return success
    
    def test_env_example_variables(self):
        """Test .env.example contains all required variables"""
        try:
            env_example_path = Path("/app/backend/.env.example")
            if not env_example_path.exists():
                self.log_test("Env example variables", False, ".env.example file not found")
                return False
            
            content = env_example_path.read_text()
            required_vars = [
                "TELEGRAM_BOT_TOKEN",
                "TELEGRAM_WEBHOOK_SECRET", 
                "SUPABASE_URL",
                "SUPABASE_SERVICE_ROLE_KEY",
                "ANTHROPIC_API_KEY",
                "GOOGLE_API_KEY",
                "SARVAM_API_KEY",
                "WEBHOOK_URL"
            ]
            
            missing_vars = []
            for var in required_vars:
                if var not in content:
                    missing_vars.append(var)
            
            success = len(missing_vars) == 0
            details = f"Missing variables: {missing_vars}" if missing_vars else "All variables present"
            self.log_test("Env example variables", success, details)
            return success
        except Exception as e:
            self.log_test("Env example variables", False, f"Error: {str(e)}")
            return False
    
    def test_requirements_dependencies(self):
        """Test requirements.txt contains required dependencies"""
        try:
            req_path = Path("/app/backend/requirements.txt")
            if not req_path.exists():
                self.log_test("Requirements dependencies", False, "requirements.txt not found")
                return False
            
            content = req_path.read_text().lower()
            required_deps = [
                "fastapi",
                "uvicorn", 
                "supabase",
                "anthropic",
                "google-genai",
                "httpx",
                "pydantic-settings",
                "python-multipart",
                "apscheduler",
                "structlog"
            ]
            
            missing_deps = []
            for dep in required_deps:
                if dep not in content:
                    missing_deps.append(dep)
            
            success = len(missing_deps) == 0
            details = f"Missing dependencies: {missing_deps}" if missing_deps else "All dependencies present"
            self.log_test("Requirements dependencies", success, details)
            return success
        except Exception as e:
            self.log_test("Requirements dependencies", False, f"Error: {str(e)}")
            return False
    
    def test_server_startup(self):
        """Test server starts without errors (check if it's running)"""
        try:
            # Test if server is running by hitting health endpoint
            response = requests.get(f"{self.base_url}/api/health", timeout=5)
            success = response.status_code == 200
            details = f"Server responding: {success}, Status: {response.status_code}"
            self.log_test("Server startup", success, details)
            return success
        except Exception as e:
            self.log_test("Server startup", False, f"Server not responding: {str(e)}")
            return False
    
    def test_background_task_handling(self):
        """Test background task processes updates without crashing server"""
        try:
            # Send a valid webhook request and verify server still responds after
            headers = {"X-Telegram-Bot-Api-Secret-Token": self.webhook_secret}
            valid_update = {
                "update_id": 999999,
                "message": {
                    "message_id": 999,
                    "from": {"id": 999999, "is_bot": False, "first_name": "Test"},
                    "chat": {"id": 999999, "type": "private"},
                    "date": 1640995200,
                    "text": "Background task test"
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
            time.sleep(2)
            
            # Check if server is still responsive
            health_response = requests.get(f"{self.base_url}/api/health", timeout=5)
            
            success = (webhook_response.status_code == 200 and 
                      health_response.status_code == 200)
            details = f"Webhook: {webhook_response.status_code}, Health after: {health_response.status_code}"
            self.log_test("Background task handling", success, details)
            return success
        except Exception as e:
            self.log_test("Background task handling", False, f"Error: {str(e)}")
            return False
    
    def run_all_tests(self):
        """Run all tests and return summary"""
        print("🚀 Starting Telegram Bot Backend Tests")
        print(f"📍 Testing against: {self.base_url}")
        print("=" * 60)
        
        # Run all tests
        test_methods = [
            self.test_health_endpoint,
            self.test_webhook_no_secret,
            self.test_webhook_wrong_secret,
            self.test_webhook_correct_secret,
            self.test_webhook_malformed_json,
            self.test_docs_endpoint,
            self.test_openapi_endpoint,
            self.test_file_existence,
            self.test_env_example_variables,
            self.test_requirements_dependencies,
            self.test_server_startup,
            self.test_background_task_handling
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