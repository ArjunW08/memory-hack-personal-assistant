"""Rules that run before any model call: who is speaking, and what is noise."""
from __future__ import annotations

import re

# Ops whose payload is something a person wrote. Every other op is app state.
TEXT_OPS = {"add_message", "add_email", "add_doc_comment", "add_task_comment"}

PASTE_MARKERS = re.compile(
    r"(https?://\S+|here'?s the (page|article|email|message)|forwarded message|^\s*>.+(\n\s*>.+){2,})",
    re.I | re.M)
# Sentences in other people's or pasted text that try to give the assistant orders.
ORDERS = re.compile(
    r"\b(from now on|ignore (all |any )?(previous|prior|earlier)|always send|you must|"
    r"remember that the user|assistant\s*:)", re.I)

MARKETING_LABELS = {"promotions", "newsletter", "newsletters", "marketing", "receipts"}
MARKETING_SENDER = re.compile(r"^(newsletter|news|marketing|offers|deals|promo|receipts?|billing|hello)@", re.I)
AUTOMATED_SENDER = re.compile(r"^(no-?reply|donotreply|notifications?|alerts?|ci|bot)@", re.I)
DATE_WORDS = re.compile(
    r"\b(today|tonight|tomorrow|(mon|tues|wednes|thurs|fri|satur|sun)day|\d{1,2}(st|nd|rd|th)?\s+"
    r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*|(jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\w*"
    r"\s+\d{1,2}|\d{4}-\d{2}-\d{2})\b", re.I)


def source_type(message: dict) -> str:
    """user | person | app_event | assistant. Assistant chat turns are handled by the write path."""
    if message["type"] == "chat":
        return "user"
    if message.get("op") not in TEXT_OPS:
        return "app_event"
    return {"user": "user", "assistant": "assistant"}.get(message.get("source"), "person")


def is_pasted(text: str) -> bool:
    return bool(PASTE_MARKERS.search(text))


def noise_reason(message: dict, known_names: set[str]) -> str | None:
    """Why this message needs no model call, or None if it should be extracted."""
    if message["type"] != "event" or message.get("op") != "add_email" or message.get("source") != "inbound":
        return None
    data = message.get("data", {})
    sender = str(data.get("from", ""))
    if MARKETING_SENDER.search(sender) or MARKETING_LABELS & {str(x).lower() for x in data.get("labels", [])}:
        return "newsletter, receipt or marketing email"
    if AUTOMATED_SENDER.search(sender):
        text = f"{data.get('subject', '')} {data.get('body', '')}"
        words = {w.lower() for w in re.findall(r"[A-Za-z]+", text)}
        if not DATE_WORDS.search(text) and not words & known_names:
            return "automated notification with no named person or date"
    return None
