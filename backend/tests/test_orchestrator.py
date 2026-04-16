"""Tests for orchestrator — mocks Claude API."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.asyncio
@patch("orchestrator.client")
async def test_simple_text_response(mock_client, salon_business, test_message):
    """Orchestrator returns text when Claude says end_turn."""
    mock_response = MagicMock()
    mock_response.content = [MagicMock(type="text", text="Sab theek hai!")]
    mock_response.stop_reason = "end_turn"
    mock_response.usage = MagicMock(input_tokens=100, output_tokens=20)
    mock_client.messages.create = AsyncMock(return_value=mock_response)

    from orchestrator import run
    result = await run(
        business_id=salon_business["id"],
        session_id="test_orch_1",
        user_message_text="hello",
        source_message_id=test_message["id"])
    assert result["reply_text"] == "Sab theek hai!"
    assert result["turns"] >= 1


@pytest.mark.asyncio
@patch("orchestrator.client")
async def test_tool_call_and_response(mock_client, salon_business, test_message):
    """Orchestrator handles tool_use then end_turn."""
    # First call: Claude wants to use a tool
    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.id = "tool_1"
    tool_block.name = "resolve_entity"
    tool_block.input = {
        "raw_name": "Priya", "role_hint": "customer",
        "business_id": salon_business["id"],
        "source_message_id": test_message["id"],
    }
    first_response = MagicMock()
    first_response.content = [tool_block]
    first_response.stop_reason = "tool_use"
    first_response.usage = MagicMock(input_tokens=200, output_tokens=50)

    # Second call: Claude returns text
    text_block = MagicMock()
    text_block.type = "text"
    text_block.text = "Found Priya!"
    second_response = MagicMock()
    second_response.content = [text_block]
    second_response.stop_reason = "end_turn"
    second_response.usage = MagicMock(input_tokens=300, output_tokens=30)

    mock_client.messages.create = AsyncMock(side_effect=[first_response, second_response])

    from orchestrator import run
    result = await run(
        business_id=salon_business["id"],
        session_id="test_orch_2",
        user_message_text="Priya ka haircut done",
        source_message_id=test_message["id"])
    assert "Priya" in result["reply_text"]
    assert result["turns"] >= 2


@pytest.mark.asyncio
@patch("orchestrator.client")
async def test_max_turns_cap(mock_client, salon_business, test_message):
    """Orchestrator should stop after max turns."""
    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.id = "tool_loop"
    tool_block.name = "resolve_entity"
    tool_block.input = {
        "raw_name": "LoopTest", "role_hint": "customer",
        "business_id": salon_business["id"],
        "source_message_id": test_message["id"],
    }
    loop_response = MagicMock()
    loop_response.content = [tool_block]
    loop_response.stop_reason = "tool_use"
    loop_response.usage = MagicMock(input_tokens=200, output_tokens=50)

    # Always return tool_use — should hit max turns
    mock_client.messages.create = AsyncMock(return_value=loop_response)

    from orchestrator import run
    result = await run(
        business_id=salon_business["id"],
        session_id="test_orch_loop",
        user_message_text="loop test",
        source_message_id=test_message["id"])
    assert result["stop_reason"] == "max_turns"


@pytest.mark.asyncio
@patch("orchestrator.client")
async def test_claude_api_failure(mock_client, salon_business, test_message):
    """Orchestrator should handle Claude API errors."""
    mock_client.messages.create = AsyncMock(side_effect=Exception("API error"))

    from orchestrator import run
    with pytest.raises(Exception):
        await run(
            business_id=salon_business["id"],
            session_id="test_orch_err",
            user_message_text="error test",
            source_message_id=test_message["id"])


@pytest.mark.asyncio
@patch("orchestrator.client")
async def test_empty_text_response(mock_client, salon_business, test_message):
    """If Claude returns empty text, handle gracefully."""
    mock_response = MagicMock()
    mock_response.content = [MagicMock(type="text", text="")]
    mock_response.stop_reason = "end_turn"
    mock_response.usage = MagicMock(input_tokens=100, output_tokens=5)
    mock_client.messages.create = AsyncMock(return_value=mock_response)

    from orchestrator import run
    result = await run(
        business_id=salon_business["id"],
        session_id="test_orch_empty",
        user_message_text="hi",
        source_message_id=test_message["id"])
    assert result["reply_text"] == ""


@pytest.mark.asyncio
@patch("orchestrator.client")
async def test_multiple_text_blocks(mock_client, salon_business, test_message):
    """Claude can return multiple text blocks."""
    block1 = MagicMock(type="text", text="Part 1. ")
    block2 = MagicMock(type="text", text="Part 2.")
    mock_response = MagicMock()
    mock_response.content = [block1, block2]
    mock_response.stop_reason = "end_turn"
    mock_response.usage = MagicMock(input_tokens=100, output_tokens=30)
    mock_client.messages.create = AsyncMock(return_value=mock_response)

    from orchestrator import run
    result = await run(
        business_id=salon_business["id"],
        session_id="test_orch_multi",
        user_message_text="hi",
        source_message_id=test_message["id"])
    assert "Part 1" in result["reply_text"]
    assert "Part 2" in result["reply_text"]
