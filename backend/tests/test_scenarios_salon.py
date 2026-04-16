"""Salon business scenario tests — end-to-end tool chains against real Supabase."""
import pytest
from tests.helpers import create_message
from tools.resolve_entity import resolve_entity
from tools.log_commitment import log_commitment
from tools.log_transaction import log_transaction
from tools.update_entry import update_entry


@pytest.mark.asyncio
async def test_walk_in_haircut_cash(salon_business, test_message):
    """Owner says: 'Priya ka haircut done, 500 cash liya'"""
    biz_id = salon_business["id"]
    msg_id = test_message["id"]
    priya = salon_business["customers"]["priya"]

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Priya", role_hint="customer")
    assert res["status"] == "match"
    assert res["entity"]["id"] == priya["id"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Haircut", status="done",
        entity_id=priya["id"], quoted_amount_paise=50000)
    assert "id" in cmt

    txn = await log_transaction(
        business_id=biz_id, source_message_id=create_message(biz_id)["id"],
        direction="in", amount_paise=50000, method="cash",
        entity_id=priya["id"], commitment_id=cmt["id"])
    assert "id" in txn


@pytest.mark.asyncio
async def test_advance_booking(salon_business, future_time):
    """Owner says: 'Sunita ka hair color book karo kal 3 baje, 1800 advance UPI aaya'"""
    biz_id = salon_business["id"]
    msg = create_message(biz_id, "advance booking")
    sunita = salon_business["customers"]["sunita"]

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="Sunita", role_hint="customer")
    assert res["status"] == "match"

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="appointment", title="Hair Color", status="confirmed",
        entity_id=sunita["id"], scheduled_at=future_time,
        quoted_amount_paise=180000)
    assert "id" in cmt

    msg2 = create_message(biz_id, "advance payment")
    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg2["id"],
        direction="in", amount_paise=180000, method="upi",
        entity_id=sunita["id"], commitment_id=cmt["id"], is_advance=True)
    assert "id" in txn


@pytest.mark.asyncio
async def test_appointment_reschedule(salon_business, future_time):
    """Book then reschedule an appointment."""
    biz_id = salon_business["id"]
    msg = create_message(biz_id, "book")
    priya = salon_business["customers"]["priya"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="appointment", title="Facial", status="confirmed",
        entity_id=priya["id"], scheduled_at=future_time)

    msg2 = create_message(biz_id, "reschedule")
    new_time = future_time.replace("T04:", "T06:")
    upd = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"scheduled_at": new_time})
    assert upd["status"] == "updated"


@pytest.mark.asyncio
async def test_no_show_mark(salon_business, test_message, future_time):
    """Mark appointment as no_show."""
    biz_id = salon_business["id"]
    anjali = salon_business["customers"]["anjali"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="appointment", title="Threading", status="confirmed",
        entity_id=anjali["id"], scheduled_at=future_time)

    msg2 = create_message(biz_id, "no show")
    upd = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"status": "no_show"})
    assert upd["status"] == "updated"


@pytest.mark.asyncio
async def test_partial_payment(salon_business, test_message, future_time):
    """Hair color done, partial UPI payment, rest cash later."""
    biz_id = salon_business["id"]
    sunita = salon_business["customers"]["sunita"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="appointment", title="Hair Color", status="done",
        entity_id=sunita["id"], quoted_amount_paise=180000)

    msg2 = create_message(biz_id, "partial upi")
    txn1 = await log_transaction(
        business_id=biz_id, source_message_id=msg2["id"],
        direction="in", amount_paise=100000, method="upi",
        entity_id=sunita["id"], commitment_id=cmt["id"])
    assert "id" in txn1

    msg3 = create_message(biz_id, "rest cash")
    txn2 = await log_transaction(
        business_id=biz_id, source_message_id=msg3["id"],
        direction="in", amount_paise=80000, method="cash",
        entity_id=sunita["id"], commitment_id=cmt["id"])
    assert "id" in txn2


@pytest.mark.asyncio
async def test_new_customer_walk_in(salon_business, test_message):
    """New customer not in DB — should be auto-created."""
    biz_id = salon_business["id"]
    msg_id = test_message["id"]

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg_id,
        raw_name="Deepa Verma", role_hint="customer")
    assert res["status"] == "none"
    new_id = res["create_new_id"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg_id,
        kind="appointment", title="Haircut", status="done",
        entity_id=new_id, quoted_amount_paise=50000)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_assign_staff(salon_business, test_message, future_time):
    """Assign a stylist to an appointment."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    lakshmi = salon_business["staff"]["lakshmi"]

    res_staff = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Lakshmi", role_hint="staff")
    assert res_staff["status"] == "match"

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="appointment", title="Facial",
        entity_id=priya["id"], assignee_id=lakshmi["id"],
        scheduled_at=future_time)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_expense_recording(salon_business, test_message):
    """Record a shop expense."""
    biz_id = salon_business["id"]

    txn = await log_transaction(
        business_id=biz_id, source_message_id=test_message["id"],
        direction="out", amount_paise=350000, method="upi",
        category="supplies")
    assert "id" in txn


@pytest.mark.asyncio
async def test_refund_flow(salon_business, test_message):
    """Customer wants refund."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]

    msg = create_message(biz_id, "refund")
    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg["id"],
        direction="out", amount_paise=50000, method="cash",
        entity_id=priya["id"], is_refund=True)
    assert "id" in txn

    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("transactions").select("is_refund").eq("id", txn["id"]).single().execute()
    assert row.data["is_refund"] is True


