import asyncio
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from cachetools import TTLCache

from db import get_supabase_client
from logger import get_logger
import telegram_client
import orchestrator
import cards
import media
import asr
import vision

log = get_logger("handlers")

# Module-level dedup cache
_processed_messages = TTLCache(maxsize=10000, ttl=300)  # 5 min window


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


def _update_media_meta(sb, message_id, bucket, storage_path, extra_meta: dict):
    """Update message row with storage info and media metadata."""
    if not message_id:
        return
    update = {}
    if bucket:
        update["storage_bucket"] = bucket
    if storage_path:
        update["storage_path"] = storage_path
    if extra_meta:
        update["media_meta"] = extra_meta
    if update:
        try:
            sb.table("messages").update(update).eq("id", message_id).execute()
        except Exception as e:
            log.warning("media_meta_update_failed", error=str(e))


async def _send_cards(sb, chat_id, business_id, supabase_user_id, tool_results):
    """Send inline keyboard cards for tool results."""
    for tr in tool_results:
        tool_name = tr.get("tool")
        tool_result = tr.get("result", {})

        try:
            if tool_name == "log_commitment" and tool_result.get("id"):
                cmt_resp = sb.table("commitments").select("*").eq(
                    "id", tool_result["id"]).single().execute()
                if cmt_resp.data:
                    entity = None
                    if cmt_resp.data.get("entity_id"):
                        try:
                            ent_resp = sb.table("entities").select("*").eq(
                                "id", cmt_resp.data["entity_id"]).single().execute()
                            entity = ent_resp.data
                        except Exception:
                            pass
                    assignee = None
                    if cmt_resp.data.get("assignee_id"):
                        try:
                            asn_resp = sb.table("entities").select("*").eq(
                                "id", cmt_resp.data["assignee_id"]).single().execute()
                            assignee = asn_resp.data
                        except Exception:
                            pass
                    text, kb = cards.format_commitment_card(cmt_resp.data, entity, assignee)
                    await telegram_client.send_card(chat_id, text, kb)
                    _store_outbound(sb, business_id, supabase_user_id, text)

            elif tool_name == "log_transaction" and tool_result.get("id"):
                txn_resp = sb.table("transactions").select("*").eq(
                    "id", tool_result["id"]).single().execute()
                if txn_resp.data:
                    entity = None
                    if txn_resp.data.get("entity_id"):
                        try:
                            ent_resp = sb.table("entities").select("*").eq(
                                "id", txn_resp.data["entity_id"]).single().execute()
                            entity = ent_resp.data
                        except Exception:
                            pass
                    text, kb = cards.format_transaction_card(txn_resp.data, entity)
                    await telegram_client.send_card(chat_id, text, kb)
                    _store_outbound(sb, business_id, supabase_user_id, text)

            elif tool_name == "draft_message" and tool_result.get("body"):
                recipient_name = None
                draft_id = tool_result.get("drafted_message_id", "")
                if draft_id:
                    try:
                        draft_resp = sb.table("drafted_messages").select(
                            "recipient_entity_id").eq("id", draft_id).single().execute()
                        if draft_resp.data and draft_resp.data.get("recipient_entity_id"):
                            ent_resp = sb.table("entities").select("display_name").eq(
                                "id", draft_resp.data["recipient_entity_id"]).single().execute()
                            if ent_resp.data:
                                recipient_name = ent_resp.data["display_name"]
                    except Exception:
                        pass
                text, kb = cards.format_draft_card(tool_result["body"], str(draft_id), recipient_name)
                await telegram_client.send_card(chat_id, text, kb)
                _store_outbound(sb, business_id, supabase_user_id, text)

            elif tool_name == "generate_image":
                if tool_result.get("signed_url"):
                    draft_id = str(tool_result.get("drafted_message_id", ""))[:30]
                    keyboard = [
                        [{"text": "Download", "callback_data": f"dr:cp:{draft_id}"},
                         {"text": "Discard", "callback_data": f"dr:dl:{draft_id}"}],
                    ]
                    await telegram_client.send_photo(
                        chat_id,
                        tool_result["signed_url"],
                        caption=f"{tool_result.get('occasion', 'Image')} — ready for WhatsApp Status!",
                        inline_keyboard=keyboard)
                elif tool_result.get("error"):
                    await telegram_client.send_message(
                        chat_id,
                        "Image banane mein issue aaya. Please thoda alag bolke try karein.")

        except Exception as e:
            log.warning("card_send_failed", tool=tool_name, error=str(e))


