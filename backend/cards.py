def format_commitment_card(commitment, entity=None, assignee=None):
    """Returns (text: str, inline_keyboard: list[list[dict]])"""
    icon = {
        "appointment": "💇", "order": "📦", "reminder": "⏰",
        "follow_up": "🔔", "task": "📝",
    }.get(commitment.get("kind", ""), "📋")
    customer = entity["display_name"] if entity else "?"
    staff = assignee["display_name"] if assignee else None
    amount = commitment.get("quoted_amount_paise")
    amount_str = f"₹{amount // 100}" if amount else "?"
    status = commitment.get("status", "")

    lines = [f"{icon} *{commitment.get('title', '')}*"]
    lines.append(f"{customer} • {amount_str}")
    if staff:
        lines.append(f"Staff: {staff}")
    if status == "done":
        lines.append("Just now ✓")
    elif commitment.get("scheduled_at"):
        lines.append(f"📅 {commitment['scheduled_at'][:16]}")
    missing = commitment.get("missing_fields") or []
    if missing:
        labels = [f.replace("_id", "").replace("_", " ") for f in missing]
        lines.append(f"_{', '.join(labels)}?_")

    cid = commitment["id"]
    keyboard = [
        [
            {"text": "✅ Confirm", "callback_data": f"cfm:c:ok:{cid}"},
            {"text": "✏️ Edit", "callback_data": f"cfm:c:ed:{cid}"},
        ],
        [{"text": "❌ Cancel", "callback_data": f"cfm:c:xx:{cid}"}],
    ]
    return "\n".join(lines), keyboard


def format_transaction_card(txn, entity=None):
    icon = "💰" if txn["direction"] == "in" else "💸"
    who = entity["display_name"] if entity else "?"
    amt = f"₹{txn['amount_paise'] // 100}"
    method = txn.get("method") or "?"

    lines = [f"{icon} {amt} {'received' if txn['direction'] == 'in' else 'paid'}"]
    lines.append(f"{who} • {method}")
    cat = txn.get("category")
    if cat:
        lines.append(f"Category: {cat}")
    missing = txn.get("missing_fields") or []
    if missing:
        labels = [f.replace("_id", "").replace("_", " ") for f in missing]
        lines.append(f"_{', '.join(labels)}?_")

    tid = txn["id"]
    keyboard = [
        [
            {"text": "✅ Confirm", "callback_data": f"cfm:t:ok:{tid}"},
            {"text": "✏️ Edit", "callback_data": f"cfm:t:ed:{tid}"},
        ],
        [{"text": "❌ Cancel", "callback_data": f"cfm:t:xx:{tid}"}],
    ]
    return "\n".join(lines), keyboard


def format_draft_card(draft_body, draft_id, recipient_name=None):
    lines = []
    if recipient_name:
        lines.append(f"📝 *Draft for {recipient_name}*")
    lines.append("")
    lines.append(draft_body)

    did = str(draft_id) if draft_id else "none"
    keyboard = [
        [
            {"text": "📋 Copy", "callback_data": f"dr:cp:{did}"},
            {"text": "✏️ Edit", "callback_data": f"dr:ed:{did}"},
        ],
        [
            {"text": "✅ Sent", "callback_data": f"dr:st:{did}"},
            {"text": "❌ Discard", "callback_data": f"dr:dl:{did}"},
        ],
    ]
    return "\n".join(lines), keyboard


def format_edit_submenu(target_type, target_id):
    tid = str(target_id)
    if target_type == "c":
        fields = [("Customer", "cust"), ("Amount", "amt"), ("Staff", "staff"),
                  ("Service", "svc"), ("Date", "date")]
    else:
        fields = [("Customer", "cust"), ("Amount", "amt"),
                  ("Method", "mthd"), ("Category", "cat")]
    keyboard = [
        [{"text": f"✏️ {label}", "callback_data": f"ed:{target_type}:{tid}:{key}"}]
        for label, key in fields
    ]
    keyboard.append(
        [{"text": "⬅️ Back", "callback_data": f"cfm:{target_type}:bk:{tid}"}]
    )
    return "Kya change karna hai?", keyboard



def format_clarification_card(question, quick_options=None):
    """Format a clarification question with quick-option buttons."""
    lines = [f"? {question}"]

    keyboard = []
    if quick_options:
        row = []
        for opt in quick_options:
            row.append({"text": str(opt), "callback_data": f"clarify:{str(opt)[:50]}"})
            if len(row) == 2:
                keyboard.append(row)
                row = []
        if row:
            keyboard.append(row)

    return "\n".join(lines), keyboard