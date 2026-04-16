import json
from datetime import datetime, timezone

from db import get_supabase_client
from logger import get_logger
import telegram_client
import orchestrator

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

        # Insert message record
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
                )

                log.info(
                    "orchestrator_result",
                    trace_id=str(message_id),
                    tool_calls=orch_result["tool_calls"],
                    reply_text=orch_result["reply_text"],
                    stop_reason=orch_result["stop_reason"],
                    usage=orch_result["usage"],
                )

                # Build dev-debug reply
                debug_parts = []
                if orch_result["tool_calls"]:
                    debug_parts.append("Planned tool calls:")
                    for tc in orch_result["tool_calls"]:
                        input_str = json.dumps(tc["input"], ensure_ascii=False)[:200]
                        debug_parts.append(f"- {tc['name']}({input_str})")
                if orch_result["reply_text"]:
                    debug_parts.append(f"\nReply text: {orch_result['reply_text']}")

                debug_message = "\n".join(debug_parts) if debug_parts else "No tool calls or reply from orchestrator."
                await telegram_client.send_message(chat_id, debug_message)

            except Exception as e:
                log.error("orchestrator_error", error=str(e), trace_id=str(message_id) if message_id else None)
                # Fall back to echo reply on orchestrator failure
                await telegram_client.send_message(chat_id, f"Received: {text}")
        else:
            # Non-text messages (voice/image without caption) — echo
            modality_label = f"[{modality}]" if modality != "text" else ""
            await telegram_client.send_message(chat_id, f"Received: {modality_label}")

    except Exception:
        log.exception("Error handling update")


def _build_echo(text: str, modality: str) -> str:
    if modality == "voice":
        return "Received: [voice]"
    elif modality == "image":
        return "Received: [image]"
    else:
        return f"Received: {text}"
