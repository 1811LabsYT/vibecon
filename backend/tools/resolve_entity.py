import re

from rapidfuzz import fuzz

from tools.registry import register
from db import get_supabase_client
from logger import get_logger

logger = get_logger("tools.resolve_entity")

HONORIFICS = re.compile(
    r"\b(ben|ji|bhai|bhen|sir|madam|aunty|uncle|didi|bhaiya|saab|sahab|ma'am|maam)\b",
    re.IGNORECASE,
)


def _normalize(raw_name: str) -> str:
    name = raw_name.lower().strip()
    name = HONORIFICS.sub("", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


@register("resolve_entity")
async def resolve_entity(
    business_id: str,
    source_message_id: str,
    raw_name: str,
    role_hint: str,
    session_id: str = "",
    distinguishing_hint: str = None,
    **_,
) -> dict:
    """Find an existing entity or create a new one."""
    supabase = get_supabase_client()
    normalized = _normalize(raw_name)

    logger.info("resolve_entity", raw_name=raw_name, normalized=normalized,
                role_hint=role_hint, business_id=business_id)

    # 1. Exact match on normalized_name
    try:
        exact = (
            supabase.table("entities")
            .select("*")
            .eq("business_id", str(business_id))
            .eq("role", role_hint)
            .eq("is_active", True)
            .eq("normalized_name", normalized)
            .execute()
        )
        if len(exact.data) == 1:
            logger.info("resolve_entity_exact_match", entity_id=exact.data[0]["id"])
            return {"status": "match", "entity": exact.data[0], "confidence": 0.95}
        if len(exact.data) > 1:
            return {"status": "multiple", "candidates": exact.data, "confidence": 0.7}
    except Exception as e:
        logger.warning("exact_match_query_failed", error=str(e))

    # 2. Try alt_names contains
    try:
        alt = (
            supabase.table("entities")
            .select("*")
            .eq("business_id", str(business_id))
            .eq("role", role_hint)
            .eq("is_active", True)
            .contains("alt_names", [raw_name])
            .execute()
        )
        if alt.data:
            logger.info("resolve_entity_alt_match", entity_id=alt.data[0]["id"])
            return {"status": "match", "entity": alt.data[0], "confidence": 0.9}
    except Exception as e:
        logger.warning("alt_names_query_failed", error=str(e))

    # 3. Fuzzy match
    try:
        all_ents = (
            supabase.table("entities")
            .select("*")
            .eq("business_id", str(business_id))
            .eq("role", role_hint)
            .eq("is_active", True)
            .execute()
        )
        scored = []
        for ent in all_ents.data:
            ent_norm = ent.get("normalized_name") or ""
            score = fuzz.ratio(ent_norm, normalized)
            if score >= 80:
                scored.append((ent, score))

        scored.sort(key=lambda x: -x[1])

        if len(scored) == 1:
            logger.info("resolve_entity_fuzzy_match", entity_id=scored[0][0]["id"], score=scored[0][1])
            return {"status": "match", "entity": scored[0][0], "confidence": scored[0][1] / 100}
        if len(scored) > 1:
            return {"status": "multiple", "candidates": [s[0] for s in scored[:5]], "confidence": 0.6}
    except Exception as e:
        logger.warning("fuzzy_match_failed", error=str(e))

    # 4. No match — create new entity
    logger.info("resolve_entity_creating_new", raw_name=raw_name, normalized=normalized)
    try:
        new = (
            supabase.table("entities")
            .insert({
                "business_id": str(business_id),
                "role": role_hint,
                "display_name": raw_name.strip(),
                "normalized_name": normalized,
                "alt_names": [],
                "attributes": {},
                "stats": {},
                "is_active": True,
                "created_from_message_id": str(source_message_id),
            })
            .execute()
        )
        return {
            "status": "none",
            "create_new_id": new.data[0]["id"],
            "entity": new.data[0],
        }
    except Exception as e:
        logger.error("create_entity_failed", error=str(e))
        return {"error": f"Failed to create entity: {str(e)}"}
