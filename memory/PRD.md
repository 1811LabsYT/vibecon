# Telegram Bot FastAPI Backend — PRD

## Problem Statement
Build a Telegram Bot FastAPI Backend. Pure backend application (no React/frontend). Handles Telegram webhooks, connects to Supabase for data persistence, uses Anthropic's Claude as a multi-turn orchestrator, and processes media (voice/images) using Sarvam API and Google GenAI (Gemini).

## Tech Stack
Python 3.11, FastAPI, Supabase (direct python client), Anthropic Claude, Google GenAI (Gemini), Sarvam API, Telegram Bot API (webhook-based), Asyncio

## Architecture
```
/app/backend/
├── server.py, config.py, db.py, telegram_client.py
├── handlers.py, orchestrator.py, context_assembler.py
├── cards.py, media.py, asr.py, vision.py, logger.py
├── prompts/ (orchestrator_prompt.md, tool_schemas.json)
├── scripts/ (set_webhook.py, seed_dev_business.py)
├── tools/ (11 tools: registry, resolve_entity, log_commitment, log_transaction,
│          ask_clarification, get_customer_card, query_data, update_entry,
│          enrich_recent_entry, merge_entities, draft_message, generate_image)
└── tests/ (20 test files, 253 tests, conftest.py, helpers.py, pytest.ini)
```

## Implemented Features
1. FastAPI setup — health check, webhook route, CORS, docs
2. Supabase connection — schema verification, seeded dev business
3. Telegram webhook — registered, secret validation, message/callback routing
4. Claude Orchestrator — multi-turn loop (8 max), 11 tools, conversation memory (last 20 messages)
5. 11 Core Tools (all with bug fixes applied):
   - resolve_entity: two-pass search (exact→alt_names→fuzzy), honorific stripping, Indic transliteration, race condition prevention, cross-role matching
   - log_commitment: idempotency, IST timezone forcing, confirmation+event rows
   - log_transaction: idempotency, amount validation, timezone fix
   - ask_clarification: stale context TTL (30 min)
   - get_customer_card: customer view query
   - query_data: SQL safety (SELECT/WITH only, blocked keywords, business_id filter, forced LIMIT)
   - update_entry: field whitelist per table
   - enrich_recent_entry: percentage-based amount range (20%, min Rs50)
   - merge_entities: tag dedup before merge
   - draft_message: customer history in prompt
   - generate_image: Gemini generate_content with IMAGE modality, configurable model
6. Inline Keyboard Cards + Callback Handling
7. Voice Processing Pipeline (Sarvam v2.5 → Gemini fallback, language auto-detection)
8. Image Processing Pipeline (Gemini Vision analysis)
9. Message dedup (TTLCache, 5 min window)
10. Configurable Gemini model names (GEMINI_IMAGE_MODEL, GEMINI_VISION_MODEL, GEMINI_ASR_MODEL)
11. Comprehensive test suite — 253 tests across 20 files

## API Endpoints
- GET /api/health
- POST /api/webhook/telegram
- GET /api/debug/context

## Test Suite Summary
- 253 tests total across 20 files
- Priority 1 (Tool unit tests): resolve_entity, log_commitment, log_transaction, update_entry, cards
- Priority 2 (More tools): ask_clarification, query_data, enrich_recent, merge_entities, draft_message, generate_image
- Priority 3 (Integration): handlers, media_pipeline, orchestrator
- Priority 4 (Scenarios): salon (25), tiffin (20), boutique (15), multilingual (20), staffing (15), edge_cases (20)

## Upcoming Tasks (P1)
- Session-scoping history by chat_id for multi-user support
- Test Edit submenu flow end-to-end

## Future/Backlog
- execute_raw_sql RPC in Supabase (user-side prerequisite)
