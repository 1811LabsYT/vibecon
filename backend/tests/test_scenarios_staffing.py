"""Staffing scenario tests — multi-staff operations."""
import pytest
from tests.helpers import create_message, create_entity
from tools.resolve_entity import resolve_entity
from tools.log_commitment import log_commitment
from tools.log_transaction import log_transaction
from tools.update_entry import update_entry


@pytest.mark.asyncio
async def test_assign_different_staff(salon_business, future_time):
    """Assign two different appointments to two different staff."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    lakshmi = salon_business["staff"]["lakshmi"]
    meena = salon_business["staff"]["meena"]

    msg1 = create_message(biz_id, "assign lakshmi")
    cmt1 = await log_commitment(
        business_id=biz_id, source_message_id=msg1["id"],
        kind="appointment", title="Haircut",
        entity_id=priya["id"], assignee_id=lakshmi["id"],
        scheduled_at=future_time)

    msg2 = create_message(biz_id, "assign meena")
    sunita = salon_business["customers"]["sunita"]
    cmt2 = await log_commitment(
        business_id=biz_id, source_message_id=msg2["id"],
        kind="appointment", title="Threading",
        entity_id=sunita["id"], assignee_id=meena["id"],
        scheduled_at=future_time)

    assert cmt1["id"] != cmt2["id"]


@pytest.mark.asyncio
async def test_resolve_staff_by_name(salon_business, test_message):
    """Resolve staff member by name."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Lakshmi", role_hint="staff")
    assert res["status"] == "match"
    assert res["entity"]["id"] == salon_business["staff"]["lakshmi"]["id"]


@pytest.mark.asyncio
async def test_reassign_staff(salon_business, future_time):
    """Reassign appointment from one staff to another."""
    biz_id = salon_business["id"]
    priya = salon_business["customers"]["priya"]
    lakshmi = salon_business["staff"]["lakshmi"]
    meena = salon_business["staff"]["meena"]

    msg = create_message(biz_id, "assign")
    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="appointment", title="Hair Color",
        entity_id=priya["id"], assignee_id=lakshmi["id"],
        scheduled_at=future_time)

    msg2 = create_message(biz_id, "reassign")
    upd = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"assignee_id": meena["id"]})
    assert upd["status"] == "updated"


@pytest.mark.asyncio
async def test_staff_not_confused_with_customer(salon_business, test_message):
    """Staff 'Meena' should not match customer queries if exact match on staff."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Meena", role_hint="staff")
    assert res["status"] == "match"
    assert res["entity"]["role"] == "staff"


@pytest.mark.asyncio
async def test_add_new_staff(salon_business, test_message):
    """Add a new staff member via resolve_entity."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Pooja", role_hint="staff")
    assert res["status"] == "none"
    assert res["entity"]["role"] == "staff"


@pytest.mark.asyncio
async def test_delivery_staff_tiffin(tiffin_business, future_time):
    """Assign delivery to Raju."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "delivery raju")
    raju = tiffin_business["staff"]["raju"]
    rohan = tiffin_business["customers"]["rohan"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Thali Delivery",
        entity_id=rohan["id"], assignee_id=raju["id"],
        scheduled_at=future_time)
    assert "id" in cmt

    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("commitments").select("assignee_id").eq(
        "id", cmt["id"]).single().execute()
    assert row.data["assignee_id"] == raju["id"]


@pytest.mark.asyncio
async def test_multiple_staff_same_name(salon_business, test_message):
    """Two staff with similar names."""
    biz_id = salon_business["id"]
    create_entity(biz_id, "staff", "Lakshmi B",
                   attrs={"specialty": "makeup"})

    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Lakshmi", role_hint="staff")
    # Could match either or return multiple
    assert res["status"] in ("match", "multiple")


@pytest.mark.asyncio
async def test_staff_role_preserved_on_creation(salon_business, test_message):
    """New staff should have role='staff'."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Brand New Staff Person", role_hint="staff")
    assert res["entity"]["role"] == "staff"


@pytest.mark.asyncio
async def test_staff_with_commission(salon_business, test_message):
    """Verify staff attributes stored correctly."""
    lakshmi = salon_business["staff"]["lakshmi"]
    assert lakshmi["attributes"]["commission_pct"] == 30


@pytest.mark.asyncio
async def test_unassigned_appointment(salon_business, future_time):
    """Appointment without staff assigned."""
    biz_id = salon_business["id"]
    msg = create_message(biz_id, "no staff")
    priya = salon_business["customers"]["priya"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="appointment", title="Facial",
        entity_id=priya["id"], scheduled_at=future_time)
    assert "id" in cmt

    from db import get_supabase_client
    sb = get_supabase_client()
    row = sb.table("commitments").select("assignee_id").eq(
        "id", cmt["id"]).single().execute()
    assert row.data["assignee_id"] is None


@pytest.mark.asyncio
async def test_update_staff_phone(salon_business, test_message):
    """Update staff phone number."""
    lakshmi = salon_business["staff"]["lakshmi"]
    result = await update_entry(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        target_table="entities", target_id=lakshmi["id"],
        changes={"phone": "+919999911111"})
    assert result["status"] == "updated"


@pytest.mark.asyncio
async def test_owner_no_staff_boutique(boutique_business, future_time):
    """Boutique is owner-run, no staff."""
    biz_id = boutique_business["id"]
    ritika = boutique_business["customers"]["ritika"]
    msg = create_message(biz_id, "owner does it")

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Salwar Stitching",
        entity_id=ritika["id"], scheduled_at=future_time)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_vendor_role_resolution(tiffin_business):
    """Vendors should be found by role."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "vendor role")

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="Shivalik Suppliers", role_hint="vendor")
    assert res["status"] == "match"
    assert res["entity"]["role"] == "vendor"


@pytest.mark.asyncio
async def test_cross_role_search(salon_business, test_message):
    """Even with wrong role_hint, should find entity across roles."""
    biz_id = salon_business["id"]
    res = await resolve_entity(
        business_id=biz_id, source_message_id=test_message["id"],
        raw_name="Lakshmi", role_hint="vendor")
    # Lakshmi is staff but should be found across all roles
    assert res["status"] == "match"
    assert res["entity"]["role"] == "staff"
