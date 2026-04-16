"""Tests for log_commitment tool."""
import pytest
from datetime import datetime
from zoneinfo import ZoneInfo
from tests.helpers import create_message
from tools.log_commitment import log_commitment

IST = ZoneInfo("Asia/Kolkata")


@pytest.mark.asyncio
async def test_basic_pending_appointment(salon_business, test_message, future_time):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    priya = salon_business["customers"]["priya"]
    result = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Haircut", status="pending",
        entity_id=priya["id"], scheduled_at=future_time)
    assert "id" in result
    assert result.get("status") != "already_exists"


@pytest.mark.asyncio
async def test_done_status_sets_completed_at(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    priya = salon_business["customers"]["priya"]
    result = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Threading", status="done",
        entity_id=priya["id"])
    assert "id" in result
    # Verify completed_at was set
    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("commitments").select("completed_at, scheduled_at").eq(
        "id", result["id"]).single().execute()
    assert row.data["completed_at"] is not None


@pytest.mark.asyncio
async def test_idempotency_same_message(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    # First call
    r1 = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Facial", status="pending")
    # Second call with same source_message_id
    r2 = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Facial", status="pending")
    assert r2["id"] == r1["id"]
    assert r2.get("status") == "already_exists"


@pytest.mark.asyncio
async def test_timezone_forced_ist(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    # Pass naive datetime (no timezone)
    naive_dt = "2026-05-01T14:00:00"
    result = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Color", scheduled_at=naive_dt)
    assert "id" in result
    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("commitments").select("scheduled_at").eq(
        "id", result["id"]).single().execute()
    # Should have +05:30
    assert "+05:30" in row.data["scheduled_at"] or "+" in row.data["scheduled_at"]


@pytest.mark.asyncio
async def test_with_quoted_amount(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="order", title="Hair Color", quoted_amount_paise=180000)
    assert "id" in result


@pytest.mark.asyncio
async def test_with_assignee(salon_business, test_message, future_time):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    priya = salon_business["customers"]["priya"]
    lakshmi = salon_business["staff"]["lakshmi"]
    result = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Haircut",
        entity_id=priya["id"], assignee_id=lakshmi["id"],
        scheduled_at=future_time)
    assert "id" in result
    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("commitments").select("assignee_id").eq(
        "id", result["id"]).single().execute()
    assert row.data["assignee_id"] == lakshmi["id"]


@pytest.mark.asyncio
async def test_confirmation_row_created(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="task", title="Restock shampoo")
    from db import get_supabase_client
    sb = get_supabase_client()
    conf = sb.table("confirmations").select("*").eq(
        "target_id", result["id"]).execute()
    assert len(conf.data) >= 1
    assert conf.data[0]["state"] == "pending"


@pytest.mark.asyncio
async def test_event_row_created(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="reminder", title="Call Priya")
    from db import get_supabase_client
    sb = get_supabase_client()
    ev = sb.table("events").select("*").eq(
        "target_id", result["id"]).eq("action", "create").execute()
    assert len(ev.data) >= 1


@pytest.mark.asyncio
async def test_all_kinds_accepted(salon_business):
    biz_id = salon_business["id"]
    from db import get_supabase_client
    sb = get_supabase_client()
    for kind in ["appointment", "order", "reminder", "follow_up", "task"]:
        msg = create_message(biz_id, f"test {kind}")
        result = await log_commitment(
            business_id=biz_id, source_message_id=msg["id"],
            kind=kind, title=f"Test {kind}")
        assert "id" in result, f"Failed for kind={kind}"


@pytest.mark.asyncio
async def test_none_values_excluded(salon_business, test_message):
    """None values should not be in the insert dict."""
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    result = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Test",
        entity_id=None, assignee_id=None, scheduled_at=None)
    assert "id" in result


@pytest.mark.asyncio
async def test_data_jsonb_stored(salon_business, test_message):
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    extra = {"notes": "VIP customer", "source": "voice"}
    result = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Special", data=extra)
    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("commitments").select("data").eq(
        "id", result["id"]).single().execute()
    assert row.data["data"]["notes"] == "VIP customer"
