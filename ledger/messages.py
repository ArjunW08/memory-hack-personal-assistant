"""Turn a SPEC.md message into a row of the message log."""
from __future__ import annotations

import json

APP_BY_OP = {
    "add_message": "slack",
    "add_email": "email",
    "add_person": "contacts",
    "add_event": "calendar",
    "update_event": "calendar",
    "cancel_event": "calendar",
    "rsvp_event": "calendar",
    "add_doc": "docs",
    "update_doc": "docs",
    "add_doc_comment": "docs",
    "add_task": "tasks",
    "update_task": "tasks",
    "add_task_comment": "tasks",
    "add_reminder": "reminders",
    "complete_reminder": "reminders",
}


def to_row(message: dict) -> dict:
    if message["type"] == "chat":
        content = "\n".join(f"{t['role']}: {t['content']}" for t in message.get("turns", []))
        app, op, event_source, sender = "chat", None, None, None
    else:
        data = message.get("data", {})
        op = message.get("op")
        app = APP_BY_OP.get(op, "other")
        event_source = message.get("source")
        sender = data.get("from") or data.get("author")
        content = json.dumps(data, ensure_ascii=False)
    return {
        "id": message["id"],
        "ts": message["ts"],
        "type": message["type"],
        "app": app,
        "op": op,
        "event_source": event_source,
        "sender": sender,
        "content": content,
        "raw": json.dumps(message, ensure_ascii=False),
    }
