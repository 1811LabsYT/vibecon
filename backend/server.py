from fastapi import FastAPI, APIRouter, Request, BackgroundTasks, Header, Query
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware

from config import settings
from logger import get_logger
from handlers import handle_update, handle_callback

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

    # Route to callback or message handler
    if "callback_query" in update_dict:
        background_tasks.add_task(handle_callback, update_dict["callback_query"])
    elif "message" in update_dict:
        background_tasks.add_task(handle_update, update_dict)

    return {"ok": True}


@api_router.get("/debug/context")
async def debug_context(
    business_id: str = Query(...),
    session_id: str = Query(default=""),
    x_admin_secret: str = Header(alias="X-Admin-Secret", default=""),
):
    if not settings.APP_ADMIN_SECRET or x_admin_secret != settings.APP_ADMIN_SECRET:
        return JSONResponse(status_code=403, content={"detail": "Invalid admin secret"})

    import context_assembler
    ctx = await context_assembler.assemble(business_id, session_id)
    return ctx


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