async def _keep_typing(chat_id: int, stop_event: asyncio.Event):
    """Refresh typing indicator every 4 seconds until stopped."""
    while not stop_event.is_set():
        try:
            await telegram_client.send_typing(chat_id)
        except Exception:
            pass
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=4)
            break
        except asyncio.TimeoutError:
            continue


async def handle_update(update_dict: dict) -> None:
    try:
        message = update_dict.get("message")
        if not message:
            log.warning("Update has no message field", update_id=update_dict.get("update_id"))
            return

        # Dedup check
        tg_message_id = str(message.get("message_id", ""))
        tg_chat_id = str(message.get("chat", {}).get("id", ""))
        dedup_key = f"{tg_chat_id}:{tg_message_id}"

        if dedup_key in _processed_messages:
            log.info("duplicate_message_skipped", dedup_key=dedup_key)
            return
        _processed_messages[dedup_key] = True

        user_obj = message.get("from", {})
        user_id = user_obj.get("id")
        chat_id = message.get("chat", {}).get("id")

        if not user_id or not chat_id:
            log.warning("Missing user_id or chat_id in update")
            return

        # Immediately show typing indicator
        try:
            await telegram_client.send_typing(chat_id)
        except Exception:
            pass

        text = message.get("text", "")
        caption = message.get("caption", "")
        voice = message.get("voice")
        photo = message.get("photo")

        if text:
            modality = "text"
        elif voice:
            modality = "voice"
        elif photo:
            modality = "image"
        else:
            modality = "text"

        log.info("Processing update", telegram_user_id=user_id, chat_id=chat_id, modality=modality)

        sb = get_supabase_client()
        if sb is None:
            log.warning("Supabase client not available")
            await telegram_client.send_message(chat_id, _build_echo(text, modality))
            return

        result = sb.table("users").select("*").eq("telegram_id", str(user_id)).execute()
        if not result.data:
            log.warning("User not found in Supabase", telegram_id=str(user_id))
            return

        user_record = result.data[0]
        business_id = user_record.get("business_id")
        supabase_user_id = user_record.get("id")

        # Insert inbound message
        now_utc = datetime.now(timezone.utc).isoformat()
        insert_payload = {
            "business_id": business_id,
            "user_id": supabase_user_id,
            "channel": "telegram",
            "modality": modality,
            "direction": "inbound",
            "raw_text": text if text else None,
            "received_at": now_utc,
        }
        insert_result = sb.table("messages").insert(insert_payload).execute()
        message_id = insert_result.data[0]["id"] if insert_result.data else None
        log.info("Message inserted", message_id=message_id, modality=modality)

        # ---------- VOICE ----------
        if modality == "voice" and voice:
            file_id = voice["file_id"]
            duration = voice.get("duration", 0)

            # Show "recording audio..." while downloading/transcribing
            try:
                await telegram_client.send_recording(chat_id)
            except Exception:
                pass

            # Download
            try:
                file_bytes, _file_path = await media.download_telegram_file(file_id)
                log.info("voice_downloaded", size=len(file_bytes), duration=duration)
            except Exception as e:
                log.error("voice_download_failed", error=str(e), error_type=type(e).__name__)
                await telegram_client.send_message(chat_id, "Voice download fail hua — please phir se bhejein")
                _store_outbound(sb, business_id, supabase_user_id, "Voice download fail hua — please phir se bhejein")
                return

            # Refresh recording indicator before ASR
            try:
                await telegram_client.send_recording(chat_id)
            except Exception:
                pass

            # Upload to storage (don't block on failure)
            try:
                storage_bucket, storage_path = await media.upload_to_storage(
                    str(business_id), str(message_id), file_bytes, "voice", "ogg")
            except Exception as e:
                log.error("voice_upload_failed", error=str(e))
                storage_bucket, storage_path = None, None

            # Transcribe — look up business language pref
            try:
                biz_resp = sb.table("businesses").select("language_pref").eq(
                    "id", str(business_id)).single().execute()
                lang_hint = biz_resp.data.get("language_pref", "hi-en") if biz_resp.data else "hi-en"
            except Exception:
                lang_hint = "hi-en"

            asr_result = await asr.transcribe(file_bytes, lang_hint)
            processed_text = asr_result.get("text", "")

            # Update message row with media metadata
            _update_media_meta(sb, message_id, storage_bucket, storage_path, {
                "duration_s": duration,
                "asr_confidence": asr_result.get("confidence", 0),
                "detected_language": asr_result.get("detected_language"),
            })

            if not processed_text:
                await telegram_client.send_message(
                    chat_id,
                    "Voice note samajh nahi aaya. Thoda clearly bolke phir bhejein, ya text mein likh dein.")
                _store_outbound(sb, business_id, supabase_user_id,
                                "Voice note samajh nahi aaya. Thoda clearly bolke phir bhejein, ya text mein likh dein.")
                return

            # Update raw_text in message row with transcript
            try:
                sb.table("messages").update({"raw_text": processed_text}).eq("id", message_id).execute()
            except Exception as e:
                log.warning("transcript_update_failed", error=str(e))

            user_text = processed_text
            log.info("voice_transcribed", text_preview=processed_text[:100])

            # Switch to "typing..." before orchestrator
            try:
                await telegram_client.send_typing(chat_id)
            except Exception:
                pass

        # ---------- PHOTO ----------
        elif modality == "image" and photo:
            # Telegram sends array of sizes; pick the largest
            largest_photo = max(photo, key=lambda p: p.get("file_size", 0))
            file_id = largest_photo.get("file_id", "")
            ext = "jpg"

            # Show "uploading photo..." during vision processing
            try:
                await telegram_client.send_uploading_photo(chat_id)
            except Exception:
                pass

            try:
                file_bytes, file_path = await media.download_telegram_file(file_id)
                log.info("photo_downloaded", size=len(file_bytes))

                # Parallel: upload + vision analysis
                upload_coro = media.upload_to_storage(
                    str(business_id), str(message_id), file_bytes, "photo", ext
                )
                vision_coro = vision.extract_from_image(file_bytes)
                (bucket, storage_path), vision_result = await asyncio.gather(
                    upload_coro, vision_coro
                )

                _update_media_meta(sb, message_id, bucket, storage_path, {
                    "vision_type": vision_result.get("type"),
                })

                # Build processed text for orchestrator
                description = vision_result.get("description", "")
                ocr_text = vision_result.get("ocr_text", "")
                extracted = vision_result.get("extracted", {})
                img_type = vision_result.get("type", "other")

                parts = []
                if caption:
                    parts.append(f"User caption: {caption}")
                parts.append(f"[Image: {img_type}] {description}")
                if ocr_text:
                    parts.append(f"OCR text: {ocr_text}")
                if extracted:
                    parts.append(f"Extracted data: {json.dumps(extracted, ensure_ascii=False)}")

                user_text = "\n".join(parts)
                log.info("photo_analyzed", img_type=img_type, text_preview=user_text[:200])

            except Exception as e:
                log.error("photo_processing_failed", error=str(e))
                user_text = caption or "[Image received but could not be processed]"

            # Switch to "typing..." before orchestrator
            try:
                await telegram_client.send_typing(chat_id)
            except Exception:
                pass

        # ---------- TEXT ----------
        else:
            user_text = text or caption or ""

        # ---------- ORCHESTRATOR ----------
        if user_text:
            # Send contextual placeholder
            placeholder_msg_id = None
            try:
                if modality == "voice":
                    placeholder = await telegram_client.send_message(chat_id, "...")
                elif modality == "image":
                    placeholder = await telegram_client.send_message(chat_id, "...")
                else:
                    placeholder = await telegram_client.send_message(chat_id, "...")

                if isinstance(placeholder, dict) and "result" in placeholder:
                    placeholder_msg_id = placeholder["result"]["message_id"]
                elif isinstance(placeholder, dict) and "message_id" in placeholder:
                    placeholder_msg_id = placeholder["message_id"]
            except Exception as e:
                log.warning("placeholder_send_failed", error=str(e))

            try:
                session_id = f"tg_{chat_id}"
                stop_typing = asyncio.Event()
                typing_task = asyncio.create_task(_keep_typing(chat_id, stop_typing))
                try:
                    orch_result = await orchestrator.run(
                        business_id=str(business_id),
                        session_id=session_id,
                        user_message_text=user_text,
                        source_message_id=str(message_id),
                    )
                finally:
                    stop_typing.set()
                    typing_task.cancel()
                    try:
                        await typing_task
                    except asyncio.CancelledError:
                        pass

                log.info("orchestrator_result",
                         trace_id=str(message_id),
                         reply_text_preview=orch_result.get("reply_text", "")[:200],
                         tool_count=len(orch_result.get("tool_results", [])),
                         turns=orch_result.get("turns", 0),
                         stop_reason=orch_result.get("stop_reason"))

                reply_text = orch_result.get("reply_text", "")
                if reply_text:
                    if placeholder_msg_id:
                        try:
                            await telegram_client.edit_message(chat_id, placeholder_msg_id, reply_text)
                        except Exception:
                            try:
                                await telegram_client.delete_message(chat_id, placeholder_msg_id)
                            except Exception:
                                pass
                            await telegram_client.send_message(chat_id, reply_text)
                    else:
                        await telegram_client.send_message(chat_id, reply_text)
                    _store_outbound(sb, business_id, supabase_user_id, reply_text)
                else:
                    if placeholder_msg_id:
                        try:
                            await telegram_client.edit_message(chat_id, placeholder_msg_id, "Done")
                        except Exception:
                            try:
                                await telegram_client.delete_message(chat_id, placeholder_msg_id)
                            except Exception:
                                pass
                            await telegram_client.send_message(chat_id, "Done")
                    else:
                        await telegram_client.send_message(chat_id, "Done")
                    _store_outbound(sb, business_id, supabase_user_id, "Done")

                await _send_cards(sb, chat_id, business_id, supabase_user_id,
                                  orch_result.get("tool_results", []))

            except Exception as e:
                log.error("orchestrator_error", error=str(e),
                          trace_id=str(message_id) if message_id else None)
                fallback_text = f"Received: {user_text[:100]}" if user_text else "Message received"
                if placeholder_msg_id:
                    try:
                        await telegram_client.edit_message(chat_id, placeholder_msg_id, fallback_text)
                    except Exception:
                        try:
                            await telegram_client.delete_message(chat_id, placeholder_msg_id)
                        except Exception:
                            pass
                        await telegram_client.send_message(chat_id, fallback_text)
                else:
                    await telegram_client.send_message(chat_id, fallback_text)
                _store_outbound(sb, business_id, supabase_user_id, fallback_text)
        else:
            modality_label = f"[{modality}]" if modality != "text" else ""
            echo = f"Received: {modality_label}"
            await telegram_client.send_message(chat_id, echo)
            _store_outbound(sb, business_id, supabase_user_id, echo)

    except Exception:
        log.exception("Error handling update")


