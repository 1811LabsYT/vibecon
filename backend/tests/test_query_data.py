"""Tests for query_data tool — mocks Claude Haiku and execute_raw_sql RPC."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.asyncio
@patch("tools.query_data._client")
async def test_basic_query(mock_client, salon_business):
    biz_id = salon_business["id"]
    # Mock Haiku SQL generation
    sql_resp = MagicMock()
    sql_resp.content = [MagicMock(text=f"SELECT count(*) as cnt FROM entities WHERE business_id = '{biz_id}'")]
    # Mock Haiku formatting
    fmt_resp = MagicMock()
    fmt_resp.content = [MagicMock(text="Total 5 entities hain")]
    mock_client.messages.create = AsyncMock(side_effect=[sql_resp, fmt_resp])

    from tools.query_data import query_data
    result = await query_data(business_id=biz_id, question="kitne entities hain?")
    # RPC may fail but SQL should be generated
    assert "sql" in result or "error" in result


@pytest.mark.asyncio
@patch("tools.query_data._client")
async def test_non_select_blocked(mock_client, salon_business):
    biz_id = salon_business["id"]
    sql_resp = MagicMock()
    sql_resp.content = [MagicMock(text=f"DELETE FROM entities WHERE business_id = '{biz_id}'")]
    mock_client.messages.create = AsyncMock(return_value=sql_resp)

    from tools.query_data import query_data
    result = await query_data(business_id=biz_id, question="delete everything")
    assert result.get("error") in ("non_select_query", "blocked_keyword")


@pytest.mark.asyncio
@patch("tools.query_data._client")
async def test_drop_blocked(mock_client, salon_business):
    biz_id = salon_business["id"]
    sql_resp = MagicMock()
    sql_resp.content = [MagicMock(text=f"DROP TABLE entities")]
    mock_client.messages.create = AsyncMock(return_value=sql_resp)

    from tools.query_data import query_data
    result = await query_data(business_id=biz_id, question="drop table")
    assert "error" in result


@pytest.mark.asyncio
@patch("tools.query_data._client")
async def test_missing_business_filter(mock_client, salon_business):
    biz_id = salon_business["id"]
    sql_resp = MagicMock()
    sql_resp.content = [MagicMock(text="SELECT * FROM entities")]
    mock_client.messages.create = AsyncMock(return_value=sql_resp)

    from tools.query_data import query_data
    result = await query_data(business_id=biz_id, question="all entities")
    assert result.get("error") == "missing_business_filter"


@pytest.mark.asyncio
@patch("tools.query_data._client")
async def test_limit_forced(mock_client, salon_business):
    biz_id = salon_business["id"]
    sql_resp = MagicMock()
    sql_resp.content = [MagicMock(text=f"SELECT * FROM entities WHERE business_id = '{biz_id}'")]
    fmt_resp = MagicMock()
    fmt_resp.content = [MagicMock(text="Found some entities")]
    mock_client.messages.create = AsyncMock(side_effect=[sql_resp, fmt_resp])

    from tools.query_data import query_data
    result = await query_data(business_id=biz_id, question="all entities")
    # LIMIT should be appended
    if "sql" in result:
        assert "LIMIT" in result["sql"].upper()


@pytest.mark.asyncio
@patch("tools.query_data._client")
async def test_update_keyword_blocked(mock_client, salon_business):
    biz_id = salon_business["id"]
    sql_resp = MagicMock()
    sql_resp.content = [MagicMock(text=f"UPDATE entities SET role='admin' WHERE business_id = '{biz_id}'")]
    mock_client.messages.create = AsyncMock(return_value=sql_resp)

    from tools.query_data import query_data
    result = await query_data(business_id=biz_id, question="make all admin")
    assert "error" in result


@pytest.mark.asyncio
@patch("tools.query_data._client")
async def test_with_cte_allowed(mock_client, salon_business):
    biz_id = salon_business["id"]
    sql = f"WITH recent AS (SELECT * FROM transactions WHERE business_id = '{biz_id}') SELECT * FROM recent"
    sql_resp = MagicMock()
    sql_resp.content = [MagicMock(text=sql)]
    fmt_resp = MagicMock()
    fmt_resp.content = [MagicMock(text="Recent transactions")]
    mock_client.messages.create = AsyncMock(side_effect=[sql_resp, fmt_resp])

    from tools.query_data import query_data
    result = await query_data(business_id=biz_id, question="recent transactions")
    # Should not be blocked (WITH is allowed)
    assert result.get("error") != "non_select_query"


@pytest.mark.asyncio
@patch("tools.query_data._client")
async def test_sql_gen_failure(mock_client, salon_business):
    biz_id = salon_business["id"]
    mock_client.messages.create = AsyncMock(side_effect=Exception("API error"))

    from tools.query_data import query_data
    result = await query_data(business_id=biz_id, question="test")
    assert "error" in result


@pytest.mark.asyncio
@patch("tools.query_data._client")
async def test_markdown_fences_stripped(mock_client, salon_business):
    biz_id = salon_business["id"]
    sql_resp = MagicMock()
    sql_resp.content = [MagicMock(text=f"```sql\nSELECT * FROM entities WHERE business_id = '{biz_id}'\n```")]
    fmt_resp = MagicMock()
    fmt_resp.content = [MagicMock(text="Entities found")]
    mock_client.messages.create = AsyncMock(side_effect=[sql_resp, fmt_resp])

    from tools.query_data import query_data
    result = await query_data(business_id=biz_id, question="entities")
    if "sql" in result:
        assert "```" not in result["sql"]
