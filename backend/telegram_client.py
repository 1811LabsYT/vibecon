import httpx
from config import settings
from logger import get_logger

log = get_logger("telegram_client")

BASE_URL = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}"
FILE_URL = f"https://api.telegram.org/file/bot{settings.TELEGRAM_BOT_TOKEN}"


async def send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> dict:
    url = f"{BASE_URL}/sendMessage"
    payload = {"chat_id": chat_id, "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup

    log.info("Sending message", chat_id=chat_id, text_length=len(text))

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=payload)
        data = resp.json()

    log.info("sendMessage response", ok=data.get("ok"), chat_id=chat_id)
    return data


async def get_file(file_id: str) -> dict:
    url = f"{BASE_URL}/getFile"
    log.info("Getting file info", file_id=file_id)

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json={"file_id": file_id})
        data = resp.json()

    log.info("getFile response", ok=data.get("ok"), file_id=file_id)
    return data


async def download_file(file_path: str) -> bytes:
    url = f"{FILE_URL}/{file_path}"
    log.info("Downloading file", file_path=file_path)

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(url)

    log.info("File downloaded", file_path=file_path, size=len(resp.content))
    return resp.content
