"""Tests for cards.py formatting."""
import pytest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cards


def test_commitment_card_basic():
    cmt = {
        "id": "test-cmt-id",
        "kind": "appointment",
        "status": "pending",
        "title": "Haircut",
        "scheduled_at": "2026-05-01T14:00:00+05:30",
        "quoted_amount_paise": 50000,
    }
    entity = {"display_name": "Priya"}
    text, kb = cards.format_commitment_card(cmt, entity)
    assert "Haircut" in text
    assert "Priya" in text
    assert len(kb) > 0  # Has inline keyboard buttons


def test_commitment_card_no_entity():
    cmt = {
        "id": "test-cmt-id-2",
        "kind": "task",
        "status": "pending",
        "title": "Buy supplies",
    }
    text, kb = cards.format_commitment_card(cmt, None)
    assert "Buy supplies" in text
    assert len(kb) > 0


def test_commitment_card_done_status():
    cmt = {
        "id": "test-cmt-done",
        "kind": "appointment",
        "status": "done",
        "title": "Threading",
        "completed_at": "2026-05-01T15:00:00+05:30",
    }
    text, kb = cards.format_commitment_card(cmt, None)
    assert "Threading" in text


def test_transaction_card_basic():
    txn = {
        "id": "test-txn-id",
        "direction": "in",
        "amount_paise": 50000,
        "method": "cash",
        "occurred_at": "2026-05-01T14:00:00+05:30",
    }
    entity = {"display_name": "Priya"}
    text, kb = cards.format_transaction_card(txn, entity)
    assert "500" in text or "50000" in text  # Amount shown
    assert "Priya" in text
    assert len(kb) > 0


def test_transaction_card_no_entity():
    txn = {
        "id": "test-txn-id-2",
        "direction": "out",
        "amount_paise": 25000,
        "method": "upi",
    }
    text, kb = cards.format_transaction_card(txn, None)
    assert "250" in text or "25000" in text


def test_draft_card():
    text, kb = cards.format_draft_card(
        "Hello Priya, your appointment is tomorrow!",
        "draft-123", "Priya")
    assert "Hello Priya" in text or "Priya" in text
    assert len(kb) > 0


def test_edit_submenu_commitment():
    text, kb = cards.format_edit_submenu("c", "test-cmt-id")
    assert len(kb) > 0
    # Should have back button
    has_back = any(
        any("bk" in btn.get("callback_data", "") for btn in row)
        for row in kb
    )
    assert has_back


def test_edit_submenu_transaction():
    text, kb = cards.format_edit_submenu("t", "test-txn-id")
    assert len(kb) > 0


def test_callback_data_length():
    """Telegram limits callback_data to 64 bytes."""
    cmt = {
        "id": "12345678-1234-1234-1234-123456789012",
        "kind": "appointment", "status": "pending", "title": "Test",
    }
    _, kb = cards.format_commitment_card(cmt, None)
    for row in kb:
        for btn in row:
            data = btn.get("callback_data", "")
            assert len(data.encode("utf-8")) <= 64, f"callback_data too long: {data}"


def test_transaction_card_shows_direction():
    txn_in = {
        "id": "txn-in", "direction": "in",
        "amount_paise": 100000, "method": "cash",
    }
    txn_out = {
        "id": "txn-out", "direction": "out",
        "amount_paise": 50000, "method": "upi",
    }
    text_in, _ = cards.format_transaction_card(txn_in, None)
    text_out, _ = cards.format_transaction_card(txn_out, None)
    # They should be distinguishable
    assert text_in != text_out
