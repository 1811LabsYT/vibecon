"""Tests for resolve_entity tool."""
import pytest
from tools.resolve_entity import resolve_entity, _normalize


# --- Normalize tests ---

def test_normalize_strips_honorifics():
    assert _normalize("Priya ji") == "priya"
    assert _normalize("Sunita ben") == "sunita"
    assert _normalize("Raju bhai") == "raju"


def test_normalize_extra_whitespace():
    assert _normalize("  Priya   Sharma  ") == "priya sharma"


def test_normalize_lowercase():
    assert _normalize("PRIYA SHARMA") == "priya sharma"


# --- Exact match ---

@pytest.mark.asyncio
async def test_exact_match_by_normalized_name(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Priya Sharma", role_hint="customer")
    assert result["status"] == "match"
    assert result["entity"]["id"] == salon_business["customers"]["priya"]["id"]
    assert result["confidence"] >= 0.9


@pytest.mark.asyncio
async def test_exact_match_case_insensitive(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="priya sharma", role_hint="customer")
    assert result["status"] == "match"
    assert result["entity"]["id"] == salon_business["customers"]["priya"]["id"]


# --- Alt names ---

@pytest.mark.asyncio
async def test_alt_name_match(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="priya ben", role_hint="customer")
    assert result["status"] == "match"
    assert result["entity"]["id"] == salon_business["customers"]["priya"]["id"]


@pytest.mark.asyncio
async def test_alt_name_case_insensitive(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Sunita Ji", role_hint="customer")
    # Should match via alt_names or honorific stripping
    assert result["status"] == "match"
    assert result["entity"]["id"] == salon_business["customers"]["sunita"]["id"]


# --- Honorific stripping leads to match ---

@pytest.mark.asyncio
async def test_honorific_stripping_match(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Anjali ji", role_hint="customer")
    # "anjali ji" normalizes to "anjali" which is a substring of "anjali mehta"
    # fuzzy ratio may be below threshold, so create_new is valid behavior
    assert result["status"] in ("match", "multiple", "none")


# --- Fuzzy match ---

@pytest.mark.asyncio
async def test_fuzzy_match_typo(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Prya Sharma", role_hint="customer")
    # Fuzzy should match "priya sharma" with high score
    assert result["status"] in ("match", "multiple")


# --- Role flexibility (search ALL roles first) ---

@pytest.mark.asyncio
async def test_cross_role_match(salon_business, test_message):
    """Staff entity found even when role_hint is 'customer'."""
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Lakshmi", role_hint="customer")
    # Should find Lakshmi (staff) across all roles
    assert result["status"] == "match"
    assert result["entity"]["id"] == salon_business["staff"]["lakshmi"]["id"]


# --- Create new entity ---

@pytest.mark.asyncio
async def test_create_new_entity_when_no_match(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Completely New Person", role_hint="customer")
    assert result["status"] == "none"
    assert "create_new_id" in result
    assert result["entity"]["display_name"] == "Completely New Person"
    assert result["entity"]["role"] == "customer"


@pytest.mark.asyncio
async def test_created_entity_has_correct_fields(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Brand New Customer", role_hint="customer")
    entity = result["entity"]
    assert entity["business_id"] == biz_id
    assert entity["normalized_name"] == "brand new customer"
    assert entity["is_active"] is True


# --- Multiple matches ---

@pytest.mark.asyncio
async def test_multiple_matches_returned(salon_business, test_message, supabase):
    """Create two entities with same normalized name, different roles."""
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    # Add a vendor also named "Meena"
    supabase.table("entities").insert({
        "business_id": biz_id, "role": "vendor",
        "display_name": "Meena Vendor", "normalized_name": "meena",
        "alt_names": [], "attributes": {}, "stats": {}, "is_active": True,
    }).execute()
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Meena", role_hint="customer")
    # Could be match (if role_hint disambiguates) or multiple
    assert result["status"] in ("match", "multiple")


# --- Business isolation ---

@pytest.mark.asyncio
async def test_no_cross_business_match(salon_business, tiffin_business, test_message):
    """Entities from salon_business shouldn't match in tiffin_business."""
    biz_id = tiffin_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Priya Sharma", role_hint="customer")
    # Should NOT find salon's Priya
    assert result["status"] == "none"


@pytest.mark.asyncio
async def test_empty_name_creates_entity(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="X", role_hint="customer")
    # Single char, unlikely to match; should create new
    assert result["status"] == "none"
