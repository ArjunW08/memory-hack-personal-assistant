"""When is an instruction finished? Open (current) -> done, or undone once overdue."""
from __future__ import annotations

import datetime as dt
import json

from .store import Store

# How long an app event waits for the user's own "I did it" before it counts alone.
# A starting value: the length has not been decided yet.
FALLBACK_HOURS = 24


def when(text, like: str) -> dt.datetime | None:
    """Parse a stored time. A date without a time means the end of that day."""
    try:
        value = dt.datetime.fromisoformat(str(text))
    except ValueError:
        return None
    if len(str(text)) <= 10:
        value = value.replace(hour=23, minute=59)
    return value if value.tzinfo else value.replace(tzinfo=dt.datetime.fromisoformat(like).tzinfo)


def finish(store: Store, row, attrs: dict, ts: str) -> None:
    attrs["finished_at"] = ts
    store.set_state(row["id"], "done", attrs)
    store.audit(ts, "instruction_done", {"record": row["id"]})


def progress(store: Store, row, state: str, due, proof: str, ts: str, message_id: str) -> None:
    """proof is 'said' (the user told the assistant) or 'event' (an app shows the user's action)."""
    attrs = json.loads(row["attrs"])
    if state == "rescheduled":
        # Only the user can reschedule, by telling the assistant.
        if proof == "said" and due:
            attrs["due"] = due
            attrs.pop("overdue_at", None)
            store.set_state(row["id"], "current", attrs)
            store.add_source(row["id"], message_id)
        return
    if row["status"] == "done" or attrs.get("recurring"):
        return
    attrs.setdefault("started_at", ts)
    if state == "done":
        attrs.setdefault(f"{proof}_done_at", ts)
    store.add_source(row["id"], message_id)
    if attrs.get("said_done_at") and attrs.get("event_done_at"):
        finish(store, row, attrs, ts)
    else:
        store.set_state(row["id"], row["status"], attrs)


def sweep(store: Store, now: str) -> None:
    """Run as stream time moves on: apply the fallback, then mark overdue instructions undone."""
    clock = when(now, now)
    for row in store.current("instruction"):
        attrs = json.loads(row["attrs"])
        if attrs.get("recurring"):
            continue
        confirmed = when(attrs.get("event_done_at"), now)
        if confirmed:
            if clock - confirmed >= dt.timedelta(hours=FALLBACK_HOURS):
                finish(store, row, attrs, now)
            continue  # still waiting for the user's confirmation
        due = when(attrs.get("due"), now)
        if due and clock > due:
            attrs["overdue_at"] = now
            store.set_state(row["id"], "undone", attrs)
            store.audit(now, "instruction_overdue", {"record": row["id"]})
