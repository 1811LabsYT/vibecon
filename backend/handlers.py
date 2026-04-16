from datetime import datetime, timezone

from db import get_supabase_client
from logger import get_logger
import telegram_client

log = get_logger("handlers")


async def handle_update(update_dict: dict) -> None:
    try:
        message = update_dict.get("message")
        if not message:
            log.warning("Update has no message field", update_id=update_dict.get("update_id"))
            return

        user_obj = message.get("from", {})
        user_id = user_obj.get("id")
        chat_id = message.get("chat", {}).get("id")

        if not user_id or not chat_id:
            log.warning("Missing user_id or chat_id in update")
            return

        text = message.get("text", "")
        voice = message.get("voice")
        photo = message.get("photo")

        # Determine modality
        if text:
            modality = "text"
        elif voice:
            modality = "voice"
        elif photo:
            modality = "image"
        else:
            modality = "text"

        log.info(
            "Processing update",
            telegram_user_id=user_id,
            chat_id=chat_id,
            modality=modality,
        )

        # Look up user in Supabase
        sb = get_supabase_client()
        if sb is None:
            log.warning("Supabase client not available, skipping DB operations")
            # Still send echo reply
            echo_text = _build_echo(text, modality)
            await telegram_client.send_message(chat_id, echo_text)
            return

        result = sb.table("users").select("*").eq("telegram_id", str(user_id)).execute()

        if not result.data:
            log.warning("User not found in Supabase", telegram_id=str(user_id))
            return

        user_record = result.data[0]
        business_id = user_record.get("business_id")
        supabase_user_id = user_record.get("id")

        # Insert message record
        # direction is text type, channel is enum (telegram|whatsapp|web),
        # modality is enum (text|voice|image|document|system)
        now_utc = datetime.now(timezone.utc).isoformat()
        msg_record = {
            "business_id": business_id,
            "user_id": supabase_user_id,
            "channel": "telegram",
            "modality": modality,
            "direction": "inbound",
            "raw_text": text if text else None,
            "received_at": now_utc,
        }

        sb.table("messages").insert(msg_record).execute()
        log.info("Message inserted", user_id=supabase_user_id, modality=modality)

        # Send echo reply
        echo_text = _build_echo(text, modality)
        await telegram_client.send_message(chat_id, echo_text)

    except Exception:
        log.exception("Error handling update")


def _build_echo(text: str, modality: str) -> str:
    if modality == "voice":
        return "Received: [voice]"
    elif modality == "image":
        return "Received: [image]"
    else:
        return f"Received: {text}"
