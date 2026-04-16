"""Register webhook URL with Telegram Bot API.

Usage:
    cd /app/backend && python scripts/set_webhook.py
"""
import sys
from pathlib import Path

# Ensure backend root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
from config import settings


def main():
    if not settings.TELEGRAM_BOT_TOKEN:
        print("ERROR: TELEGRAM_BOT_TOKEN not set")
        sys.exit(1)

    if not settings.WEBHOOK_URL:
        print("ERROR: WEBHOOK_URL not set")
        sys.exit(1)

    webhook_url = f"{settings.WEBHOOK_URL}/api/webhook/telegram"
    api_url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/setWebhook"

    params = {
        "url": webhook_url,
        "secret_token": settings.TELEGRAM_WEBHOOK_SECRET,
    }

    print(f"Setting webhook to: {webhook_url}")

    resp = httpx.post(api_url, params=params)
    data = resp.json()

    print(f"Telegram response: {data}")

    if not data.get("ok"):
        print("WARNING: Webhook registration failed")
        sys.exit(1)

    print("Webhook set successfully")


if __name__ == "__main__":
    main()
