"""Write path: log, label, filter, extract, reconcile, store."""
from __future__ import annotations

from .extract import extract
from .messages import to_row
from .reconcile import Writer
from .sources import is_pasted, noise_reason, source_type
from .store import Store


def ingest(store: Store, message: dict) -> None:
    source = source_type(message)
    store.log_message({**to_row(message), "source_type": source})  # logged first: the log is the truth
    if source == "app_event":
        Writer(store, message, source, pasted=False).app_event()
        return
    reason = noise_reason(message, store.known_names())
    if reason:
        store.audit(message["ts"], "filtered", {"message_id": message["id"], "reason": reason})
        return
    if message["type"] == "chat":
        written = "\n".join(t["content"] for t in message.get("turns", []) if t["role"] == "user")
    else:
        written = str(message.get("data", {}).get("text") or message.get("data", {}).get("body") or "")
    try:
        items = extract(message, [r["object"] for r in store.current("event")])
    except Exception as error:  # a failed extraction must not fail the message
        store.audit(message["ts"], "extraction_failed",
                    {"message_id": message["id"], "error": type(error).__name__})
        return
    Writer(store, message, source, pasted=is_pasted(written)).apply(items)