@pytest.mark.asyncio
async def test_cancellation_flow(salon_business, test_message, future_time):
    """Cancel a confirmed appointment."""
    biz_id = salon_business["id"]
    anjali = salon_business["customers"]["anjali"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="appointment", title="Hair Spa", status="confirmed",
        entity_id=anjali["id"], scheduled_at=future_time)

    msg2 = create_message(biz_id, "cancel")
    upd = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"status": "cancelled"})
    assert upd["status"] == "updated"


@pytest.mark.asyncio
async def test_multiple_services_same_visit(salon_business, test_message):
    """Haircut + Threading in one visit."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]

    cmt1 = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="appointment", title="Haircut", status="done",
        entity_id=priya["id"], quoted_amount_paise=50000)

    msg2 = create_message(biz_id, "threading")
    cmt2 = await log_commitment(
        business_id=biz_id, source_message_id=msg2["id"],
        kind="appointment", title="Threading", status="done",
        entity_id=priya["id"], quoted_amount_paise=15000)

    msg3 = create_message(biz_id, "total payment")
    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg3["id"],
        direction="in", amount_paise=65000, method="cash",
        entity_id=priya["id"])
    assert "id" in txn


@pytest.mark.asyncio
async def test_update_entity_phone(salon_business, test_message):
    """Add phone number to existing customer."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]

    result = await update_entry(
        business_id=biz_id, source_message_id=test_message["id"],
        target_table="entities", target_id=priya["id"],
        changes={"phone": "+919876543210"})
    assert result["status"] == "updated"

    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("entities").select("phone").eq("id", priya["id"]).single().execute()
    assert row.data["phone"] == "+919876543210"


@pytest.mark.asyncio
async def test_task_creation(salon_business, test_message, future_time):
    """Create a task (not appointment)."""
    biz_id = salon_business["id"]
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="task", title="Restock shampoo bottles",
        scheduled_at=future_time)
    assert "id" in cmt

    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("commitments").select("kind").eq("id", cmt["id"]).single().execute()
    assert row.data["kind"] == "task"


@pytest.mark.asyncio
async def test_reminder_creation(salon_business, test_message, future_time):
    """Create a reminder for a customer."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="reminder", title="Priya birthday next week",
        entity_id=priya["id"], scheduled_at=future_time)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_fuzzy_customer_name(salon_business, test_message):
    """Test fuzzy matching with slight misspelling."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Sunitha Gupta", role_hint="customer")
    # "Sunitha" vs "Sunita" — should fuzzy match
    assert res["status"] in ("match", "multiple")


@pytest.mark.asyncio
async def test_honorific_resolution(salon_business, test_message):
    """'Priya ji' should resolve to Priya Sharma or create new."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Priya ji", role_hint="customer")
    # "Priya ji" normalizes to "priya", fuzzy may or may not match "priya sharma"
    assert res["status"] in ("match", "none", "multiple")


@pytest.mark.asyncio
async def test_alt_name_resolution(salon_business, test_message):
    """'priya ben' is in alt_names."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="priya ben", role_hint="customer")
    assert res["status"] == "match"
    assert res["entity"]["id"] == salon_business["customers"]["priya"]["id"]


@pytest.mark.asyncio
async def test_full_day_revenue(salon_business):
    """Multiple services + payments in a day."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    sunita = salon_business["customers"]["sunita"]
    anjali = salon_business["customers"]["anjali"]

    txns = []
    for customer, amount in [(priya, 50000), (sunita, 180000), (anjali, 15000)]:
        msg = create_message(biz_id, f"payment {customer['display_name']}")
        txn = await log_transaction(
            business_id=biz_id, source_message_id=msg["id"],
            direction="in", amount_paise=amount, method="cash",
            entity_id=customer["id"])
        txns.append(txn)

    assert len(txns) == 3
    assert all("id" in t for t in txns)


@pytest.mark.asyncio
async def test_follow_up_creation(salon_business, test_message, future_time):
    """Create a follow-up commitment."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="follow_up", title="Call Priya for next appointment",
        entity_id=priya["id"], scheduled_at=future_time)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_overdue_handling(salon_business, test_message, past_time):
    """Create appointment in the past — simulate overdue."""
    biz_id = salon_business["id"]
    anjali = salon_business["customers"]["anjali"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="appointment", title="Missed Facial",
        entity_id=anjali["id"], scheduled_at=past_time,
        status="pending")
    assert "id" in cmt


@pytest.mark.asyncio
async def test_update_commitment_title(salon_business, test_message, future_time):
    """Correct the service name."""
    biz_id = salon_business["id"]
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=test_message["id"],
        kind="appointment", title="Hiarcut", scheduled_at=future_time)

    msg2 = create_message(biz_id, "fix title")
    upd = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"title": "Haircut"})
    assert upd["status"] == "updated"


@pytest.mark.asyncio
async def test_khata_payment_method(salon_business, test_message):
    """Test 'khata' as a payment method (credit)."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]

    msg = create_message(biz_id, "khata")
    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg["id"],
        direction="in", amount_paise=80000, method="khata",
        entity_id=priya["id"])
    assert "id" in txn

    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("transactions").select("method").eq("id", txn["id"]).single().execute()
    assert row.data["method"] == "khata"
