from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from db import get_supabase_client
from logger import get_logger
import telegram_client
import orchestrator

log = get_logger("handlers")


def _store_outbound(sb, business_id: str, supabase_user_id: str, text: str):
    """Insert an outbound message into the messages table."""
    try:
        sb.table("messages").insert({
            "business_id": str(business_id),
            "user_id": str(supabase_user_id),
            "channel": "telegram",
            "modality": "text",
            "direction": "outbound",
            "raw_text": text,
            "received_at": datetime.now(tz=ZoneInfo("Asia/Kolkata")).isoformat(),
        }).execute()
    except Exception as e:
        log.warning("outbound_message_insert_failed", error=str(e))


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
        caption = message.get("caption", "")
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

        # Insert inbound message record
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

        insert_result = sb.table("messages").insert(msg_record).execute()
        message_id = insert_result.data[0]["id"] if insert_result.data else None
        log.info("Message inserted", user_id=supabase_user_id, message_id=message_id, modality=modality)

        # Call orchestrator for text content
        user_text = text or caption or ""
        if user_text:
            try:
                session_id = f"tg_{chat_id}"
                orch_result = await orchestrator.run(
                    business_id=str(business_id),
                    session_id=session_id,
                    user_message_text=user_text,
                    source_message_id=str(message_id),
                )

                log.info(
                    "orchestrator_result",
                    trace_id=str(message_id),
                    reply_text_preview=orch_result.get("reply_text", "")[:200],
                    tool_count=len(orch_result.get("tool_results", [])),
                    turns=orch_result.get("turns", 0),
                    stop_reason=orch_result.get("stop_reason"),
                )

                # Send Claude's reply and store outbound
                reply_text = orch_result.get("reply_text", "")
                if reply_text:
                    await telegram_client.send_message(chat_id, reply_text)
                    _store_outbound(sb, business_id, supabase_user_id, reply_text)
                else:
                    await telegram_client.send_message(chat_id, "Done")
                    _store_outbound(sb, business_id, supabase_user_id, "Done")

            except Exception as e:
                log.error("orchestrator_error", error=str(e), trace_id=str(message_id) if message_id else None)
                fallback_text = f"Received: {text or '[' + modality + ']'}"
                await telegram_client.send_message(chat_id, fallback_text)
                _store_outbound(sb, business_id, supabase_user_id, fallback_text)
        else:
            # Non-text messages (voice/image without caption) — echo
            modality_label = f"[{modality}]" if modality != "text" else ""
            echo = f"Received: {modality_label}"
            await telegram_client.send_message(chat_id, echo)
            _store_outbound(sb, business_id, supabase_user_id, echo)

    except Exception:
        log.exception("Error handling update")


def _build_echo(text: str, modality: str) -> str:
    if modality == "voice":
        return "Received: [voice]"
    elif modality == "image":
        return "Received: [image]"
    else:
        return f"Received: {text}"
