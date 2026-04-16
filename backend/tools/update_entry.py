from tools.registry import register
from db import get_supabase_client
from logger import get_logger

logger = get_logger("tools.update_entry")

ALLOWED_TABLES = {"commitments", "transactions", "entities"}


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
