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
    try:
        from indic_transliteration import sanscript
        if any("\u0900" <= c <= "\u097F" for c in name):
            name = sanscript.transliterate(name, sanscript.DEVANAGARI, sanscript.ITRANS)
        elif any("\u0A80" <= c <= "\u0AFF" for c in name):
            name = sanscript.transliterate(name, sanscript.GUJARATI, sanscript.ITRANS)
    except Exception:
        pass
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
    supabase = get_supabase_client()
    normalized = _normalize(raw_name)

    logger.info("resolve_entity", raw_name=raw_name, normalized=normalized, role_hint=role_hint)

    # 1. Exact match across ALL roles (not filtered by role_hint)
    try:
        exact = supabase.table("entities").select("*").eq(
            "business_id", str(business_id)).eq(
            "is_active", True).eq(
            "normalized_name", normalized).execute()

        if len(exact.data) == 1:
            return {"status": "match", "entity": exact.data[0], "confidence": 0.95}
        if len(exact.data) > 1:
            hinted = [e for e in exact.data if e["role"] == role_hint]
            if len(hinted) == 1:
                return {"status": "match", "entity": hinted[0], "confidence": 0.9}
            return {"status": "multiple", "candidates": exact.data, "confidence": 0.6}
    except Exception as e:
        logger.warning("exact_match_failed", error=str(e))

    # 2. Fetch ALL active entities for alt_names and fuzzy matching
    try:
        all_ents = supabase.table("entities").select("*").eq(
            "business_id", str(business_id)).eq(
            "is_active", True).execute()
    except Exception as e:
        logger.warning("fetch_all_entities_failed", error=str(e))
        all_ents = type("obj", (object,), {"data": []})()

    # 3. Alt_names check (case-insensitive)
    alt_matches = [
        e for e in all_ents.data
        if any(a.lower() == raw_name.lower() for a in (e.get("alt_names") or []))
    ]
    if len(alt_matches) == 1:
        return {"status": "match", "entity": alt_matches[0], "confidence": 0.9}
    if len(alt_matches) > 1:
        return {"status": "multiple", "candidates": alt_matches, "confidence": 0.7}

    # 4. Fuzzy match across all roles
    scored = []
    for e in all_ents.data:
        ent_normalized = e.get("normalized_name") or ""
        score = fuzz.ratio(ent_normalized, normalized)
        if score >= 75:
            scored.append((e, score))
    scored.sort(key=lambda x: -x[1])

    # Prefer role_hint matches among fuzzy results
    hinted_fuzzy = [(e, s) for e, s in scored if e["role"] == role_hint]
    if len(hinted_fuzzy) == 1 and hinted_fuzzy[0][1] >= 85:
        return {"status": "match", "entity": hinted_fuzzy[0][0],
                "confidence": hinted_fuzzy[0][1] / 100}
    if scored:
        if len(scored) == 1:
            return {"status": "match", "entity": scored[0][0],
                    "confidence": scored[0][1] / 100}
        return {"status": "multiple", "candidates": [s[0] for s in scored[:5]], "confidence": 0.6}

    # 5. No match — double-check before create (race condition prevention)
    try:
        recheck = supabase.table("entities").select("*").eq(
            "business_id", str(business_id)).eq(
            "normalized_name", normalized).eq(
            "is_active", True).execute()
        if recheck.data:
            return {"status": "match", "entity": recheck.data[0], "confidence": 0.85}
    except Exception:
        pass

    # Create new entity
    logger.info("resolve_entity_creating_new", raw_name=raw_name, normalized=normalized)
    try:
        new = supabase.table("entities").insert({
            "business_id": str(business_id),
            "role": role_hint,
            "display_name": raw_name.strip(),
            "normalized_name": normalized,
            "alt_names": [raw_name.lower()] if raw_name.lower() != normalized else [],
            "attributes": {},
            "stats": {},
            "is_active": True,
            "created_from_message_id": str(source_message_id),
        }).execute()
        return {"status": "none", "create_new_id": new.data[0]["id"], "entity": new.data[0]}
    except Exception as e:
        logger.error("create_entity_failed", error=str(e))
        return {"error": f"Failed to create entity: {str(e)}"}
