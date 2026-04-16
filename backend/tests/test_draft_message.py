"""Tests for draft_message tool — mocks Claude Haiku."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.asyncio
@patch("tools.draft_message._client")
async def test_basic_draft(mock_client, salon_business, test_message):
    resp = MagicMock()
    resp.content = [MagicMock(text="Namaste Priya ji, kal aapka appointment hai.")]
    mock_client.messages.create = AsyncMock(return_value=resp)

    from tools.draft_message import draft_message
    result = await draft_message(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        recipient_entity_id=salon_business["customers"]["priya"]["id"],
        purpose="reminder", language="hi-en")
    assert result["status"] == "drafted"
    assert "Priya" in result["body"] or "Namaste" in result["body"]


@pytest.mark.asyncio
@patch("tools.draft_message._client")
async def test_draft_with_context(mock_client, salon_business, test_message):
    resp = MagicMock()
    resp.content = [MagicMock(text="Hi Sunita, your payment of Rs500 is pending.")]
    mock_client.messages.create = AsyncMock(return_value=resp)

    from tools.draft_message import draft_message
    result = await draft_message(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        recipient_entity_id=salon_business["customers"]["sunita"]["id"],
        purpose="payment_reminder", language="en",
        context_hint="Rs500 pending for last haircut")
    assert result["status"] == "drafted"
    assert result.get("body")


@pytest.mark.asyncio
@patch("tools.draft_message._client")
async def test_draft_stored_in_db(mock_client, salon_business, test_message):
    resp = MagicMock()
    resp.content = [MagicMock(text="Test message body")]
    mock_client.messages.create = AsyncMock(return_value=resp)

    from tools.draft_message import draft_message
    result = await draft_message(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        recipient_entity_id=salon_business["customers"]["priya"]["id"],
        purpose="followup", language="hi-en")
    if result.get("drafted_message_id"):
        from db import get_supabase_client
        sb = get_supabase_client()
        draft = sb.table("drafted_messages").select("*").eq(
            "id", result["drafted_message_id"]).single().execute()
        assert draft.data["body"] == "Test message body"


@pytest.mark.asyncio
@patch("tools.draft_message._client")
async def test_draft_llm_failure(mock_client, salon_business, test_message):
    mock_client.messages.create = AsyncMock(side_effect=Exception("API down"))

    from tools.draft_message import draft_message
    result = await draft_message(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        recipient_entity_id=salon_business["customers"]["priya"]["id"],
        purpose="reminder", language="hi-en")
    assert "error" in result


@pytest.mark.asyncio
@patch("tools.draft_message._client")
async def test_draft_includes_customer_context_in_prompt(mock_client, salon_business, test_message):
    """Verify the LLM prompt includes customer history."""
    resp = MagicMock()
    resp.content = [MagicMock(text="Hello!")]
    mock_client.messages.create = AsyncMock(return_value=resp)

    from tools.draft_message import draft_message
    await draft_message(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        recipient_entity_id=salon_business["customers"]["priya"]["id"],
        purpose="followup", language="hi-en")
    # Check the prompt sent to LLM includes customer name
    call_args = mock_client.messages.create.call_args
    prompt_text = call_args.kwargs["messages"][0]["content"]
    assert "Priya" in prompt_text
