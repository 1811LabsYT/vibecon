# Telegram Bot FastAPI Backend - PRD

## Problem Statement
Build a Telegram Bot FastAPI backend with webhook support, Supabase integration, structured logging, and modular architecture. Backend-only, no frontend.

## Architecture
- **Runtime**: Python 3.11, FastAPI on port 8001 (supervisor-managed)
- **Database**: Supabase (lazy client initialization)
- **Messaging**: Telegram Bot API via httpx
- **Logging**: structlog with JSON output
- **Config**: pydantic-settings with .env

## Files Implemented (2026-04-16)
- `server.py` - FastAPI app, /api/health, /api/webhook/telegram
- `config.py` - Settings from env vars
- `db.py` - Lazy Supabase client
- `telegram_client.py` - send_message, get_file, download_file
- `handlers.py` - handle_update with text/voice/image modality
- `logger.py` - structlog JSON logging
- `scripts/set_webhook.py` - Register webhook with Telegram
- `scripts/seed_dev_business.py` - Seed test data
- `.env.example` - Template env vars

## Acceptance Criteria - All Passing
1. GET /api/health → 200 {"status":"ok"}
2. POST webhook without secret → 403
3. POST webhook with correct secret + valid JSON → 200 {"ok":true}
4. POST webhook with malformed JSON → 400
5. Server starts with placeholder credentials
6. All files in correct structure
7. .env.example complete
8. requirements.txt complete

## Backlog
- P0: None
- P1: AI response generation (Anthropic/Google), voice transcription
- P2: Conversation history, multi-business routing, analytics
