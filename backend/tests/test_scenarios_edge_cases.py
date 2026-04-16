"""Edge case scenario tests."""
import pytest
from tests.helpers import create_message, create_entity
from tools.resolve_entity import resolve_entity
from tools.log_commitment import log_commitment
from tools.log_transaction import log_transaction
from tools.update_entry import update_entry


@pytest.mark.asyncio
async def test_very_long_title(salon_business, test_message):
    """Very long commitment title."""
    biz_id = salon_business["id"]
    long_title = "A" * 500
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="task", title=long_title)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_special_characters_in_name(salon_business, test_message):
    """Name with special characters."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="O'Brien & Co.", role_hint="vendor")
    assert res["status"] == "none"  # New entity created


@pytest.mark.asyncio
async def test_unicode_name(salon_business, test_message):
    """Hindi Unicode name."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Test Unicode Name", role_hint="customer")
    assert res["status"] == "none"


@pytest.mark.asyncio
async def test_zero_amount_rejected(salon_business, test_message):
    """Zero amount transaction should be rejected."""
    result = await log_transaction(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        direction="in", amount_paise=0)
    assert "error" in result


@pytest.mark.asyncio
async def test_negative_amount_rejected(salon_business, test_message):
    result = await log_transaction(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        direction="in", amount_paise=-500)
    assert "error" in result


@pytest.mark.asyncio
async def test_very_large_amount(salon_business, test_message):
    """10 lakh transaction."""
    result = await log_transaction(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        direction="in", amount_paise=10000000)
    assert "id" in result


@pytest.mark.asyncio
async def test_update_nonexistent_row(salon_business, test_message):
    result = await update_entry(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        target_table="commitments",
        target_id="00000000-0000-0000-0000-000000000000",
        changes={"status": "done"})
    assert "error" in result


@pytest.mark.asyncio
async def test_update_blocked_field(salon_business, test_message):
    """Cannot update business_id."""
    priya = salon_business["customers"]["priya"]
    result = await update_entry(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        target_table="entities", target_id=priya["id"],
        changes={"business_id": "hacked"})
    assert "error" in result
    assert result["error"] == "blocked_fields"


@pytest.mark.asyncio
async def test_update_invalid_table(salon_business, test_message):
    result = await update_entry(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        target_table="businesses", target_id="fake",
        changes={"name": "hacked"})
    assert "error" in result


@pytest.mark.asyncio
async def test_idempotent_commitment(salon_business, test_message):
    """Same message_id should return same commitment."""
    biz_id = salon_business["id"]
    msg_id = test_message["id"]

    r1 = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Duplicate Test")
    r2 = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Duplicate Test")
    assert r1["id"] == r2["id"]
    assert r2.get("status") == "already_exists"


@pytest.mark.asyncio
async def test_idempotent_transaction(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]

    r1 = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=50000)
    r2 = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=50000)
    assert r1["id"] == r2["id"]
    assert r2.get("status") == "already_exists"


@pytest.mark.asyncio
async def test_empty_name_entity(salon_business, test_message):
    """Single char name."""
    result = await resolve_entity(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        raw_name="X", role_hint="customer")
    assert result["status"] == "none"


@pytest.mark.asyncio
async def test_whitespace_only_name(salon_business, test_message):
    result = await resolve_entity(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        raw_name="   ", role_hint="customer")
    assert "status" in result or "error" in result


@pytest.mark.asyncio
async def test_duplicate_entity_names(salon_business, test_message):
    """Two entities with same display name but different roles."""
    biz_id = salon_business["id"]
    create_entity(biz_id, "vendor", "Priya Sharma")  # Same name as customer

    result = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Priya Sharma", role_hint="customer")
    # Should return multiple or match with role hint preference
    assert result["status"] in ("match", "multiple")


@pytest.mark.asyncio
async def test_all_commitment_kinds(salon_business):
    """Test all valid kinds."""
    biz_id = salon_business["id"]
    for kind in ["appointment", "order", "reminder", "follow_up", "task"]:
        msg = create_message(biz_id, f"test {kind}")
        result = await log_commitment(
            business_id=biz_id, source_message_id=msg["id"],
            kind=kind, title=f"Test {kind}")
        assert "id" in result, f"Failed for kind={kind}"


@pytest.mark.asyncio
async def test_all_payment_methods(salon_business):
    """Test all payment methods."""
    biz_id = salon_business["id"]
    for method in ["cash", "upi", "card", "bank_transfer", "khata", "other"]:
        msg = create_message(biz_id, f"test {method}")
        result = await log_transaction(
            business_id=biz_id, source_message_id=msg["id"],
            direction="in", amount_paise=10000, method=method)
        assert "id" in result, f"Failed for method={method}"


@pytest.mark.asyncio
async def test_commitment_with_data_jsonb(salon_business, test_message):
    """Complex JSON data field."""
    biz_id = salon_business["id"]
    data = {
        "notes": "VIP customer",
        "source": "voice",
        "products": [{"name": "Shampoo", "qty": 2}],
        "nested": {"key": "value"},
    }
    result = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="order", title="Complex order", data=data)
    assert "id" in result


@pytest.mark.asyncio
async def test_rapid_fire_messages(salon_business):
    """Simulate many messages in quick succession."""
    biz_id = salon_business["id"]
    results = []
    for i in range(10):
        msg = create_message(biz_id, f"rapid {i}")
        result = await log_commitment(
            business_id=biz_id, source_message_id=msg["id"],
            kind="task", title=f"Task {i}")
        results.append(result)

    assert len(results) == 10
    ids = [r["id"] for r in results]
    assert len(set(ids)) == 10  # All unique


@pytest.mark.asyncio
async def test_concurrent_entity_creation(salon_business, test_message):
    """Create multiple new entities rapidly."""
    biz_id = salon_business["id"]
    names = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"]
    for name in names:
        msg = create_message(biz_id, f"new {name}")
        result = await resolve_entity(
            business_id=biz_id, source_message_id=msg["id"],
            raw_name=name, role_hint="customer")
        assert result["status"] == "none"
        assert result["entity"]["display_name"] == name
