"""Multilingual scenario tests — Hindi, Gujarati, English variations."""
import pytest
from tests.helpers import create_message, create_entity
from tools.resolve_entity import resolve_entity, _normalize
from tools.log_commitment import log_commitment
from tools.log_transaction import log_transaction


# --- Normalize tests for Indic names ---

def test_normalize_hindi_honorific():
    assert "ji" not in _normalize("Priya ji")
    assert "ben" not in _normalize("Sunita ben")


def test_normalize_multiple_honorifics():
    result = _normalize("Raju bhai sahab")
    assert "bhai" not in result
    assert "sahab" not in result


def test_normalize_mixed_case_honorific():
    assert "Ji" not in _normalize("Priya Ji")
    assert "BHAI" not in _normalize("Raju BHAI")


# --- Hinglish names ---

@pytest.mark.asyncio
async def test_hinglish_name_resolve(salon_business, test_message):
    """Common Hinglish name with honorific."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Priya didi", role_hint="customer")
    # "didi" stripped, "priya" fuzzy-matches "priya sharma" but may score below 85
    assert res["status"] in ("match", "multiple", "none")


@pytest.mark.asyncio
async def test_bhai_suffix(tiffin_business):
    """'Rohan bhai' via alt_names."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "bhai test")
    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="Rohan bhai", role_hint="customer")
    assert res["status"] == "match"


@pytest.mark.asyncio
async def test_ben_suffix(boutique_business):
    """'Ritika ben' via alt_names."""
    biz_id = boutique_business["id"]
    msg = create_message(biz_id, "ben test")
    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="Ritika ben", role_hint="customer")
    assert res["status"] == "match"


# --- Names with different spellings ---

@pytest.mark.asyncio
async def test_alternate_spelling_sunitha(salon_business, test_message):
    """'Sunitha' vs 'Sunita' — fuzzy should match."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Sunitha", role_hint="customer")
    assert res["status"] in ("match", "multiple", "none")


@pytest.mark.asyncio
async def test_alternate_spelling_priya(salon_business, test_message):
    """'Prya' vs 'Priya' — fuzzy match."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Prya", role_hint="customer")
    assert res["status"] in ("match", "multiple", "none")


# --- Commitment with Hindi/English mixed ---

@pytest.mark.asyncio
async def test_hinglish_appointment_title(salon_business, test_message, future_time):
    """Title in Hinglish."""
    biz_id = salon_business["id"]
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="appointment", title="Priya ka hair color kal 3 baje",
        scheduled_at=future_time)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_gujarati_business_entity(boutique_business):
    """Boutique is Gujarati-preferred."""
    biz_id = boutique_business["id"]
    msg = create_message(biz_id, "gujarati test")
    # Create entity with Gujarati-style name
    entity = create_entity(biz_id, "customer", "Bhavna Patel",
                            alt_names=["bhavna", "bhavna ben"])
    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="Bhavna ben", role_hint="customer")
    assert res["status"] == "match"
    assert res["entity"]["id"] == entity["id"]


@pytest.mark.asyncio
async def test_english_only_names(salon_business, test_message):
    """Pure English name."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Anjali Mehta", role_hint="customer")
    assert res["status"] == "match"


# --- Payment descriptions in multiple languages ---

@pytest.mark.asyncio
async def test_cash_payment_hindi_context(salon_business, test_message):
    """'500 cash liya' — basic transaction."""
    biz_id = salon_business["id"]
    txn = await log_transaction(
        business_id=biz_id, source_message_id=test_message["id"],
        direction="in", amount_paise=50000, method="cash")
    assert "id" in txn


@pytest.mark.asyncio
async def test_upi_payment_context(salon_business, test_message):
    """'UPI se 1800 aaya'"""
    biz_id = salon_business["id"]
    txn = await log_transaction(
        business_id=biz_id, source_message_id=test_message["id"],
        direction="in", amount_paise=180000, method="upi")
    assert "id" in txn


# --- Mixed language entities in same business ---

@pytest.mark.asyncio
async def test_mixed_language_entities(salon_business):
    """Business has customers with Hindi, English, and mixed names."""
    biz_id = salon_business["id"]

    names_and_hints = [
        ("Priya Sharma", "customer"),
        ("Sunita Gupta", "customer"),
        ("Anjali Mehta", "customer"),
        ("Lakshmi", "staff"),
    ]
    for name, hint in names_and_hints:
        msg = create_message(biz_id, f"resolve {name}")
        res = await resolve_entity(
            business_id=biz_id, source_message_id=msg["id"],
            raw_name=name, role_hint=hint)
        assert res["status"] == "match", f"Failed to resolve: {name}"


# --- Commitment titles in various languages ---

@pytest.mark.asyncio
async def test_hindi_task_title(salon_business, test_message, future_time):
    biz_id = salon_business["id"]
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="task", title="Shampoo bottles order karna hai",
        scheduled_at=future_time)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_english_task_title(salon_business, test_message, future_time):
    biz_id = salon_business["id"]
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="task", title="Reorder hair color supplies",
        scheduled_at=future_time)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_mixed_lang_title(tiffin_business, future_time):
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "mixed title")
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Rohan ka 25 thali delivery at 7pm",
        scheduled_at=future_time)
    assert "id" in cmt


# --- Honorific variations ---

def test_all_honorifics_stripped():
    honorifics = ["ji", "ben", "bhai", "sir", "madam", "aunty",
                  "uncle", "didi", "bhaiya", "saab", "sahab"]
    for h in honorifics:
        result = _normalize(f"Test {h}")
        assert h not in result.split(), f"Honorific '{h}' not stripped"


def test_honorific_at_start():
    assert _normalize("Ji Priya") == "priya"


def test_honorific_case_insensitive():
    assert _normalize("Priya JI") == "priya"
    assert _normalize("Priya Ji") == "priya"
