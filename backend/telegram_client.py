import json

import httpx

from config import settings
from logger import get_logger

log = get_logger("telegram_client")

BASE_URL = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}"
FILE_URL = f"https://api.telegram.org/file/bot{settings.TELEGRAM_BOT_TOKEN}"


async def _post(method: str, payload: dict) -> dict:
    url = f"{BASE_URL}/{method}"
    log.info("telegram_api_call", method=method, chat_id=payload.get("chat_id"))
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=payload)
        data = resp.json()
    log.info("telegram_api_response", method=method, ok=data.get("ok"))
    return data


async def send_message(chat_id: int, text: str, reply_markup: dict | None = None) -> dict:
    payload = {"chat_id": chat_id, "text": text}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return await _post("sendMessage", payload)


async def send_card(chat_id: int, text: str, inline_keyboard: list,
                    parse_mode: str = "Markdown") -> dict:
    """Send message with inline keyboard buttons."""
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "reply_markup": json.dumps({"inline_keyboard": inline_keyboard}),
    }
    return await _post("sendMessage", payload)


async def edit_message(chat_id: int, message_id: int, text: str,
                       inline_keyboard: list | None = None,
                       parse_mode: str = "Markdown") -> dict:
    """Edit an existing message text + optional keyboard."""
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": parse_mode,
    }
    if inline_keyboard is not None:
        payload["reply_markup"] = json.dumps({"inline_keyboard": inline_keyboard})
    else:
        payload["reply_markup"] = json.dumps({"inline_keyboard": []})
    return await _post("editMessageText", payload)


async def answer_callback(callback_query_id: str, text: str = None,
                          show_alert: bool = False) -> dict:
    """Answer a callback query (removes loading spinner on button)."""
    payload = {"callback_query_id": callback_query_id}
    if text:
        payload["text"] = text
        payload["show_alert"] = show_alert
    return await _post("answerCallbackQuery", payload)


async def send_photo(chat_id: int, photo_url: str, caption: str = None,
                     inline_keyboard: list = None) -> dict:
    """Send a photo by URL."""
    payload = {"chat_id": chat_id, "photo": photo_url}
    if caption:
        payload["caption"] = caption
        payload["parse_mode"] = "Markdown"
    if inline_keyboard:
        payload["reply_markup"] = json.dumps({"inline_keyboard": inline_keyboard})
    return await _post("sendPhoto", payload)


async def get_file(file_id: str) -> dict:
    return await _post("getFile", {"file_id": file_id})


async def download_file(file_path: str) -> bytes:
    url = f"{FILE_URL}/{file_path}"
    log.info("Downloading file", file_path=file_path)
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(url)
    log.info("File downloaded", file_path=file_path, size=len(resp.content))
    return resp.content


async def send_typing(chat_id: int) -> dict:
    """Show 'typing...' indicator."""
    return await _post("sendChatAction", {"chat_id": chat_id, "action": "typing"})


async def send_recording(chat_id: int) -> dict:
    """Show 'recording audio...' indicator (for voice processing)."""
    return await _post("sendChatAction", {"chat_id": chat_id, "action": "record_audio"})


async def send_uploading_photo(chat_id: int) -> dict:
    """Show 'uploading photo...' indicator (for image processing)."""
    return await _post("sendChatAction", {"chat_id": chat_id, "action": "upload_photo"})


async def delete_message(chat_id: int, message_id: int) -> dict:
    """Delete a message."""
    return await _post("deleteMessage", {"chat_id": chat_id, "message_id": message_id})
