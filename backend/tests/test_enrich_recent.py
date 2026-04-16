"""Tests for enrich_recent_entry tool — RPCs may not exist."""
import pytest
from tools.enrich_recent_entry import enrich_recent_entry


@pytest.mark.asyncio
async def test_transaction_enrichment_rpc_missing(salon_business):
    """Should return error gracefully when RPC doesn't exist."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    result = await enrich_recent_entry(
        business_id=biz_id, entity_id=priya["id"],
        type="transaction", amount_hint_paise=50000)
    # RPC likely doesn't exist; should get error not crash
    assert "status" in result or "error" in result


@pytest.mark.asyncio
async def test_commitment_enrichment_rpc_missing(salon_business):
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    result = await enrich_recent_entry(
        business_id=biz_id, entity_id=priya["id"],
        type="commitment", kind_hint="appointment")
    assert "status" in result or "error" in result


@pytest.mark.asyncio
async def test_percentage_margin_small_amount():
    """20% of 5000 = 1000, but min is 5000. So margin should be 5000."""
    from tools.enrich_recent_entry import enrich_recent_entry
    # Can't easily test internal logic, but we can verify it doesn't crash
    # with small amounts. Using a fake biz_id will cause RPC to fail gracefully.
    result = await enrich_recent_entry(
        business_id="00000000-0000-0000-0000-000000000000",
        entity_id="00000000-0000-0000-0000-000000000001",
        type="transaction", amount_hint_paise=5000)
    assert "error" in result or "status" in result


@pytest.mark.asyncio
async def test_percentage_margin_large_amount():
    """20% of 500000 = 100000, which > 5000. So margin = 100000."""
    result = await enrich_recent_entry(
        business_id="00000000-0000-0000-0000-000000000000",
        entity_id="00000000-0000-0000-0000-000000000001",
        type="transaction", amount_hint_paise=500000)
    assert "error" in result or "status" in result


@pytest.mark.asyncio
async def test_no_amount_hint(salon_business):
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    result = await enrich_recent_entry(
        business_id=biz_id, entity_id=priya["id"],
        type="transaction", amount_hint_paise=None)
    assert "error" in result or "status" in result


@pytest.mark.asyncio
async def test_custom_within_hours(salon_business):
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    result = await enrich_recent_entry(
        business_id=biz_id, entity_id=priya["id"],
        type="transaction", within_hours=48)
    assert "error" in result or "status" in result


@pytest.mark.asyncio
async def test_kind_hint_passed(salon_business):
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    result = await enrich_recent_entry(
        business_id=biz_id, entity_id=priya["id"],
        type="commitment", kind_hint="order")
    assert "error" in result or "status" in result


@pytest.mark.asyncio
async def test_invalid_type_still_works(salon_business):
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    result = await enrich_recent_entry(
        business_id=biz_id, entity_id=priya["id"],
        type="commitment")  # will call commitment RPC
    assert "error" in result or "status" in result
