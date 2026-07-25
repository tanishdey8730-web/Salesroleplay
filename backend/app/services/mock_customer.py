"""Dynamic offline "customer" generator (used only when LLM_PROVIDER=mock).

This is NOT a real LLM. It exists so the app is fully usable with zero API keys
while still avoiding canned/templated output. Instead of a fixed list of lines,
it composes each reply from:
  - the persona (temperament, objections, buying intent, competitors),
  - the industry profile (buyer language, pain points, stakeholders),
  - the difficulty (how hard the buyer pushes / concedes),
  - the FULL conversation history (stage, what was already said, anti-repetition).

When a real provider (OpenAI/etc.) is configured, this code is never called —
the prompt files drive the real model instead.
"""

from __future__ import annotations

import random
import re
from typing import Any

_STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "to", "of", "for", "in", "on", "with",
    "our", "your", "you", "we", "i", "it", "that", "this", "is", "are", "can",
    "will", "would", "could", "about", "how", "what", "so", "if", "at", "as",
    "have", "has", "do", "does", "hi", "hey", "hello", "im", "am", "me", "my",
}

# Temperament-driven emotional lead-ins. Multiple options per temperament so the
# opener varies turn to turn.
_TONE: dict[str, list[str]] = {
    "friendly": ["Thanks for reaching out.", "Happy to chat.", "Sure, I'm listening.", "Okay, go on."],
    "skeptical": ["Hmm.", "I've heard that before.", "Let me be honest.", "I'm not convinced yet."],
    "angry": ["Look,", "I don't have long.", "Frankly,", "Let's cut to it."],
    "budget": ["Money's tight, so", "Before anything,", "I'll be blunt about cost.", "Budget-wise,"],
    "busy": ["Quickly,", "I've got two minutes.", "Keep it short:", "In a rush, but"],
    "technical": ["Technically speaking,", "From an implementation angle,", "Let me dig in.", "Detail matters here."],
    "curious": ["Interesting.", "Tell me more.", "That's new to me.", "Go on."],
    "silent": ["...okay.", "Mm.", "I see.", "Right."],
}

_PROBES = [
    "What actually makes yours different from what we already use?",
    "How long does onboarding really take for a team our size?",
    "Who else in {industry} is getting results with this?",
    "What does this cost once we're past any intro pricing?",
    "How does it handle {pain}?",
    "Can you integrate with what we already run?",
]

_NEGOTIATION = [
    "I'd need a pilot before committing to anything annual.",
    "Can you do better on price if we sign this quarter?",
    "I'd have to run this past {stakeholder} before we move.",
    "Send me a case study and I'll consider a next step.",
    "If you can prove the ROI in numbers, I'm listening.",
]


def _tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-zA-Z][a-zA-Z\-]+", text.lower()) if w not in _STOPWORDS and len(w) > 2]


def _echo_word(text: str) -> str | None:
    """Pick a salient word from the salesperson's message to react to."""
    toks = _tokens(text)
    return max(toks, key=len) if toks else None


def _not_repeated(candidate: str, prior_customer: list[str]) -> bool:
    core = candidate.lower()[:40]
    return all(core not in p.lower() for p in prior_customer)


def generate_customer_reply(
    messages: list[dict[str, str]],
    persona: dict[str, Any],
    difficulty: str = "medium",
) -> str:
    """Compose a fresh, non-repetitive customer line from context."""
    sales_turns = [m["content"] for m in messages if m.get("role") in {"salesperson", "user"}]
    cust_turns = [m["content"] for m in messages if m.get("role") in {"customer", "assistant"}]
    turn = len(sales_turns)

    profile = persona.get("industry_profile") or {}
    industry = persona.get("industry") or "your industry"
    pains = profile.get("top_pain_points") or persona.get("pain_points") or ["your current bottlenecks"]
    stakeholders = profile.get("typical_stakeholders") or ["my team"]
    objections = persona.get("common_objections") or ["I'm not sure this is a fit."]
    temperament = str(persona.get("temperament") or persona.get("personality") or "skeptical").lower()
    tone_key = next((k for k in _TONE if k in temperament), "skeptical")

    # Deterministic-but-varied seed: changes every turn and with content.
    last_sales = sales_turns[-1] if sales_turns else ""
    rnd = random.Random(f"{turn}|{len(cust_turns)}|{last_sales[:30]}")

    def fill(text: str) -> str:
        return text.format(
            industry=industry,
            pain=rnd.choice(pains).lower(),
            stakeholder=rnd.choice(stakeholders),
        )

    tone = rnd.choice(_TONE[tone_key])
    echo = _echo_word(last_sales)

    # Stage machine driven by turn count + difficulty + buying intent.
    hard = difficulty == "hard"
    if turn <= 1:
        pain = rnd.choice(pains)
        body = (
            f"we've been dealing with {pain.lower()} and I'm cautious about new tools."
            if hard
            else f"{pain.lower()} is on my radar, so I'll hear you out."
        )
        candidates = [f"{tone} {body}"]
    elif turn <= 3:
        candidates = [f"{tone} " + fill(p) for p in _PROBES]
    elif turn <= 5:
        # Raise an objection we haven't used yet.
        fresh = [o for o in objections if _not_repeated(o, cust_turns)] or objections
        obj = rnd.choice(fresh)
        candidates = [f"{tone} {obj}", obj]
    else:
        pool = _NEGOTIATION if not hard else _NEGOTIATION + objections
        candidates = [fill(c) for c in pool]

    # If the salesperson said something concrete, react to it for realism.
    if echo and turn > 1 and rnd.random() < 0.6:
        candidates = [f"On the {echo} point - {c}" for c in candidates] + candidates

    # Anti-repetition: prefer candidates not already said.
    fresh = [c for c in candidates if _not_repeated(c, cust_turns)]
    choice = rnd.choice(fresh or candidates)
    return choice.strip()
