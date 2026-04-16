"""Seed test data into Supabase for development.

Usage:
    cd /app/backend && python scripts/seed_dev_business.py

NOTE: Tables must already exist in Supabase. This script only INSERTs rows.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import get_supabase_client


def main():
    sb = get_supabase_client()
    if sb is None:
        print("ERROR: Could not connect to Supabase. Check credentials.")
        sys.exit(1)

    try:
        # Insert business
        biz_result = sb.table("businesses").insert({
            "name": "Dev Test Business",
        }).execute()

        if not biz_result.data:
            print("ERROR: Failed to insert business")
            sys.exit(1)

        business = biz_result.data[0]
        business_id = business["id"]
        print(f"Inserted business: {business['name']} (id={business_id})")

        # Insert users
        users_to_insert = [
            {"business_id": business_id, "telegram_id": "123456789", "name": "Dev User", "role": "owner"},
            {"business_id": business_id, "name": "Staff One", "role": "staff"},
            {"business_id": business_id, "name": "Customer One", "role": "customer"},
        ]

        for user_data in users_to_insert:
            result = sb.table("users").insert(user_data).execute()
            if result.data:
                u = result.data[0]
                print(f"  Inserted user: {u.get('name')} (role={u.get('role')}, id={u.get('id')})")
            else:
                print(f"  WARNING: Failed to insert user {user_data['name']}")

        print("\nSeeding complete.")

    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
