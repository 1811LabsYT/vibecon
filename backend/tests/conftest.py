import sys
import os
import pytest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# Ensure backend modules are importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from db import get_supabase_client
from tests.helpers import create_entity, create_message, IST


def _cleanup_business(supabase, biz_id):
    """Delete all data related to a business in FK-safe order."""
    tables = [
        "events", "confirmations", "drafted_messages", "transactions",
        "commitments", "messages", "entities", "catalog_items",
        "users", "session_state",
    ]
    for t in tables:
        try:
            supabase.table(t).delete().eq("business_id", biz_id).execute()
        except Exception:
            pass
    try:
        supabase.table("businesses").delete().eq("id", biz_id).execute()
    except Exception:
        pass


@pytest.fixture
def supabase():
    return get_supabase_client()


@pytest.fixture
def salon_business():
    """Salon with 2 staff, 3 customers, 4 catalog services."""
    supabase = get_supabase_client()
    biz = supabase.table("businesses").insert({
        "name": "Test Glow Salon",
        "archetype": "salon",
        "owner_phone": "+919999900001",
        "owner_name": "Meenakshi",
        "language_pref": "hi-en",
        "timezone": "Asia/Kolkata",
        "config": {"shop_open": "10:00", "shop_close": "20:00"},
    }).execute()
    biz_id = biz.data[0]["id"]

    lakshmi = create_entity(biz_id, "staff", "Lakshmi",
        attrs={"commission_pct": 30, "weekly_off": "Tuesday"})
    meena_staff = create_entity(biz_id, "staff", "Meena",
        attrs={"commission_pct": 25})
    priya = create_entity(biz_id, "customer", "Priya Sharma",
        alt_names=["priya", "priya ben"],
        attrs={"birthday": "2026-05-01", "preferred_stylist": "Lakshmi"})
    sunita = create_entity(biz_id, "customer", "Sunita Gupta",
        alt_names=["sunita", "sunita ji"])
    anjali = create_entity(biz_id, "customer", "Anjali Mehta",
        alt_names=["anjali"])

    for name, price, dur in [
        ("Haircut", 50000, 30), ("Threading", 15000, 15),
        ("Hair Color", 180000, 90), ("Facial", 80000, 60)]:
        try:
            supabase.table("catalog_items").insert({
                "business_id": biz_id, "kind": "service",
                "name": name, "normalized_name": name.lower(),
                "price_paise": price, "duration_minutes": dur,
                "is_active": True,
            }).execute()
        except Exception:
            pass

    try:
        user = supabase.table("users").insert({
            "business_id": biz_id,
            "phone": "+919999900001",
            "display_name": "Meenakshi",
            "role": "owner",
            "telegram_id": "test_salon_owner",
        }).execute()
    except Exception:
        user = None

    data = {
        "id": biz_id,
        "staff": {"lakshmi": lakshmi, "meena": meena_staff},
        "customers": {"priya": priya, "sunita": sunita, "anjali": anjali},
        "user": user.data[0] if user else None,
    }
    yield data
    _cleanup_business(supabase, biz_id)


@pytest.fixture
def tiffin_business():
    """Tiffin/bakery business."""
    supabase = get_supabase_client()
    biz = supabase.table("businesses").insert({
        "name": "Test Amma Kitchen",
        "archetype": "tiffin",
        "owner_phone": "+919999900002",
        "owner_name": "Kamala",
        "language_pref": "hi-en",
        "timezone": "Asia/Kolkata",
        "config": {"delivery_slots": ["12:00-13:00", "19:00-20:00"]},
    }).execute()
    biz_id = biz.data[0]["id"]

    raju = create_entity(biz_id, "staff", "Raju", attrs={"role_type": "delivery_boy"})
    rohan = create_entity(biz_id, "customer", "Rohan",
        alt_names=["rohan bhai"], attrs={"dietary": "vegetarian"})
    rhea = create_entity(biz_id, "customer", "Rhea Mehta", alt_names=["rhea"])
    vendor = create_entity(biz_id, "vendor", "Shivalik Suppliers", alt_names=["shivalik"])

    for name, price in [("Thali (veg)", 12000), ("Thali (non-veg)", 15000),
                        ("Chocolate Truffle Cake 1kg", 160000), ("Cupcakes (dozen)", 80000)]:
        try:
            supabase.table("catalog_items").insert({
                "business_id": biz_id, "kind": "product",
                "name": name, "normalized_name": name.lower(),
                "price_paise": price, "is_active": True,
            }).execute()
        except Exception:
            pass

    data = {
        "id": biz_id,
        "staff": {"raju": raju},
        "customers": {"rohan": rohan, "rhea": rhea},
        "vendors": {"shivalik": vendor},
    }
    yield data
    _cleanup_business(supabase, biz_id)


@pytest.fixture
def boutique_business():
    """Owner-run boutique."""
    supabase = get_supabase_client()
    biz = supabase.table("businesses").insert({
        "name": "Test Kavita Boutique",
        "archetype": "boutique",
        "owner_phone": "+919999900003",
        "owner_name": "Kavita",
        "language_pref": "gu",
        "timezone": "Asia/Kolkata",
        "config": {"posts_to_status": True},
    }).execute()
    biz_id = biz.data[0]["id"]

    ritika = create_entity(biz_id, "customer", "Ritika",
        alt_names=["ritika ben"], attrs={"size": "M", "color_prefs": ["red", "blue"]})
    vendor = create_entity(biz_id, "vendor", "Surat Textiles", alt_names=["surat wale"])

    for name, price in [("Red Cotton Salwar", 90000), ("Blue Silk Saree", 250000),
                        ("Printed Kurti", 60000)]:
        try:
            supabase.table("catalog_items").insert({
                "business_id": biz_id, "kind": "product",
                "name": name, "normalized_name": name.lower(),
                "price_paise": price, "is_active": True,
            }).execute()
        except Exception:
            pass

    data = {
        "id": biz_id,
        "customers": {"ritika": ritika},
        "vendors": {"surat": vendor},
    }
    yield data
    _cleanup_business(supabase, biz_id)


@pytest.fixture
def test_message(salon_business):
    return create_message(salon_business["id"])


@pytest.fixture
def future_time():
    return (datetime.now(IST) + timedelta(days=1, hours=4)).isoformat()


@pytest.fixture
def past_time():
    return (datetime.now(IST) - timedelta(days=2)).isoformat()
