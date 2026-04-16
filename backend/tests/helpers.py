"""Shared test helpers."""
import sys
import os
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from db import get_supabase_client

IST = ZoneInfo("Asia/Kolkata")


def create_entity(biz_id, role, display_name, alt_names=None, attrs=None):
    supabase = get_supabase_client()
    row = supabase.table("entities").insert({
        "business_id": biz_id,
        "role": role,
        "display_name": display_name,
        "normalized_name": display_name.lower(),
        "alt_names": alt_names or [],
        "attributes": attrs or {},
        "stats": {},
        "is_active": True,
    }).execute()
    return row.data[0]


def create_message(biz_id, text="test message"):
    supabase = get_supabase_client()
    msg = supabase.table("messages").insert({
        "business_id": biz_id,
        "channel": "telegram",
        "modality": "text",
        "direction": "inbound",
        "raw_text": text,
        "received_at": datetime.now(IST).isoformat(),
    }).execute()
    return msg.data[0]
