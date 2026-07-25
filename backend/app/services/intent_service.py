"""Intent detection: route each user turn to the correct AI mode."""

from __future__ import annotations

import json
import logging
import re
from typing import Literal

from app.services import prompt_service
from app.services.llm_service import LLMService, extract_json_object

logger = logging.getLogger(__name__)

Mode = Literal["customer", "sales_coach", "product_expert", "interview_coach"]

# Fast path heuristics — avoid an extra LLM call when intent is obvious.
_COACH = re.compile(
    r"\b(coach|tip|tips|strategy|strategies|how (do|should) i (sell|close|handle)|"
    r"objection handling|framework|spin selling|bant|meddic|give me (advice|feedback)|"
    r"help me (sell|pitch|improve)|teach me)\b",
    re.I,
)
_PRODUCT = re.compile(
    r"\b(explain (the )?product|what (is|does) (this|the) product|features?|"
    r"how does .+ work|medicine|medication|drug|dosage|side effects?|"
    r"product (overview|demo|comparison)|compare (it )?to)\b",
    re.I,
)
_INTERVIEW = re.compile(
    r"\b(mock interview|interview (me|prep|practice|question)|"
    r"behavioral question|system design interview|prepare me for (an )?interview)\b",
    re.I,
)
_BACK_TO_CUSTOMER = re.compile(
    r"\b(back to (the )?roleplay|resume roleplay|continue as (the )?customer|"
    r"stay in character|let'?s (keep )?selling|continue (the )?pitch)\b",
    re.I,
)


def heuristic_mode(message: str) -> Mode | None:
    text = (message or "").strip()
    if not text:
        return None
    if _BACK_TO_CUSTOMER.search(text):
        return "customer"
    if _INTERVIEW.search(text):
        return "interview_coach"
    if _PRODUCT.search(text):
        return "product_expert"
    if _COACH.search(text):
        return "sales_coach"
    return None


async def detect_mode(
    message: str,
    history: list[dict[str, str]] | None = None,
    *,
    llm: LLMService | None = None,
    default: Mode = "customer",
) -> Mode:
    """Detect conversation mode. Uses heuristics first, then LLM JSON classify if needed."""
    guessed = heuristic_mode(message)
    if guessed:
        logger.info("intent heuristic -> %s", guessed)
        return guessed

    # Short pitch-like messages stay in customer mode without an extra call.
    if len(message.split()) < 40 and not message.strip().endswith("?"):
        return default

    service = llm or LLMService()
    # Only attempt LLM classify when a real provider is configured.
    try:
        if service.provider == "mock":
            return default
        system = prompt_service.build_intent_router_prompt()
        recent = (history or [])[-6:]
        payload = [
            *recent,
            {"role": "salesperson", "content": f"Classify this message:\n{message}"},
        ]
        raw = await service.chat(system=system, messages=payload, temperature=0.0, json_mode=True)
        data = extract_json_object(raw)
        mode = str(data.get("mode", default)).strip().lower()
        if mode in {"customer", "sales_coach", "product_expert", "interview_coach"}:
            logger.info("intent llm -> %s (%s)", mode, data.get("reason"))
            return mode  # type: ignore[return-value]
    except Exception:
        logger.exception("intent detection failed; defaulting to %s", default)
    return default
