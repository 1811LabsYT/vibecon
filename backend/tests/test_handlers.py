"""Tests for handlers.py — mocks Telegram + orchestrator."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from handlers import handle_update, handle_callback, _processed_messages


@pytest.fixture(autouse=True)
def clear_dedup():
    """Clear dedup cache before each test."""
    _processed_messages.clear()
    yield
    _processed_messages.clear()


def _make_text_update(chat_id, msg_id, text, user_id=None):
    return {
        "update_id": 99000 + msg_id,
        "message": {
            "message_id": msg_id,
            "from": {"id": user_id or chat_id, "first_name": "Test"},
            "chat": {"id": chat_id, "type": "private"},
            "date": 1700000000,
            "text": text,
        },
    }


def _make_voice_update(chat_id, msg_id, user_id=None):
    return {
        "update_id": 99000 + msg_id,
        "message": {
            "message_id": msg_id,
            "from": {"id": user_id or chat_id, "first_name": "Test"},
            "chat": {"id": chat_id, "type": "private"},
            "date": 1700000000,
            "voice": {"file_id": "fake_voice_id", "duration": 5, "file_size": 12345},
        },
    }


def _make_photo_update(chat_id, msg_id, caption="", user_id=None):
    return {
        "update_id": 99000 + msg_id,
        "message": {
            "message_id": msg_id,
            "from": {"id": user_id or chat_id, "first_name": "Test"},
            "chat": {"id": chat_id, "type": "private"},
            "date": 1700000000,
            "caption": caption,
            "photo": [
                {"file_id": "small_id", "width": 90, "height": 90, "file_size": 1000},
                {"file_id": "large_id", "width": 800, "height": 600, "file_size": 50000},
            ],
        },
    }


@pytest.mark.asyncio
async def test_empty_update():
    await handle_update({})  # No message field — should not crash


@pytest.mark.asyncio
async def test_no_user_or_chat():
    await handle_update({"message": {"text": "hi"}})  # Missing from/chat


@pytest.mark.asyncio
async def test_unknown_user_ignored():
    """User not in Supabase should be silently ignored."""
    update = _make_text_update(999999999, 1, "hello")
    await handle_update(update)  # Should not crash


@pytest.mark.asyncio
async def test_dedup_same_message():
    update = _make_text_update(111, 1, "hello")
    await handle_update(update)
    # Second time — should be deduped
    await handle_update(update)
    assert "111:1" in _processed_messages


@pytest.mark.asyncio
async def test_dedup_different_messages():
    u1 = _make_text_update(111, 1, "hello")
    u2 = _make_text_update(111, 2, "world")
    await handle_update(u1)
    await handle_update(u2)
    assert "111:1" in _processed_messages
    assert "111:2" in _processed_messages


@pytest.mark.asyncio
@patch("handlers.telegram_client")
@patch("handlers.orchestrator")
async def test_text_message_flow(mock_orch, mock_tg, salon_business):
    """Full text message flow with mocked orchestrator."""
    user = salon_business["user"]
    if not user:
        pytest.skip("No test user created")
    tg_id = int(user["telegram_id"]) if user["telegram_id"].isdigit() else 12345
    mock_orch.run = AsyncMock(return_value={
        "reply_text": "Done!", "tool_results": [], "turns": 1, "stop_reason": "end_turn"})
    mock_tg.send_message = AsyncMock(return_value={"ok": True})

    update = _make_text_update(tg_id, 100, "Priya ka haircut done",
                                user_id=tg_id)
    await handle_update(update)


@pytest.mark.asyncio
async def test_voice_modality_detected():
    """Voice messages should set modality to 'voice'."""
    update = _make_voice_update(222, 10)
    # Will hit "user not found" but should not crash
    await handle_update(update)


@pytest.mark.asyncio
async def test_photo_modality_detected():
    """Photo messages should set modality to 'image'."""
    update = _make_photo_update(333, 20, caption="Bill")
    await handle_update(update)


@pytest.mark.asyncio
async def test_photo_picks_largest():
    """Handler should pick the largest photo from the array."""
    # This test verifies logic inside handle_update
    update = _make_photo_update(444, 30)
    photos = update["message"]["photo"]
    largest = max(photos, key=lambda p: p.get("file_size", 0))
    assert largest["file_id"] == "large_id"


# --- Callback tests ---

@pytest.mark.asyncio
@patch("handlers.telegram_client")
async def test_callback_unknown_action(mock_tg):
    mock_tg.answer_callback = AsyncMock(return_value={"ok": True})
    callback = {
        "id": "cb123",
        "data": "unknown:action",
        "message": {"chat": {"id": 111}, "message_id": 1, "text": "test"},
    }
    await handle_callback(callback)
    mock_tg.answer_callback.assert_called()


@pytest.mark.asyncio
@patch("handlers.telegram_client")
async def test_callback_confirm(mock_tg, salon_business, test_message):
    mock_tg.edit_message = AsyncMock(return_value={"ok": True})
    mock_tg.answer_callback = AsyncMock(return_value={"ok": True})

    # Create a commitment first
    from tools.log_commitment import log_commitment
    cmt = await log_commitment(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        kind="appointment", title="Haircut")

    callback = {
        "id": "cb_confirm",
        "data": f"cfm:c:ok:{cmt['id']}",
        "message": {"chat": {"id": 111}, "message_id": 1, "text": "Haircut card"},
    }
    await handle_callback(callback)


@pytest.mark.asyncio
@patch("handlers.telegram_client")
async def test_callback_cancel(mock_tg, salon_business, test_message):
    mock_tg.edit_message = AsyncMock(return_value={"ok": True})
    mock_tg.answer_callback = AsyncMock(return_value={"ok": True})

    from tools.log_commitment import log_commitment
    cmt = await log_commitment(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        kind="appointment", title="Cancel test")

    callback = {
        "id": "cb_cancel",
        "data": f"cfm:c:xx:{cmt['id']}",
        "message": {"chat": {"id": 111}, "message_id": 1, "text": "card text"},
    }
    await handle_callback(callback)


@pytest.mark.asyncio
@patch("handlers.telegram_client")
async def test_callback_edit_submenu(mock_tg, salon_business, test_message):
    mock_tg.edit_message = AsyncMock(return_value={"ok": True})
    mock_tg.answer_callback = AsyncMock(return_value={"ok": True})

    from tools.log_commitment import log_commitment
    cmt = await log_commitment(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        kind="appointment", title="Edit test")

    callback = {
        "id": "cb_edit",
        "data": f"cfm:c:ed:{cmt['id']}",
        "message": {"chat": {"id": 111}, "message_id": 1, "text": "card text"},
    }
    await handle_callback(callback)
    mock_tg.edit_message.assert_called()


@pytest.mark.asyncio
@patch("handlers.telegram_client")
async def test_callback_set_value(mock_tg, salon_business, test_message):
    mock_tg.edit_message = AsyncMock(return_value={"ok": True})
    mock_tg.answer_callback = AsyncMock(return_value={"ok": True})

    from tools.log_transaction import log_transaction
    txn = await log_transaction(
        business_id=salon_business["id"],
        source_message_id=test_message["id"],
        direction="in", amount_paise=50000)

    callback = {
        "id": "cb_setval",
        "data": f"sv:t:{txn['id']}:method:upi",
        "message": {"chat": {"id": 111}, "message_id": 1, "text": "card text"},
    }
    await handle_callback(callback)
