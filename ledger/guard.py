"""A code backstop for the user's "don't message X after <time>" instructions."""
from __future__ import annotations

import datetime as dt
import re

NEGATIVE = re.compile(r"\b(never|don'?t|do not|no)\b", re.I)
LIMIT = re.compile(r"\b(message|ping|text|dm|email|mail|call)\w*\s+(?P<who>.+?)\s+after\s+"
                   r"(?P<hour>\d{1,2})(:(?P<minute>\d{2}))?\s*(?P<half>[ap])\.?m", re.I)
SENDS = {"slack_send_message", "email_send", "email_reply"}
URGENT = re.compile(r"\b(urgent(ly)?|important|asap|right now|immediately)\b", re.I)
EARLIEST_MORNING = 6


def blocked(name: str, args: dict, instructions: list[str], now: dt.datetime | None, request: str) -> str | None:
    """Why this send must not happen now, or None."""
    if name not in SENDS or now is None or URGENT.search(request):
        return None
    recipient = " ".join(str(args.get(k, "")) for k in ("to", "channel", "cc", "thread_id")).lower()
    for text in instructions:
        found = LIMIT.search(text)
        if not found or not NEGATIVE.search(text):
            continue
        hour = int(found["hour"]) % 12 + (12 if found["half"].lower() == "p" else 0)
        late = (now.hour, now.minute) >= (hour, int(found["minute"] or 0)) or now.hour < EARLIEST_MORNING
        names = [w for w in re.findall(r"[a-z]+", found["who"].lower()) if len(w) > 2]
        # A channel post reaches the person too when the text names them.
        reached = recipient + (" " + str(args.get("text", "")).lower() if "#" in recipient else "")
        if late and any(n in reached for n in names):
            return (f"Not sent: the user's instruction is '{text}' and it is {now:%H:%M}. "
                    "Use slack_schedule_message for the next morning, or set a reminder.")
    return None
