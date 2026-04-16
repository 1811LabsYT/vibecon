from fastapi import FastAPI, APIRouter, Request, BackgroundTasks
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware
import os

from config import settings
from logger import get_logger
from handlers import handle_update

log = get_logger("main")

app = FastAPI(title="Telegram Bot Backend", docs_url="/api/docs", openapi_url="/api/openapi.json")

api_router = APIRouter(prefix="/api")


@api_router.get("/health")
async def health():
    return {"status": "ok"}


@api_router.post("/webhook/telegram")
async def webhook_telegram(request: Request, background_tasks: BackgroundTasks):
    # Validate secret header
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token")
    if not secret or secret != settings.TELEGRAM_WEBHOOK_SECRET:
        return JSONResponse(status_code=403, content={"detail": "Invalid secret"})

    # Parse body
    try:
        update_dict = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"detail": "Invalid JSON"})

    # Process in background
    background_tasks.add_task(handle_update, update_dict)

    return {"ok": True}


app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=settings.CORS_ORIGINS.split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    log.info("Bot backend started")
