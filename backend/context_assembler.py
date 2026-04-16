import json
from datetime import datetime
from zoneinfo import ZoneInfo

from cachetools import TTLCache

from db import get_supabase_client
from logger import get_logger

logger = get_logger("context_assembler")

# 5-minute TTL caches keyed by business_id
_staff_cache = TTLCache(maxsize=100, ttl=300)
_catalog_cache = TTLCache(maxsize=100, ttl=300)


async def assemble(business_id: str, session_id: str) -> dict:
    """Assemble context dict for prompt placeholders."""
    supabase = get_supabase_client()
    if supabase is None:
        logger.warning("Supabase client not available for context assembly")
        return _empty_context()

    # 1. Business row (always fresh)
    biz_resp = supabase.table("businesses").select("*").eq("id", str(business_id)).single().execute()
    biz = biz_resp.data

    tz = ZoneInfo(biz.get("timezone") or "Asia/Kolkata")
    now = datetime.now(tz)

    biz_id_str = str(business_id)

    # 2. Staff list (cached 5 min)
    if biz_id_str in _staff_cache:
        staff_list_str = _staff_cache[biz_id_str]
    else:
        try:
            staff_resp = (
                supabase.table("entities")
                .select("display_name, attributes")
                .eq("business_id", biz_id_str)
                .eq("role", "staff")
                .eq("is_active", True)
                .execute()
            )
            staff_rows = staff_resp.data or []
        except Exception as e:
            logger.warning("Failed to query entities for staff", error=str(e))
            staff_rows = []

        if staff_rows:
            lines = []
            for s in staff_rows:
                name = s.get("display_name", "Unknown")
                attrs = s.get("attributes") or {}
                commission = attrs.get("commission_pct")
                if commission is not None:
                    lines.append(f"- {name} ({commission}% commission)")
                else:
                    lines.append(f"- {name}")
            staff_list_str = "\n".join(lines)
        else:
            staff_list_str = "(none yet)"
        _staff_cache[biz_id_str] = staff_list_str

    # 3. Recent customers from v_customer_card view
    try:
        cust_resp = (
            supabase.table("v_customer_card")
            .select("*")
            .eq("business_id", biz_id_str)
            .order("last_visit_at", desc=True, nullsfirst=False)
            .limit(50)
            .execute()
        )
        cust_rows = cust_resp.data or []
    except Exception as e:
        logger.warning("Failed to query v_customer_card", error=str(e))
        cust_rows = []

    if cust_rows:
        lines = []
        for c in cust_rows:
            name = c.get("display_name") or c.get("name") or "Unknown"
            last_visit = c.get("last_visit_at") or c.get("days_since_last")
            if isinstance(last_visit, str) and last_visit:
                try:
                    visit_dt = datetime.fromisoformat(last_visit.replace("Z", "+00:00"))
                    days = (now.replace(tzinfo=None) - visit_dt.replace(tzinfo=None)).days
                    days_str = f"{days}d ago"
                except Exception:
                    days_str = "unknown"
            elif c.get("days_since_last") is not None:
                days_str = f"{c['days_since_last']}d ago"
            else:
                days_str = "never"

            avg_val = c.get("avg_ticket_paise") or c.get("lifetime_value_paise") or 0
            avg_rupees = avg_val // 100 if avg_val else 0
            pending = c.get("pending_balance_paise") or 0
            pending_rupees = pending // 100 if pending else 0

            line = f"- {name} — {days_str}"
            if avg_rupees:
                line += f", ₹{avg_rupees} avg"
            if pending_rupees:
                line += f", ₹{pending_rupees} pending"
            lines.append(line)
        recent_customers_str = "\n".join(lines)
    else:
        recent_customers_str = "(none yet)"

    # 4. Catalog (cached 5 min)
    if biz_id_str in _catalog_cache:
        catalog_str = _catalog_cache[biz_id_str]
    else:
        try:
            cat_resp = (
                supabase.table("catalog_items")
                .select("name, price_paise, duration_minutes, data")
                .eq("business_id", biz_id_str)
                .eq("is_active", True)
                .execute()
            )
            cat_rows = cat_resp.data or []
        except Exception as e:
            logger.warning("Failed to query catalog_items", error=str(e))
            cat_rows = []

        if cat_rows:
            services = []
            products = []
            for item in cat_rows:
                name = item.get("name", "Unknown")
                price = item.get("price_paise", 0)
                price_rupees = price // 100 if price else 0
                duration = item.get("duration_minutes")
                data = item.get("data") or {}
                kind = data.get("kind", "service")

                if duration:
                    entry = f"- {name} ₹{price_rupees} ({duration}m)"
                else:
                    entry = f"- {name} ₹{price_rupees}"

                if kind == "product":
                    products.append(entry)
                else:
                    services.append(entry)

            parts = []
            if services:
                parts.append("Services:\n" + "\n".join(services))
            if products:
                parts.append("Products:\n" + "\n".join(products))
            catalog_str = "\n".join(parts) if parts else "(empty — learn as we go)"
        else:
            catalog_str = "(empty — learn as we go)"
        _catalog_cache[biz_id_str] = catalog_str

    # 5. Today's schedule (always fresh)
    try:
        sched_resp = (
            supabase.table("v_today_schedule")
            .select("*")
            .eq("business_id", biz_id_str)
            .execute()
        )
        sched_rows = sched_resp.data or []
    except Exception as e:
        logger.warning("Failed to query v_today_schedule", error=str(e))
        sched_rows = []

    if sched_rows:
        parts = []
        for s in sched_rows:
            time_str = s.get("scheduled_time") or s.get("scheduled_at", "")
            if isinstance(time_str, str) and "T" in time_str:
                try:
                    t = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
                    time_str = t.strftime("%H:%M")
                except Exception:
                    pass
            name = s.get("customer_name") or s.get("entity_name") or s.get("title") or ""
            service = s.get("service") or s.get("title") or ""
            if name and service:
                parts.append(f"{time_str} {name} ({service})")
            elif name:
                parts.append(f"{time_str} {name}")
            else:
                parts.append(f"{time_str} {service}")
        today_schedule_str = " • ".join(parts)
    else:
        today_schedule_str = "(no appointments today)"

    # 6. Pending context from session_state (always fresh)
    pending_context_str = "(none)"
    if session_id:
        try:
            sess_resp = (
                supabase.table("session_state")
                .select("pending_context, updated_at")
                .eq("session_id", session_id)
                .single()
                .execute()
            )
            if sess_resp.data and sess_resp.data.get("pending_context"):
                pc = sess_resp.data["pending_context"]
                updated_at = sess_resp.data.get("updated_at")
                # Check if stale (>30 min)
                if updated_at:
                    try:
                        from datetime import timezone as tz_utc
                        updated = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
                        age_seconds = (datetime.now(tz_utc.utc) - updated).total_seconds()
                        if age_seconds > 1800:
                            pc = None  # Stale, ignore
                    except Exception:
                        pass
                if pc:
                    if isinstance(pc, dict):
                        pending_context_str = json.dumps(pc, indent=2, ensure_ascii=False)
                    else:
                        pending_context_str = str(pc)
        except Exception as e:
            logger.debug("No session_state found", session_id=session_id, error=str(e))

    # 7. Bot name from config
    config = biz.get("config") or {}
    bot_name = config.get("bot_name") or "Dhandho"

    return {
        "bot_name": bot_name,
        "owner_name": biz.get("owner_name") or "Owner",
        "business_name": biz.get("name") or "Business",
        "archetype": biz.get("archetype") or "general",
        "language_pref": biz.get("language_pref") or "en",
        "timezone": str(tz),
        "now_iso": now.isoformat(),
        "staff_list": staff_list_str,
        "recent_customers": recent_customers_str,
        "catalog_snapshot": catalog_str,
        "today_schedule": today_schedule_str,
        "pending_context": pending_context_str,
    }


def _empty_context() -> dict:
    """Return a context dict with safe defaults when Supabase is unavailable."""
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    return {
        "bot_name": "Dhandho",
        "owner_name": "Owner",
        "business_name": "Business",
        "archetype": "general",
        "language_pref": "en",
        "timezone": "Asia/Kolkata",
        "now_iso": now.isoformat(),
        "staff_list": "(unavailable)",
        "recent_customers": "(unavailable)",
        "catalog_snapshot": "(unavailable)",
        "today_schedule": "(unavailable)",
        "pending_context": "(none)",
    }
