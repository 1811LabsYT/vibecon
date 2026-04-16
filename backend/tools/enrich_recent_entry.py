from tools.registry import register
from db import get_supabase_client
from logger import get_logger

logger = get_logger("tools.enrich_recent_entry")


@register("enrich_recent_entry")
async def enrich_recent_entry(
    business_id: str,
    entity_id: str,
    type: str,
    amount_hint_paise: int = None,
    kind_hint: str = None,
    within_hours: int = 24,
    **_,
) -> dict:
    """Attach an entity to a recent unknown-counterparty entry."""
    supabase = get_supabase_client()

    # Percentage-based amount range
    if amount_hint_paise:
        margin = max(int(amount_hint_paise * 0.2), 5000)  # at least 50 rupees
        amount_min = amount_hint_paise - margin
        amount_max = amount_hint_paise + margin
    else:
        amount_min = None
        amount_max = None

    try:
        if type == "transaction":
            result = supabase.rpc("attach_entity_to_recent_txn", {
                "p_business_id": str(business_id),
                "p_entity_id": entity_id,
                "p_amount_min": amount_min,
                "p_amount_max": amount_max,
                "p_within_hours": within_hours,
            }).execute()
        else:
            result = supabase.rpc("attach_entity_to_recent_commitment", {
                "p_business_id": str(business_id),
                "p_entity_id": entity_id,
                "p_kind": kind_hint,
                "p_within_hours": within_hours,
            }).execute()

        matched_id = result.data
        if matched_id:
            return {"status": "attached", "id": matched_id}
        return {"status": "no_match", "message": "No recent unknown entry found"}
    except Exception as e:
        logger.warning("enrich_recent_entry_failed", error=str(e))
        return {"error": f"Enrichment failed: {str(e)}. RPC may not exist yet."}
