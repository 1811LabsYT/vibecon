# Telegram Bot FastAPI Backend — PRD

## Problem Statement
Build a Telegram Bot FastAPI Backend. Pure backend application (no React/frontend). Handles Telegram webhooks, connects to Supabase for data persistence, uses Anthropic's Claude as a multi-turn orchestrator, and processes media (voice/images) using Sarvam API and Google GenAI (Gemini).

## Tech Stack
- Python 3.11, FastAPI, Supabase (direct python client), Anthropic Claude, Google GenAI (Gemini), Sarvam API, Telegram Bot API (webhook-based), Asyncio

## Architecture
```
/app/backend/
├── server.py            # FastAPI app, webhook + health routes
├── config.py            # Settings from env vars
├── db.py                # Supabase client
├── telegram_client.py   # Telegram Bot API wrapper
├── handlers.py          # Message & Callback dispatch (voice/photo/text)
├── logger.py            # Structured logging (structlog)
├── orchestrator.py      # Claude multi-turn loop (8 turns max)
├── context_assembler.py # Context builder for LLM (last 20 messages)
├── cards.py             # Telegram Inline Keyboard UI definitions
├── media.py             # Telegram file download + Supabase storage upload
├── asr.py               # Voice transcription (Sarvam v2 → Gemini fallback)
├── vision.py            # Image analysis via Gemini 2.5 Flash
├── prompts/
│   ├── orchestrator_prompt.md
│   └── tool_schemas.json
├── scripts/
│   ├── set_webhook.py
│   └── seed_dev_business.py
└── tools/               # 11 tool implementations
    ├── registry.py
    ├── resolve_entity.py
    ├── log_commitment.py
    ├── log_transaction.py
    ├── ask_clarification.py
    ├── get_customer_card.py
    ├── query_data.py
    ├── update_entry.py
    ├── enrich_recent_entry.py
    ├── merge_entities.py
    ├── draft_message.py
    └── generate_image.py
```

## Implemented Features
1. **FastAPI setup** — health check, webhook route, CORS, docs
2. **Supabase connection** — schema verification, seeded dev business
3. **Telegram webhook** — registered, secret validation, message/callback routing
4. **Claude Orchestrator** — multi-turn loop (8 max), 11 tools, conversation memory (last 20 messages)
5. **11 Core Tools** — resolve_entity, log_commitment, log_transaction, ask_clarification, get_customer_card, query_data, update_entry, enrich_recent_entry, merge_entities, draft_message, generate_image
6. **Inline Keyboard Cards** — Confirmation/Edit/Cancel flows for commitments, transactions, drafts
7. **Callback Handling** — Edit submenu, field selection, value picker, re-render
8. **Voice Processing Pipeline** — Download from Telegram → Supabase upload + Sarvam ASR (saarika:v2.5, with language map) with Gemini fallback (gemini-2.5-flash) → transcript echo to user → orchestrator
9. **Image Processing Pipeline** — Download from Telegram → Supabase upload + Gemini Vision (gemini-2.5-flash) analysis → structured description/OCR/extracted data to orchestrator

## API Endpoints
- `GET /api/health`
- `POST /api/webhook/telegram`
- `GET /api/debug/context`

## DB Schema (Supabase)
- businesses, users, messages, entities, commitments, transactions, drafted_messages, confirmations, events

## Known Limitations
- `execute_raw_sql` RPC may not exist in Supabase (query_data returns error dict, Claude handles gracefully)
- Enrichment RPCs may fail (wrapped in try/except, non-blocking)

## Upcoming Tasks (P1)
- Session-scoping history by chat_id for multi-user support
- Test Edit submenu flow end-to-end

## Future/Backlog
- execute_raw_sql RPC in Supabase (user-side prerequisite)
