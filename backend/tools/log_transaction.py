from datetime import datetime
from zoneinfo import ZoneInfo

from tools.registry import register
from db import get_supabase_client
from logger import get_logger

logger = get_logger("tools.log_transaction")


@register("log_transaction")
async def log_transaction(
    business_id: str,
    source_message_id: str,
    direction: str,
    amount_paise: int,
    session_id: str = "",
    method: str = None,
    occurred_at: str = None,
    entity_id: str = None,
    commitment_id: str = None,
    category: str = None,
    is_advance: bool = False,
    is_refund: bool = False,
    data: dict = None,
    **_,
) -> dict:
    """Record money in or out."""
    supabase = get_supabase_client()
    now_ist = datetime.now(tz=ZoneInfo("Asia/Kolkata")).isoformat()

    # Idempotency check
    try:
        existing = supabase.table("transactions").select("id").eq(
            "source_message_id", str(source_message_id)).eq(
            "business_id", str(business_id)).execute()
        if existing.data:
            return {"id": existing.data[0]["id"], "status": "already_exists"}
    except Exception:
        pass

    # Validate amount
    if not amount_paise or amount_paise <= 0:
        return {"error": "invalid_amount", "message": f"Amount must be positive. Got: {amount_paise}"}

    # Timezone fix for occurred_at
    if occurred_at and isinstance(occurred_at, str):
        if "+" not in occurred_at and "Z" not in occurred_at:
            occurred_at = occurred_at + "+05:30"

    row = {
        "business_id": str(business_id),
        "direction": direction,
        "amount_paise": amount_paise,
        "method": method,
        "occurred_at": occurred_at or now_ist,
        "entity_id": entity_id,
        "commitment_id": commitment_id,
        "category": category,
        "is_advance": is_advance,
        "is_refund": is_refund,
        "data": data or {},
        "source_message_id": str(source_message_id),
    }

    # Remove None values to let DB defaults apply
    row = {k: v for k, v in row.items() if v is not None}

    logger.info("log_transaction", direction=direction, amount_paise=amount_paise,
                method=method, entity_id=entity_id, business_id=business_id)

    res = supabase.table("transactions").insert(row).execute()
    new_id = res.data[0]["id"]

    # Try enrichment RPC
    try:
        supabase.rpc("update_enrichment_status_transaction", {"p_id": new_id}).execute()
    except Exception as e:
        logger.warning("enrichment_rpc_failed", error=str(e), transaction_id=new_id)

    # Insert confirmation row
    try:
        supabase.table("confirmations").insert({
            "business_id": str(business_id),
            "source_message_id": str(source_message_id),
            "target_table": "transactions",
            "target_id": new_id,
            "state": "auto_confirmed",
        }).execute()
    except Exception as e:
        logger.warning("confirmation_insert_failed", error=str(e))

    # Insert event row
    try:
        supabase.table("events").insert({
            "business_id": str(business_id),
            "actor_kind": "bot",
            "action": "create",
            "target_table": "transactions",
            "target_id": new_id,
            "diff": {"after": row},
            "source_message_id": str(source_message_id),
        }).execute()
    except Exception as e:
        logger.warning("event_insert_failed", error=str(e))

    # Re-read final row
    try:
        final = supabase.table("transactions").select("*").eq("id", new_id).single().execute()
        return {
            "id": new_id,
            "needs_enrichment": final.data.get("needs_enrichment", False),
            "missing_fields": final.data.get("missing_fields", []),
        }
    except Exception:
        return {"id": new_id}
