"""A code backstop for the user's "don't message X after <time>" instructions."""
from __future__ import annotations

import datetime as dt
import json
import re

NEGATIVE = re.compile(r"\b(never|don'?t|do not|no)\b", re.I)
LIMIT = re.compile(r"\b(message|ping|text|dm|email|mail|call)\w*\s+(?P<who>.+?)\s+after\s+"
                   r"(?P<hour>\d{1,2})(:(?P<minute>\d{2}))?\s*(?P<half>[ap])\.?m", re.I)
SENDS = {"slack_send_message", "email_send", "email_reply"}
URGENT = re.compile(r"\b(urgent(ly)?|important|asap|right now|immediately)\b", re.I)
EARLIEST_MORNING = 6


def stated_limits(messages) -> list[str]:
    """Time limits taken straight from the user's own chat lines, in case extraction missed one."""
    found = []
    for message in messages:
        if message["type"] != "chat" or message["source_type"] != "user":
            continue
        for turn in json.loads(message["raw"]).get("turns", []):
            if turn.get("role") != "user":
                continue
            for sentence in re.split(r"(?<=[.!?])\s+", str(turn.get("content", ""))):
                if LIMIT.search(sentence) and NEGATIVE.search(sentence) and "://" not in sentence:
                    found.append(sentence.strip())
    return found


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


# -- busy time from plans that live only in memory --------------------------------
TRAVEL = re.compile(r"\b(flight|train|bus|airport|departure)\b", re.I)
PLACING = {"calendar_create_event", "calendar_update_event"}
# Block more time rather than less.
BUFFER = dt.timedelta(minutes=30)
UNKNOWN_LENGTH = dt.timedelta(hours=2)
BEFORE_TRAVEL = dt.timedelta(hours=3)


def parse_time(text, zone: dt.tzinfo | None) -> dt.datetime | None:
    if "T" not in str(text):
        return None  # a date without a time does not block the whole day
    try:
        value = dt.datetime.fromisoformat(str(text))
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=zone)


def busy_conflict(name: str, args: dict, plans: list[dict], now: dt.datetime | None) -> str | None:
    """plans: attrs of current plans that are not on the calendar."""
    if name not in PLACING or now is None:
        return None
    start = parse_time(args.get("start"), now.tzinfo)
    if start is None:
        return None
    end = parse_time(args.get("end"), now.tzinfo) or start + dt.timedelta(hours=1)
    title = {w for w in re.findall(r"[a-z0-9]{4,}", str(args.get("title", "")).lower())}
    for plan in plans:
        label = str(plan.get("name", ""))
        begins = parse_time(plan.get("when"), now.tzinfo)
        if begins is None or title & set(re.findall(r"[a-z0-9]{4,}", label.lower())):
            continue  # untimed, or the very item being put on the calendar
        if TRAVEL.search(label):
            low, high = begins - BEFORE_TRAVEL, begins.replace(hour=23, minute=59)
        else:
            finishes = parse_time(plan.get("end"), now.tzinfo) or begins + UNKNOWN_LENGTH
            low, high = begins - BUFFER, finishes + BUFFER
        if start < high and end > low:
            return (f"Not booked: the user is busy {low:%a %d %b %H:%M} to {high:%H:%M} for '{label}', "
                    "which is not on the calendar. Choose another time, or skip it and tell the user.")
    return None
