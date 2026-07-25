"""Conversation memory: build a compact digest of older turns.

The model only sees the last `max_history_messages` turns (a sliding window).
When a conversation runs longer than the window, earlier context is lost.
This service produces a cheap, deterministic (no-LLM) digest that is injected
into the system prompt so the persona "remembers" what was discussed —
e.g. objections already raised, prices mentioned, promises the salesperson made.
"""

from __future__ import annotations

import re
from typing import Any

_PRICE_RE = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?|\b\d+\s?(?:k|K)\b|\b\d+\s?(?:dollars|usd)\b")
_PROMISE_RE = re.compile(r"\b(guarantee|promise|include|free|discount|refund|trial|waive)\w*", re.I)


def build_digest(
    all_messages: list[dict[str, Any]],
    window: int,
) -> str | None:
    """Summarize turns that fall OUTSIDE the model's sliding window.

    Returns None when the whole conversation already fits in the window.
    """
    if len(all_messages) <= window:
        return None

    older = all_messages[:-window]
    sales_turns = [m["content"] for m in older if m.get("role") == "salesperson"]
    cust_turns = [m["content"] for m in older if m.get("role") == "customer"]

    prices: list[str] = []
    promises: list[str] = []
    for text in sales_turns:
        prices += _PRICE_RE.findall(text)
        if _PROMISE_RE.search(text):
            # keep the first sentence containing the promise
            snippet = text.strip().split(".")[0][:120]
            promises.append(snippet)

    lines = [
        f"CONVERSATION MEMORY (earlier {len(older)} messages, summarized):",
        f"- Turns so far: {len(sales_turns)} from salesperson, {len(cust_turns)} from you.",
    ]
    if prices:
        lines.append(f"- Prices/figures already discussed: {', '.join(dict.fromkeys(prices))}.")
    if promises:
        lines.append(f"- Commitments the salesperson made earlier: {'; '.join(promises[:3])}.")
    lines.append("Stay consistent with the above; do not contradict earlier statements.")
    return "\n".join(lines)
