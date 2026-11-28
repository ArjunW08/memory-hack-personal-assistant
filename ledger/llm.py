"""The only door to the model: OPENAI_BASE_URL / OPENAI_API_KEY / MODEL."""
from __future__ import annotations

import json
import os
import urllib.request

MAX_INPUT_TOKENS = 8000


def approx_tokens(text: str) -> int:
    """The gateway's estimate: ~4 ASCII characters per token, 1 per non-ASCII character."""
    ascii_n = sum(1 for ch in text if ord(ch) < 128)
    return max(1, ascii_n // 4 + (len(text) - ascii_n))


def clip(text: str, max_tokens: int) -> str:
    """Keep the start and the end of a long text so it fits in max_tokens."""
    if approx_tokens(text) <= max_tokens:
        return text
    keep = len(text)
    while keep > 0:
        keep = int(keep * 0.9)
        cut = text[: keep * 2 // 3] + "\n[...]\n" + text[len(text) - keep // 3:]
        if approx_tokens(cut) <= max_tokens:
            return cut
    return ""


def llm(messages, max_tokens: int = 500, temperature: float = 0.0, timeout: float = 20) -> str:
    """One chat completion through the allowed model, as text."""
    return chat(messages, max_tokens=max_tokens, temperature=temperature, timeout=timeout)["content"] or ""


def chat(messages, tools=None, max_tokens: int = 500, temperature: float = 0.0, timeout: float = 20) -> dict:
    """One chat completion through the allowed model. Returns the reply message."""
    # Read at call time: server.py loads .env before the first request.
    base = os.environ.get("OPENAI_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
    body = {"model": os.environ.get("MODEL", "deepseek/deepseek-v4.1-flash"), "messages": messages,
            "max_tokens": max_tokens, "temperature": temperature, "reasoning": {"effort": "none"}}
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(
        f"{base}/chat/completions", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {os.environ.get('OPENAI_API_KEY', '')}"},
        method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["choices"][0]["message"]
