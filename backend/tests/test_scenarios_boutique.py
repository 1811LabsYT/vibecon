"""Boutique business scenario tests."""
import pytest
from tests.helpers import create_message
from tools.resolve_entity import resolve_entity
from tools.log_commitment import log_commitment
from tools.log_transaction import log_transaction
from tools.update_entry import update_entry


@pytest.mark.asyncio
async def test_custom_order_saree(boutique_business, future_time):
    biz_id = boutique_business["id"]
    msg = create_message(biz_id, "saree order")
    ritika = boutique_business["customers"]["ritika"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Blue Silk Saree",
        entity_id=ritika["id"], scheduled_at=future_time,
        quoted_amount_paise=250000)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_vendor_payment_boutique(boutique_business):
    biz_id = boutique_business["id"]
    msg = create_message(biz_id, "vendor pay")
    vendor = boutique_business["vendors"]["surat"]

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="Surat Textiles", role_hint="vendor")
    assert res["status"] == "match"

    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg["id"],
        direction="out", amount_paise=500000, method="bank_transfer",
        entity_id=vendor["id"], category="stock_purchase")
    assert "id" in txn


@pytest.mark.asyncio
async def test_alt_name_vendor(boutique_business):
    """'surat wale' should match vendor."""
    biz_id = boutique_business["id"]
    msg = create_message(biz_id, "vendor alt")

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="surat wale", role_hint="vendor")
    assert res["status"] == "match"
    assert res["entity"]["id"] == boutique_business["vendors"]["surat"]["id"]


@pytest.mark.asyncio
async def test_customer_payment_upi(boutique_business):
    biz_id = boutique_business["id"]
    msg = create_message(biz_id, "payment")
    ritika = boutique_business["customers"]["ritika"]

    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg["id"],
        direction="in", amount_paise=90000, method="upi",
        entity_id=ritika["id"])
    assert "id" in txn


@pytest.mark.asyncio
async def test_order_with_alterations(boutique_business, future_time):
    biz_id = boutique_business["id"]
    msg = create_message(biz_id, "alteration order")
    ritika = boutique_business["customers"]["ritika"]

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Kurti Alteration - shorten sleeves",
        entity_id=ritika["id"], scheduled_at=future_time,
        quoted_amount_paise=20000,
        data={"alteration_type": "sleeve_shorten", "size": "M"})
    assert "id" in cmt


@pytest.mark.asyncio
async def test_new_customer_boutique(boutique_business):
    biz_id = boutique_business["id"]
    msg = create_message(biz_id, "new customer")

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="Meera Patel", role_hint="customer")
    assert res["status"] == "none"

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Printed Kurti",
        entity_id=res["create_new_id"], status="done",
        quoted_amount_paise=60000)
    assert "id" in cmt


@pytest.mark.asyncio
async def test_partial_payment_boutique(boutique_business):
    biz_id = boutique_business["id"]
    ritika = boutique_business["customers"]["ritika"]
    msg = create_message(biz_id, "order + advance")

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Custom Bridal Lehenga",
        entity_id=ritika["id"], quoted_amount_paise=1500000)

    msg2 = create_message(biz_id, "advance")
    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg2["id"],
        direction="in", amount_paise=500000, method="upi",
        entity_id=ritika["id"], commitment_id=cmt["id"],
        is_advance=True)
    assert "id" in txn


@pytest.mark.asyncio
async def test_ritika_ben_alt_name(boutique_business):
    """'ritika ben' in alt_names."""
    biz_id = boutique_business["id"]
    msg = create_message(biz_id, "alt name")

    res = await resolve_entity(
        business_id=biz_id, source_message_id=msg["id"],
        raw_name="ritika ben", role_hint="customer")
    assert res["status"] == "match"
    assert res["entity"]["id"] == boutique_business["customers"]["ritika"]["id"]


@pytest.mark.asyncio
async def test_order_ready_status_update(boutique_business, future_time):
    biz_id = boutique_business["id"]
    ritika = boutique_business["customers"]["ritika"]
    msg = create_message(biz_id, "order ready")

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Salwar Set",
        entity_id=ritika["id"], scheduled_at=future_time)

    msg2 = create_message(biz_id, "ready")
    upd = await update_entry(
        business_id=biz_id, source_message_id=msg2["id"],
        target_table="commitments", target_id=cmt["id"],
        changes={"status": "done"})
    assert upd["status"] == "updated"


@pytest.mark.asyncio
async def test_expense_recording_boutique(boutique_business):
    biz_id = boutique_business["id"]
    msg = create_message(biz_id, "expense")

    txn = await log_transaction(
        business_id=biz_id, source_message_id=msg["id"],
        direction="out", amount_paise=200000, method="cash",
        category="shop_rent")
    assert "id" in txn


@pytest.mark.asyncio
async def test_multiple_orders_same_customer(boutique_business, future_time):
    biz_id = boutique_business["id"]
    ritika = boutique_business["customers"]["ritika"]

    ids = []
    for title in ["Red Cotton Salwar", "Matching Dupatta", "Kurti Set"]:
        msg = create_message(biz_id, title)
        cmt = await log_commitment(
            business_id=biz_id, source_message_id=msg["id"],
            kind="order", title=title,
            entity_id=ritika["id"], scheduled_at=future_time)
        ids.append(cmt["id"])
    assert len(ids) == 3
    assert len(set(ids)) == 3  # All unique


@pytest.mark.asyncio
async def test_update_entity_attributes(boutique_business):
    biz_id = boutique_business["id"]
    ritika = boutique_business["customers"]["ritika"]
    msg = create_message(biz_id, "update attrs")

    result = await update_entry(
        business_id=biz_id, source_message_id=msg["id"],
        target_table="entities", target_id=ritika["id"],
        changes={"attributes": {"size": "L", "color_prefs": ["red", "blue", "green"]}})
    assert result["status"] == "updated"


@pytest.mark.asyncio
async def test_cross_business_isolation(salon_business, boutique_business):
    """Salon customers shouldn't appear in boutique queries."""
    salon_biz = salon_business["id"]
    boutique_biz = boutique_business["id"]
    msg = create_message(boutique_biz, "cross biz")

    res = await resolve_entity(
        business_id=boutique_biz, source_message_id=msg["id"],
        raw_name="Priya Sharma", role_hint="customer")
    # Priya is in salon, not boutique
    assert res["status"] == "none"


@pytest.mark.asyncio
async def test_order_with_deadline(boutique_business, future_time):
    biz_id = boutique_business["id"]
    ritika = boutique_business["customers"]["ritika"]
    msg = create_message(biz_id, "deadline order")

    cmt = await log_commitment(
        business_id=biz_id, source_message_id=msg["id"],
        kind="order", title="Wedding Saree - urgent",
        entity_id=ritika["id"], scheduled_at=future_time,
        data={"priority": "urgent", "event_date": "2026-06-15"})
    assert "id" in cmt
