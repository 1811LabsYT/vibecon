from datetime import datetime

from tools.registry import register
from db import get_supabase_client
from logger import get_logger

logger = get_logger("tools.get_customer_card")


@register("get_customer_card")
async def get_customer_card(business_id: str, entity_id: str, **_) -> dict:
    """Fetch memory card for a customer."""
    supabase = get_supabase_client()

    try:
        resp = (
            supabase.table("v_customer_card")
            .select("*")
            .eq("entity_id", entity_id)
            .eq("business_id", str(business_id))
            .single()
            .execute()
        )
    except Exception as e:
        logger.warning("customer_card_query_failed", error=str(e), entity_id=entity_id)
        # Fallback: try entities table directly
        try:
            entity = supabase.table("entities").select("*").eq("id", entity_id).single().execute()
            if entity.data:
                return {
                    "status": "found",
                    "display_name": entity.data.get("display_name", "Unknown"),
                    "phone": entity.data.get("phone"),
                    "last_visit": "unknown",
                    "visit_count": 0,
                    "lifetime_value": 0,
                    "pending_balance": 0,
                    "last_service": "—",
                    "birthday_note": None,
                    "attributes": entity.data.get("attributes", {}),
                }
        except Exception:
            pass
        return {"status": "not_found"}

    if not resp.data:
        return {"status": "not_found"}

    card = resp.data

    days = card.get("days_since_last")
    days_str = f"{days}d ago" if days is not None else "first visit"
    ltv = (card.get("lifetime_value_paise") or 0) // 100
    pending = (card.get("pending_balance_paise") or 0) // 100
    visits = card.get("completed_count") or 0
    last_svc = card.get("last_service_title") or "—"

    attributes = card.get("attributes") or {}
    bday = attributes.get("birthday")
    bday_note = None
    if bday:
        try:
            bd = datetime.strptime(bday, "%Y-%m-%d").replace(year=datetime.now().year)
            delta = (bd - datetime.now()).days
            if 0 <= delta <= 14:
                bday_note = f"Birthday in {delta} days!"
        except Exception:
            pass

    return {
        "status": "found",
        "display_name": card.get("display_name", "Unknown"),
        "phone": card.get("phone"),
        "last_visit": days_str,
        "visit_count": visits,
        "lifetime_value": ltv,
        "pending_balance": pending,
        "last_service": last_svc,
        "birthday_note": bday_note,
        "attributes": attributes,
    }
