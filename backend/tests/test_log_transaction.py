"""Tests for log_transaction tool."""
import pytest
from tests.helpers import create_message
from tools.log_transaction import log_transaction


@pytest.mark.asyncio
async def test_basic_cash_in(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    priya = salon_business["customers"]["priya"]
    result = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=50000, method="cash",
        entity_id=priya["id"])
    assert "id" in result
    assert result.get("status") != "already_exists"


@pytest.mark.asyncio
async def test_upi_payment(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=180000, method="upi")
    assert "id" in result


@pytest.mark.asyncio
async def test_expense_out(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="out", amount_paise=25000, method="cash",
        category="supplies")
    assert "id" in result


@pytest.mark.asyncio
async def test_invalid_amount_zero(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=0)
    assert "error" in result
    assert result["error"] == "invalid_amount"


@pytest.mark.asyncio
async def test_invalid_amount_negative(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=-1000)
    assert "error" in result


@pytest.mark.asyncio
async def test_idempotency(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    r1 = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=50000)
    r2 = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=50000)
    assert r2["id"] == r1["id"]
    assert r2.get("status") == "already_exists"


@pytest.mark.asyncio
async def test_timezone_forced(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=50000,
        occurred_at="2026-05-01T10:00:00")
    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("transactions").select("occurred_at").eq(
        "id", result["id"]).single().execute()
    assert "+" in row.data["occurred_at"]


@pytest.mark.asyncio
async def test_linked_to_commitment(salon_business, test_message, future_time):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    from tools.log_commitment import log_commitment
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Haircut", scheduled_at=future_time)
    # New message for transaction
    msg2 = create_message(biz_id, "payment")
    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg2["id"],
        direction="in", amount_paise=50000,
        commitment_id=cmt["id"])
    assert "id" in txn


@pytest.mark.asyncio
async def test_advance_flag(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=20000, is_advance=True)
    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("transactions").select("is_advance").eq(
        "id", result["id"]).single().execute()
    assert row.data["is_advance"] is True


@pytest.mark.asyncio
async def test_refund_flag(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="out", amount_paise=50000, is_refund=True)
    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("transactions").select("is_refund").eq(
        "id", result["id"]).single().execute()
    assert row.data["is_refund"] is True


@pytest.mark.asyncio
async def test_confirmation_created(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=50000)
    from db import get_supabase_client
    sb = get_supabase_client()
    conf = sb.table("confirmations").select("*").eq(
        "target_id", result["id"]).execute()
    assert len(conf.data) >= 1


@pytest.mark.asyncio
async def test_event_created(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_transaction(
        business_id=biz_id, source_message_id=msg_id,
        direction="in", amount_paise=50000)
    from db import get_supabase_client
    sb = get_supabase_client()
    ev = sb.table("events").select("*").eq(
        "target_id", result["id"]).eq("action", "create").execute()
    assert len(ev.data) >= 1
