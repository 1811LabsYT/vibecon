import json

from anthropic import AsyncAnthropic

from tools.registry import register
from db import get_supabase_client
from config import settings
from logger import get_logger

logger = get_logger("tools.draft_message")

_client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY or "placeholder-key")


@register("draft_message")
async def draft_message(
    business_id: str,
    source_message_id: str,
    recipient_entity_id: str,
    purpose: str,
    language: str,
    context_hint: str = None,
    related_table: str = None,
    related_id: str = None,
    **_,
) -> dict:
    """Compose a WhatsApp message for the owner to forward."""
    supabase = get_supabase_client()

    # Fetch customer info
    customer_name = "Customer"
    try:
        entity = (
            supabase.table("entities")
            .select("display_name")
            .eq("id", recipient_entity_id)
            .single()
            .execute()
        )
        if entity.data:
            customer_name = entity.data.get("display_name", "Customer")
    except Exception as e:
        logger.warning("draft_entity_fetch_failed", error=str(e))

    # Fetch business name
    biz_name = ""
    try:
        biz = (
            supabase.table("businesses")
            .select("name")
            .eq("id", str(business_id))
            .single()
            .execute()
        )
        if biz.data:
            biz_name = biz.data.get("name", "")
    except Exception as e:
        logger.warning("draft_biz_fetch_failed", error=str(e))

    # Fetch customer history for richer context
    customer_context = ""
    try:
        card = supabase.table("v_customer_card").select("*").eq(
            "entity_id", recipient_entity_id).single().execute()
        if card.data:
            c = card.data
            days = c.get("days_since_last")
            ltv = (c.get("lifetime_value_paise") or 0) // 100
            visits = c.get("completed_count", 0)
            last_svc = c.get("last_service_title") or "unknown"
            customer_context = (
                f"Customer history: {visits} visits, last {days} days ago, "
                f"last service was {last_svc}, lifetime spend Rs{ltv}. "
                f"Preferences: {json.dumps(c.get('attributes', {}))}"
            )
    except Exception:
        pass

    # Generate message
    gen_prompt = (
        f"Write a short WhatsApp {purpose} message in {language} "
        f"from {biz_name} to {customer_name}. "
        f"Context: {context_hint or 'general follow-up'}. "
        f"{customer_context} "
        f"Keep it warm, personal (reference their history if useful), "
        f"under 3 sentences, start with a greeting, no emojis overload."
    )

    try:
        resp = await _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=200,
            messages=[{"role": "user", "content": gen_prompt}],
        )
        body = resp.content[0].text.strip()
    except Exception as e:
        logger.error("draft_message_llm_failed", error=str(e))
        return {"error": f"Message generation failed: {str(e)}"}

    # Store in drafted_messages (table may not exist)
    try:
        row = (
            supabase.table("drafted_messages")
            .insert({
                "business_id": str(business_id),
                "recipient_entity_id": recipient_entity_id,
                "purpose": purpose,
                "language": language,
                "body": body,
                "related_table": related_table,
                "related_id": related_id,
            })
            .execute()
        )
        return {
            "status": "drafted",
            "drafted_message_id": row.data[0]["id"],
            "body": body,
        }
    except Exception as e:
        logger.warning("drafted_messages_insert_failed", error=str(e))
        return {
            "status": "drafted",
            "drafted_message_id": None,
            "body": body,
        }
