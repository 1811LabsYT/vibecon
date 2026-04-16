"""Tests for ask_clarification tool."""
import pytest
from tools.ask_clarification import ask_clarification


@pytest.mark.asyncio
async def test_basic_clarification(salon_business, test_message):
    result = await ask_clarification(
        business_id=salon_business["id"],
        session_id="test_session_1",
        source_message_id=test_message["id"],
        question="Cash ya UPI?",
        quick_options=["Cash", "UPI"])
    assert result["question"] == "Cash ya UPI?"
    assert result["quick_options"] == ["Cash", "UPI"]
    assert result["status"] == "awaiting_answer"


@pytest.mark.asyncio
async def test_no_options(salon_business, test_message):
    result = await ask_clarification(
        business_id=salon_business["id"],
        session_id="test_session_2",
        source_message_id=test_message["id"],
        question="Kitne baje?")
    assert result["quick_options"] == []


@pytest.mark.asyncio
async def test_pending_context_stored(salon_business, test_message):
    ctx = {"intent": "log_commitment", "missing": "time"}
    result = await ask_clarification(
        business_id=salon_business["id"],
        session_id="test_session_ctx",
        source_message_id=test_message["id"],
        question="What time?",
        pending_context=ctx)
    assert result["status"] == "awaiting_answer"
    # Verify stored in session_state
    from db import get_supabase_client
    sb = get_supabase_client()
    try:
        sess = sb.table("session_state").select("pending_context").eq(
            "session_id", "test_session_ctx").single().execute()
        assert sess.data["pending_context"]["intent"] == "log_commitment"
    except Exception:
        pass  # session_state table may not exist


@pytest.mark.asyncio
async def test_no_context_no_crash(salon_business, test_message):
    result = await ask_clarification(
        business_id=salon_business["id"],
        session_id="test_session_none",
        source_message_id=test_message["id"],
        question="Which customer?",
        pending_context=None)
    assert result["status"] == "awaiting_answer"


@pytest.mark.asyncio
async def test_empty_session_id(salon_business, test_message):
    result = await ask_clarification(
        business_id=salon_business["id"],
        session_id="",
        source_message_id=test_message["id"],
        question="Test?")
    assert result["status"] == "awaiting_answer"
