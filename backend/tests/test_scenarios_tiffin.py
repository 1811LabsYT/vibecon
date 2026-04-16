"""Tiffin business scenario tests."""
import pytest
from tests.helpers import create_message
from tools.resolve_entity import resolve_entity
from tools.log_commitment import log_commitment
from tools.log_transaction import log_transaction
from tools.update_entry import update_entry


@pytest.mark.asyncio
async def test_daily_tiffin_order(tiffin_business):
    """'Rohan ka aaj ka thali ready hai'"""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "daily order")
    rohan = tiffin_business["customers"]["rohan"]

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="Rohan", role_hint="customer")
    assert res["status"] == "match"

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Veg Thali", status="done",
        entity_id=rohan["id"], quoted_amount_paise=12000)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_bulk_order_advance(tiffin_business, future_time):
    """'Rhea ne 50 thali ka order diya, 5000 advance UPI'"""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "bulk order")
    rhea = tiffin_business["customers"]["rhea"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="50x Veg Thali Party Order",
        entity_id=rhea["id"], scheduled_at=future_time,
        quoted_amount_paise=600000)
    assert "id" in cmt

    msg2 = create_message(biz_id, "advance upi")
    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg2["id"],
        direction="in", amount_paise=500000, method="upi",
        entity_id=rhea["id"], commitment_id=cmt["id"],
        is_advance=True)
    assert "id" in txn


@pytest.mark.asyncio
async def test_vendor_payment(tiffin_business, test_message=None):
    """'Shivalik ko 15000 cash diya supplies ke liye'"""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "vendor payment")
    vendor = tiffin_business["vendors"]["shivalik"]

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="Shivalik", role_hint="vendor")
    assert res["status"] == "match"

    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg["id"],
        direction="out", amount_paise=1500000, method="cash",
        entity_id=vendor["id"], category="raw_materials")
    assert "id" in txn


@pytest.mark.asyncio
async def test_delivery_assignment(tiffin_business, future_time):
    """Assign delivery to Raju."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "delivery")
    rohan = tiffin_business["customers"]["rohan"]
    raju = tiffin_business["staff"]["raju"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Evening Thali Delivery",
        entity_id=rohan["id"], assignee_id=raju["id"],
        scheduled_at=future_time)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_cake_order_with_customization(tiffin_business, future_time):
    """Custom cake order."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "cake order")
    rhea = tiffin_business["customers"]["rhea"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Chocolate Truffle Cake 2kg",
        entity_id=rhea["id"], scheduled_at=future_time,
        quoted_amount_paise=320000,
        data={"customization": "Happy Birthday Rhea", "eggless": True})
    assert "id" in cmt


@pytest.mark.asyncio
async def test_monthly_subscription(tiffin_business, future_time):
    """Monthly tiffin subscription."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "subscription")
    rohan = tiffin_business["customers"]["rohan"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Monthly Veg Thali - 30 days",
        entity_id=rohan["id"], scheduled_at=future_time,
        quoted_amount_paise=360000)

    msg2 = create_message(biz_id, "subscription payment")
    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg2["id"],
        direction="in", amount_paise=360000, method="upi",
        entity_id=rohan["id"], commitment_id=cmt["id"])
    assert "id" in txn


@pytest.mark.asyncio
async def test_order_cancellation(tiffin_business, future_time):
    """Cancel an order."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "cancel order")
    rhea = tiffin_business["customers"]["rhea"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Tomorrow thali", entity_id=rhea["id"],
        scheduled_at=future_time, status="confirmed")

    msg2 = create_message(biz_id, "cancel it")
    upd = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"status": "cancelled"})
    assert upd["status"] == "updated"


@pytest.mark.asyncio
async def test_new_customer_tiffin(tiffin_business):
    """New customer ordering for the first time."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "new customer")

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="Amir Khan", role_hint="customer")
    assert res["status"] == "none"

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Trial Thali",
        entity_id=res["create_new_id"], quoted_amount_paise=12000, status="done")
    assert "id" in cmt


@pytest.mark.asyncio
async def test_alt_name_vendor_match(tiffin_business):
    """'shivalik' alt name should match 'Shivalik Suppliers'"""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "vendor")

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="shivalik", role_hint="vendor")
    assert res["status"] == "match"
    assert res["entity"]["id"] == tiffin_business["vendors"]["shivalik"]["id"]


@pytest.mark.asyncio
async def test_multiple_deliveries_one_day(tiffin_business, future_time):
    """Multiple delivery orders in a day."""
    biz_id = tiffin_business["id"]
    rohan = tiffin_business["customers"]["rohan"]
    rhea = tiffin_business["customers"]["rhea"]

    for customer in [rohan, rhea]:
        msg = create_message(biz_id, f"delivery {customer['display_name']}")
        cmt = await log_commitment(
            business_id=biz_id, source_message_id=msg["id"],
            kind="order", title="Thali", status="pending",
            entity_id=customer["id"], scheduled_at=future_time)
        assert "id" in cmt


@pytest.mark.asyncio
async def test_cash_collection_end_of_day(tiffin_business):
    """Record multiple cash collections at end of day."""
    biz_id = tiffin_business["id"]
    rohan = tiffin_business["customers"]["rohan"]
    rhea = tiffin_business["customers"]["rhea"]

    total = 0
    for customer, amount in [(rohan, 12000), (rhea, 15000)]:
        msg = create_message(biz_id, f"cash {customer['display_name']}")
        txn = await log_transaction(
            business_id=biz_id, source_message_id=msg["id"],
            direction="in", amount_paise=amount, method="cash",
            entity_id=customer["id"])
        assert "id" in txn
        total += amount
    assert total == 27000


@pytest.mark.asyncio
async def test_update_order_quantity(tiffin_business, future_time):
    """Update order details."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "order change")
    rhea = tiffin_business["customers"]["rhea"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="25x Veg Thali",
        entity_id=rhea["id"], scheduled_at=future_time,
        quoted_amount_paise=300000)

    msg2 = create_message(biz_id, "update qty")
    upd = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"title": "30x Veg Thali", "quoted_amount_paise": 360000})
    assert upd["status"] == "updated"


@pytest.mark.asyncio
async def test_delivery_done(tiffin_business, future_time):
    """Mark delivery as done."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "delivered")
    rohan = tiffin_business["customers"]["rohan"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Evening Thali", status="in_progress",
        entity_id=rohan["id"], scheduled_at=future_time)

    msg2 = create_message(biz_id, "done")
    upd = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"status": "done"})
    assert upd["status"] == "updated"


@pytest.mark.asyncio
async def test_resolve_rohan_bhai(tiffin_business):
    """'Rohan bhai' should match via alt_names."""
    biz_id = tiffin_business["id"]
    msg = create_message(biz_id, "resolve")

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="rohan bhai", role_hint="customer")
    assert res["status"] == "match"
    assert res["entity"]["id"] == tiffin_business["customers"]["rohan"]["id"]
