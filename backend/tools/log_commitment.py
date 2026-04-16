from datetime import datetime
from zoneinfo import ZoneInfo

from tools.registry import register
from db import get_supabase_client
from logger import get_logger

logger = get_logger("tools.log_commitment")


@register("log_commitment")
async def log_commitment(
    business_id: str,
    source_message_id: str,
    kind: str,
    title: str,
    session_id: str = "",
    status: str = "pending",
    entity_id: str = None,
    assignee_id: str = None,
    scheduled_at: str = None,
    completed_at: str = None,
    duration_minutes: int = None,
    quoted_amount_paise: int = None,
    data: dict = None,
    parent_id: str = None,
    **_,
) -> dict:
    """Create an appointment, order, reminder, follow-up, or task."""
    supabase = get_supabase_client()
    now_ist = datetime.now(tz=ZoneInfo("Asia/Kolkata")).isoformat()

    # Idempotency: check if already processed this message
    try:
        existing = supabase.table("commitments").select("id").eq(
            "source_message_id", str(source_message_id)).eq(
            "business_id", str(business_id)).execute()
        if existing.data:
            return {"id": existing.data[0]["id"], "status": "already_exists",
                    "needs_enrichment": False, "missing_fields": []}
    except Exception:
        pass

    # Force IST on timestamps if no timezone
    if scheduled_at and isinstance(scheduled_at, str):
        if "+" not in scheduled_at and "Z" not in scheduled_at:
            scheduled_at = scheduled_at + "+05:30"
    if completed_at and isinstance(completed_at, str):
        if "+" not in completed_at and "Z" not in completed_at:
            completed_at = completed_at + "+05:30"

    row = {
        "business_id": str(business_id),
        "kind": kind,
        "status": status,
        "title": title,
        "entity_id": entity_id,
        "assignee_id": assignee_id,
        "scheduled_at": scheduled_at,
        "completed_at": completed_at,
        "duration_minutes": duration_minutes,
        "quoted_amount_paise": quoted_amount_paise,
        "data": data or {},
        "parent_id": parent_id,
        "source_message_id": str(source_message_id),
    }

    # If status='done' and no completed_at, set to now
    if status == "done" and not completed_at:
        row["completed_at"] = now_ist
    if status == "done" and not scheduled_at:
        row["scheduled_at"] = row.get("completed_at") or now_ist

    # Remove None values to let DB defaults apply
    row = {k: v for k, v in row.items() if v is not None}

    logger.info("log_commitment", kind=kind, title=title, status=status,
                entity_id=entity_id, business_id=business_id)

    res = supabase.table("commitments").insert(row).execute()
    new_id = res.data[0]["id"]

    # Try enrichment RPC (may not exist yet)
    try:
        supabase.rpc("update_enrichment_status_commitment", {"p_id": new_id}).execute()
    except Exception as e:
        logger.warning("enrichment_rpc_failed", error=str(e), commitment_id=new_id)

    # Insert confirmation row
    try:
        supabase.table("confirmations").insert({
            "business_id": str(business_id),
            "source_message_id": str(source_message_id),
            "target_table": "commitments",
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
            "target_table": "commitments",
            "target_id": new_id,
            "diff": {"after": row},
            "source_message_id": str(source_message_id),
        }).execute()
    except Exception as e:
        logger.warning("event_insert_failed", error=str(e))

    # Re-read final row
    try:
        final = supabase.table("commitments").select("*").eq("id", new_id).single().execute()
        return {
            "id": new_id,
            "needs_enrichment": final.data.get("needs_enrichment", False),
            "missing_fields": final.data.get("missing_fields", []),
            "balance_paise": final.data.get("balance_paise", 0),
        }
    except Exception:
        return {"id": new_id}
