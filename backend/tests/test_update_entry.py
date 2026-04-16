"""Tests for update_entry tool."""
import pytest
from tests.helpers import create_message
from tools.update_entry import update_entry
from tools.log_commitment import log_commitment
from tools.log_transaction import log_transaction


@pytest.mark.asyncio
async def test_update_commitment_status(salon_business, test_message, future_time):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Haircut", scheduled_at=future_time)
    msg2 = create_message(biz_id, "update")
    result = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"status": "confirmed"})
    assert result["status"] == "updated"


@pytest.mark.asyncio
async def test_update_transaction_method(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=50000)
    msg2 = create_message(biz_id, "update txn")
    result = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="transactions", target_id=txn["id"],
        changes={"method": "upi"})
    assert result["status"] == "updated"


@pytest.mark.asyncio
async def test_update_entity_phone(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    priya = salon_business["customers"]["priya"]
    result = await update_entry(
        business_id=biz_id, source_message_id=msg_id,
        target_table="entities", target_id=priya["id"],
        changes={"phone": "+919876543210"})
    assert result["status"] == "updated"


@pytest.mark.asyncio
async def test_blocked_field_rejected(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    priya = salon_business["customers"]["priya"]
    result = await update_entry(
        business_id=biz_id, source_message_id=msg_id,
        target_table="entities", target_id=priya["id"],
        changes={"business_id": "hacked-id"})
    assert "error" in result
    assert result["error"] == "blocked_fields"


@pytest.mark.asyncio
async def test_invalid_table_rejected(salon_business, test_message):
    result = await update_entry(
        business_id=salon_business["id"], source_message_id=test_message["id"],
        target_table="users", target_id="fake-id",
        changes={"role": "admin"})
    assert "error" in result
    assert "invalid" in result["error"]


@pytest.mark.asyncio
async def test_nonexistent_row(salon_business, test_message):
    result = await update_entry(
        business_id=salon_business["id"], source_message_id=test_message["id"],
        target_table="commitments", target_id="00000000-0000-0000-0000-000000000000",
        changes={"status": "done"})
    assert "error" in result


@pytest.mark.asyncio
async def test_event_logged_on_update(salon_business, test_message, future_time):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="task", title="Buy supplies", scheduled_at=future_time)
    msg2 = create_message(biz_id, "update event")
    await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"status": "done"})
    from db import get_supabase_client
    sb = get_supabase_client()
    ev = sb.table("events").select("*").eq(
        "target_id", cmt["id"]).eq("action", "update").execute()
    assert len(ev.data) >= 1


@pytest.mark.asyncio
async def test_multiple_fields_update(salon_business, test_message, future_time):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Color", scheduled_at=future_time)
    msg2 = create_message(biz_id, "multi update")
    result = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"status": "done", "title": "Hair Color + Highlights"})
    assert result["status"] == "updated"
