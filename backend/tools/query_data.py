import json
import re

from anthropic import AsyncAnthropic

from tools.registry import register
from db import get_supabase_client
from config import settings
from logger import get_logger

logger = get_logger("tools.query_data")

_client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY or "placeholder-key")

SCHEMA_SUMMARY = """
Tables (all scoped by business_id):
- entities: id, business_id, role (customer|staff|vendor|lead), display_name, normalized_name, phone, attributes JSONB, stats JSONB, is_active, created_at
- commitments: id, business_id, kind (appointment|order|reminder|follow_up|task), status (draft|pending|confirmed|in_progress|done|cancelled|no_show|overdue), entity_id, assignee_id, title, scheduled_at, completed_at, quoted_amount_paise, paid_amount_paise, balance_paise (generated), duration_minutes, data JSONB, needs_enrichment, created_at
- transactions: id, business_id, direction (in|out), amount_paise, method (cash|upi|card|bank_transfer|khata|other), entity_id, commitment_id, category, is_advance, is_refund, status ('active'|'voided'), occurred_at, needs_enrichment, created_at
- catalog_items: id, business_id, kind, name, price_paise, duration_minutes, is_active
Views:
- v_open_balances: business_id, commitment_id, kind, title, customer_name, balance_paise
- v_today_schedule: business_id, kind, status, title, scheduled_at, customer_name, assignee_name
- v_customer_card: entity_id, business_id, display_name, completed_count, last_visit_at, days_since_last, lifetime_value_paise, pending_balance_paise
- v_pending_enrichment: source_kind, id, business_id, summary, missing_fields, display_hint
- v_dormant_candidates: entity_id, business_id, display_name, days_since
"""


@register("query_data")
async def query_data(business_id: str, question: str, **_) -> dict:
    """Answer a natural-language question about business data using SQL."""
    supabase = get_supabase_client()

    # 1. Generate SQL from question
    sql_prompt = (
        "You are a SQL query generator. Given a natural-language question about a "
        "small business, generate a single PostgreSQL SELECT query.\n\n"
        f"Schema:\n{SCHEMA_SUMMARY}\n\n"
        f"Rules:\n"
        f"- ALWAYS filter by business_id = '{business_id}'\n"
        "- Only SELECT queries. Never INSERT/UPDATE/DELETE.\n"
        "- Use the views when they fit (e.g., v_open_balances for 'who owes me')\n"
        "- For 'today': use (now() AT TIME ZONE 'Asia/Kolkata')::date\n"
        "- For 'yesterday': today - 1, 'this week': date_trunc('week', ...), etc.\n"
        "- amount_paise is in paise; divide by 100 for rupees in output\n"
        "- For revenue: SUM transactions WHERE direction='in' AND status='active' AND NOT is_refund\n"
        "- For expenses: SUM transactions WHERE direction='out' AND status='active'\n"
        "- Return useful columns, not just aggregates when listing items\n\n"
        "Output ONLY the SQL query. No explanation, no markdown fences, no backticks."
    )

    try:
        sql_response = await _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=500,
            messages=[{"role": "user", "content": f"{sql_prompt}\n\nQuestion: {question}"}],
        )
        sql = sql_response.content[0].text.strip()
    except Exception as e:
        logger.error("query_data_sql_gen_failed", error=str(e))
        return {"error": f"SQL generation failed: {str(e)}"}

    # Clean up
    sql = sql.replace("```sql", "").replace("```", "").strip()

    # CRITICAL SAFETY CHECKS
    sql_upper = sql.upper()

    # Must start with SELECT or WITH
    if not (sql_upper.startswith("SELECT") or sql_upper.startswith("WITH")):
        return {"error": "non_select_query", "sql": sql}

    # Block dangerous keywords
    BLOCKED = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER",
               "TRUNCATE", "CREATE", "GRANT", "REVOKE", "COPY",
               "EXECUTE", "DO $$"]
    for word in BLOCKED:
        if re.search(r"\b" + word + r"\b", sql_upper):
            return {"error": "blocked_keyword", "keyword": word, "sql": sql}

    # Force business_id filter
    if str(business_id) not in sql:
        return {"error": "missing_business_filter", "sql": sql}

    # Force LIMIT
    if "LIMIT" not in sql_upper:
        sql = sql.rstrip(";") + " LIMIT 100"

    logger.info("query_data_sql", sql=sql, question=question)

    # 2. Execute SQL via RPC
    rows = None
    try:
        result = supabase.rpc("execute_raw_sql", {"query": sql}).execute()
        rows = result.data
    except Exception as e:
        logger.warning("query_data_rpc_failed", error=str(e), sql=sql)
        return {"error": f"SQL execution failed: {str(e)}", "sql": sql}

    # 3. Format result as natural language
    try:
        format_response = await _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            messages=[{
                "role": "user",
                "content": (
                    "Format this SQL result as a short natural-language answer in Hinglish. "
                    "Be concise — 1-2 sentences. Use ₹ symbol for amounts.\n\n"
                    f"Question: {question}\n"
                    f"SQL result: {json.dumps(rows[:20] if rows else [], default=str)}"
                ),
            }],
        )
        answer = format_response.content[0].text.strip()
    except Exception as e:
        logger.warning("query_data_format_failed", error=str(e))
        answer = f"Query returned {len(rows) if rows else 0} rows"

    return {
        "status": "ok",
        "sql": sql,
        "row_count": len(rows) if rows else 0,
        "natural_answer": answer,
        "raw_rows": rows[:10] if rows else [],
    }
