from tools.registry import register
from db import get_supabase_client
from logger import get_logger

logger = get_logger("tools.update_entry")

ALLOWED_TABLES = {"commitments", "transactions", "entities"}

ALLOWED_FIELDS = {
    "commitments": {
        "status", "title", "entity_id", "assignee_id",
        "scheduled_at", "duration_minutes",
        "quoted_amount_paise", "data", "cancelled_at", "completed_at",
    },
    "transactions": {
        "direction", "amount_paise", "method", "entity_id",
        "commitment_id", "category", "is_advance", "is_refund",
        "data", "status", "voided_at", "void_reason",
    },
    "entities": {
        "display_name", "normalized_name", "phone",
        "alt_names", "attributes", "role", "is_active",
    },
}


@register("update_entry")
async def update_entry(
    business_id: str,
    source_message_id: str,
    target_table: str,
    target_id: str,
    changes: dict,
    **_,
) -> dict:
    """Correct an existing commitment, transaction, or entity."""
    supabase = get_supabase_client()

    if target_table not in ALLOWED_TABLES:
        return {"error": f"invalid target_table: {target_table}"}

    # Field whitelist check
    allowed = ALLOWED_FIELDS.get(target_table, set())
    blocked = set(changes.keys()) - allowed
    if blocked:
        return {"error": "blocked_fields", "message": f"Cannot update: {blocked}", "allowed": list(allowed)}

    # Fetch before state
    try:
        before = supabase.table(target_table).select("*").eq("id", target_id).single().execute()
        if not before.data:
            return {"error": "row not found"}
    except Exception as e:
        return {"error": f"fetch failed: {str(e)}"}

    # Apply changes
    try:
        supabase.table(target_table).update(changes).eq("id", target_id).execute()
    except Exception as e:
        return {"error": f"update failed: {str(e)}"}

    # Recompute enrichment if applicable
    try:
        if target_table == "commitments":
            supabase.rpc("update_enrichment_status_commitment", {"p_id": target_id}).execute()
        elif target_table == "transactions":
            supabase.rpc("update_enrichment_status_transaction", {"p_id": target_id}).execute()
    except Exception as e:
        logger.warning("enrichment_rpc_failed", error=str(e))

    # Write event
    try:
        supabase.table("events").insert({
            "business_id": str(business_id),
            "actor_kind": "bot",
            "action": "update",
            "target_table": target_table,
            "target_id": target_id,
            "diff": {
                "before": {k: before.data.get(k) for k in changes},
                "after": changes,
            },
            "source_message_id": str(source_message_id),
        }).execute()
    except Exception as e:
        logger.warning("event_insert_failed", error=str(e))

    logger.info("update_entry", target_table=target_table, target_id=target_id, changes=changes)
    return {"status": "updated", "id": target_id}
