"""Write path: log, label, filter, extract, reconcile, store."""
from __future__ import annotations

import re

from .extract import build_prompt, extract
from .forget import forget
from .lifecycle import sweep
from .llm import approx_tokens, clip
from .messages import to_row
from .reconcile import Writer
from .sources import is_pasted, noise_reason, source_type
from .store import Store

# Only used when extraction fails: a forget request must not be lost with it.
FORGET_REQUEST = re.compile(r"(^|[.!?]\s+)(actually |please |and |also )*(forget|delete|erase|remove)\s+(what|that|the|my|about|everything|all)\b", re.I)


def ingest(store: Store, message: dict) -> None:
    source = source_type(message)
    store.log_message({**to_row(message), "source_type": source})  # logged first: the log is the truth
    sweep(store, message["ts"])  # stream time has moved on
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
    names = [r["object"] for r in store.current("event")]
    open_rows = store.current("instruction") + store.with_status("undone")
    instructions = tuple(r["object"] for r in open_rows if r["predicate"] == "instruction")
    earlier: tuple = ()
    sender = str(message.get("data", {}).get("from") or "")
    if source == "person" and sender:
        # Earlier messages help tell an ordinary request from an order.
        before = [m["content"] for m in store.all_messages() if m["sender"] == sender and m["id"] != message["id"]]
        earlier = tuple(clip(text, 150) for text in before[-3:])
    try:
        items = extract(message, names, instructions, earlier)
    except Exception as error:  # a failed extraction must not fail the message
        store.audit(message["ts"], "extraction_failed",
                    {"message_id": message["id"], "error": type(error).__name__})
        if source in ("user", "assistant") and FORGET_REQUEST.search(written) and not is_pasted(written):
            spent = sum(approx_tokens(m["content"]) for m in build_prompt(message, names))
            forget(store, message["ts"], message["id"], written, budget=min(7600, 9600 - spent))
        return
    writer = Writer(store, message, source, pasted=is_pasted(written))
    requests = [i for i in items if i["type"] == "forget"]
    if requests and writer.trusted:  # only the user's own words can delete memory
        spent = sum(approx_tokens(m["content"]) for m in build_prompt(message, names, instructions, earlier))
        target = "; ".join(str(i.get("target", "")) for i in requests)
        forget(store, message["ts"], message["id"], target, budget=min(7600, 9600 - spent))
        return
    writer.apply([i for i in items if i["type"] != "forget"])