async def handle_callback(callback_query: dict):
    """Handle inline keyboard button presses."""
    data = callback_query.get("data", "")
    chat_id = callback_query["message"]["chat"]["id"]
    message_id = callback_query["message"]["message_id"]
    cq_id = callback_query["id"]

    sb = get_supabase_client()
    parts = data.split(":")

    try:
        # --- Confirmation cards: cfm:{c|t}:{ok|ed|xx|bk}:{uuid} ---
        if parts[0] == "cfm" and len(parts) >= 4:
            target_type = parts[1]
            action = parts[2]
            target_id = parts[3]
            table = "commitments" if target_type == "c" else "transactions"

            if action == "ok":
                try:
                    sb.table("confirmations").update({
                        "state": "confirmed",
                        "acted_at": datetime.now(tz=ZoneInfo("Asia/Kolkata")).isoformat(),
                    }).eq("target_table", table).eq("target_id", target_id).execute()
                except Exception as e:
                    log.warning("confirmation_update_failed", error=str(e))

                original_text = callback_query["message"].get("text", "")
                await telegram_client.edit_message(chat_id, message_id,
                                                   original_text + "\n\n✅ *Confirmed*", [])
                await telegram_client.answer_callback(cq_id, "Confirmed ✓")

            elif action == "xx":
                try:
                    sb.table("confirmations").update({
                        "state": "rejected",
                        "acted_at": datetime.now(tz=ZoneInfo("Asia/Kolkata")).isoformat(),
                    }).eq("target_table", table).eq("target_id", target_id).execute()
                except Exception as e:
                    log.warning("confirmation_update_failed", error=str(e))

                try:
                    if table == "commitments":
                        sb.table("commitments").update({"status": "cancelled"}).eq("id", target_id).execute()
                    else:
                        sb.table("transactions").update({"status": "voided"}).eq("id", target_id).execute()
                except Exception as e:
                    log.warning("cancel_update_failed", error=str(e))

                await telegram_client.edit_message(
                    chat_id, message_id,
                    callback_query["message"].get("text", "") + "\n\n❌ *Cancelled*", [])
                await telegram_client.answer_callback(cq_id, "Cancelled")

            elif action == "ed":
                text, kb = cards.format_edit_submenu(target_type, target_id)
                await telegram_client.edit_message(chat_id, message_id, text, kb)
                await telegram_client.answer_callback(cq_id)

            elif action == "bk":
                try:
                    row = sb.table(table).select("*").eq("id", target_id).single().execute()
                    entity = None
                    if row.data and row.data.get("entity_id"):
                        ent = sb.table("entities").select("*").eq(
                            "id", row.data["entity_id"]).single().execute()
                        entity = ent.data if ent else None
                    if target_type == "c":
                        text, kb = cards.format_commitment_card(row.data, entity)
                    else:
                        text, kb = cards.format_transaction_card(row.data, entity)
                    await telegram_client.edit_message(chat_id, message_id, text, kb)
                except Exception as e:
                    log.warning("back_render_failed", error=str(e))
                await telegram_client.answer_callback(cq_id)

        # --- Edit field: ed:{c|t}:{uuid}:{field_key} ---
        elif parts[0] == "ed" and len(parts) >= 4:
            target_type = parts[1]
            target_id = parts[2]
            field_key = parts[3]

            # Map abbreviated keys to DB column names and options
            FIELD_OPTIONS = {
                "mthd": ("method", ["cash", "upi", "card", "khata"]),
                "cat": ("category", ["service", "stock", "rent", "salary", "advance", "other"]),
            }

            if field_key in FIELD_OPTIONS:
                db_field, options = FIELD_OPTIONS[field_key]
                kb = [[{"text": v, "callback_data": f"sv:{target_type}:{target_id}:{db_field}:{v}"}]
                      for v in options]
                await telegram_client.edit_message(chat_id, message_id, f"Select {db_field}:", kb)
            else:
                field_labels = {"cust": "customer", "amt": "amount", "staff": "staff",
                                "svc": "service", "date": "date"}
                label = field_labels.get(field_key, field_key)
                await telegram_client.edit_message(chat_id, message_id,
                                                   f"Naya {label} batayein (type karke bhejein):", [])
            await telegram_client.answer_callback(cq_id)

        # --- Set value: sv:{c|t}:{uuid}:{field}:{value} ---
        elif parts[0] == "sv" and len(parts) >= 5:
            target_type = parts[1]
            target_id = parts[2]
            field = parts[3]
            value = parts[4]
            table = "commitments" if target_type == "c" else "transactions"

            try:
                sb.table(table).update({field: value}).eq("id", target_id).execute()
            except Exception as e:
                log.warning("setval_update_failed", error=str(e))

            try:
                row = sb.table(table).select("business_id").eq("id", target_id).single().execute()
                if row.data:
                    sb.table("events").insert({
                        "business_id": row.data["business_id"],
                        "actor_kind": "user",
                        "action": "update",
                        "target_table": table,
                        "target_id": target_id,
                        "diff": {"after": {field: value}},
                    }).execute()
            except Exception as e:
                log.warning("event_insert_failed", error=str(e))

            # Re-render card
            try:
                row = sb.table(table).select("*").eq("id", target_id).single().execute()
                entity = None
                if row.data and row.data.get("entity_id"):
                    ent = sb.table("entities").select("*").eq(
                        "id", row.data["entity_id"]).single().execute()
                    entity = ent.data if ent else None
                if target_type == "c":
                    text, kb = cards.format_commitment_card(row.data, entity)
                else:
                    text, kb = cards.format_transaction_card(row.data, entity)
                await telegram_client.edit_message(chat_id, message_id, text, kb)
            except Exception as e:
                log.warning("rerender_card_failed", error=str(e))

            await telegram_client.answer_callback(cq_id, f"{field} updated ✓")

        # --- Draft buttons: dr:{cp|ed|st|dl}:{uuid} ---
        elif parts[0] == "dr" and len(parts) >= 3:
            action = parts[1]
            draft_id = parts[2]

            if action == "cp":
                try:
                    draft = sb.table("drafted_messages").select("body").eq(
                        "id", draft_id).single().execute()
                    if draft.data:
                        await telegram_client.send_message(chat_id, draft.data["body"])
                        sb.table("drafted_messages").update({
                            "copied_at": datetime.now(tz=ZoneInfo("Asia/Kolkata")).isoformat(),
                        }).eq("id", draft_id).execute()
                except Exception as e:
                    log.warning("draft_copy_failed", error=str(e))
                await telegram_client.answer_callback(cq_id, "Copy from above ☝️")

            elif action == "st":
                try:
                    sb.table("drafted_messages").update({
                        "marked_sent_at": datetime.now(tz=ZoneInfo("Asia/Kolkata")).isoformat(),
                    }).eq("id", draft_id).execute()
                except Exception as e:
                    log.warning("draft_sent_update_failed", error=str(e))
                await telegram_client.edit_message(
                    chat_id, message_id,
                    callback_query["message"].get("text", "") + "\n\n✅ *Sent*", [])
                await telegram_client.answer_callback(cq_id, "Marked as sent ✓")

            elif action == "dl":
                await telegram_client.edit_message(chat_id, message_id, "~Draft discarded~", [])
                await telegram_client.answer_callback(cq_id, "Discarded")

        else:
            await telegram_client.answer_callback(cq_id, "Unknown action")

    except Exception as e:
        log.error("callback_handler_error", error=str(e), data=data)
        try:
            await telegram_client.answer_callback(cq_id, "Error occurred")
        except Exception:
            pass


def _build_echo(text: str, modality: str) -> str:
    if modality == "voice":
        return "Received: [voice]"
    elif modality == "image":
        return "Received: [image]"
    return f"Received: {text}"
