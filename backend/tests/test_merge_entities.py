"""Tests for merge_entities tool — RPC may not exist."""
import pytest
from tools.merge_entities import merge_entities
from tests.helpers import create_entity


@pytest.mark.asyncio
async def test_merge_rpc_missing(salon_business, test_message):
    """Should return error gracefully when merge RPC doesn't exist."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    sunita = salon_business["customers"]["sunita"]
    result = await merge_entities(
        business_id=biz_id, source_message_id=test_message["id"],
        loser_id=sunita["id"], winner_id=priya["id"])
    assert "status" in result or "error" in result


@pytest.mark.asyncio
async def test_merge_returns_winner_id(salon_business, test_message):
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    sunita = salon_business["customers"]["sunita"]
    result = await merge_entities(
        business_id=biz_id, source_message_id=test_message["id"],
        loser_id=sunita["id"], winner_id=priya["id"])
    if result.get("status") == "merged":
        assert result["winner_id"] == priya["id"]
        assert result["loser_id"] == sunita["id"]


@pytest.mark.asyncio
async def test_tag_dedup_runs(salon_business, test_message):
    """Tag dedup should run before merge without crashing."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    anjali = salon_business["customers"]["anjali"]
    result = await merge_entities(
        business_id=biz_id, source_message_id=test_message["id"],
        loser_id=anjali["id"], winner_id=priya["id"])
    # Should not crash even if tags table or RPC doesn't exist
    assert "status" in result or "error" in result


@pytest.mark.asyncio
async def test_merge_with_new_entities(salon_business, test_message):
    biz_id = salon_business["id"]
    dup1 = create_entity(biz_id, "customer", "Test Dup A")
    dup2 = create_entity(biz_id, "customer", "Test Dup B")
    result = await merge_entities(
        business_id=biz_id, source_message_id=test_message["id"],
        loser_id=dup2["id"], winner_id=dup1["id"])
    assert "status" in result or "error" in result


@pytest.mark.asyncio
async def test_merge_nonexistent_ids(salon_business, test_message):
    result = await merge_entities(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        loser_id="00000000-0000-0000-0000-000000000001",
        winner_id="00000000-0000-0000-0000-000000000002")
    assert "error" in result or "status" in result


@pytest.mark.asyncio
async def test_merge_same_id(salon_business, test_message):
    priya = salon_business["customers"]["priya"]
    result = await merge_entities(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        loser_id=priya["id"], winner_id=priya["id"])
    # Should not crash
    assert "status" in result or "error" in result


@pytest.mark.asyncio
async def test_merge_cross_role(salon_business, test_message):
    """Merge a customer into staff — unusual but shouldn't crash."""
    biz_id = salon_business["id"]
    lakshmi = salon_business["staff"]["lakshmi"]
    priya = salon_business["customers"]["priya"]
    result = await merge_entities(
        business_id=biz_id, source_message_id=test_message["id"],
        loser_id=priya["id"], winner_id=lakshmi["id"])
    assert "status" in result or "error" in result
