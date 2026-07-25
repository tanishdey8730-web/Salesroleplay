"""Dynamic prompt engineering: compose system prompts from templates + persona + difficulty + mode."""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from typing import Any

from app.core.config import PROMPTS_DIR

logger = logging.getLogger(__name__)


@lru_cache
def _read_prompt(name: str) -> str:
    path = PROMPTS_DIR / name
    return path.read_text(encoding="utf-8").strip()


def _global_rules() -> str:
    return _read_prompt("global_rules.txt")


def _persona_block(persona: dict[str, Any]) -> str:
    return f"""
YOUR IDENTITY (CUSTOMER PERSONA):
- Name / archetype: {persona.get('name')}
- Industry: {persona.get('industry')}
- Company size: {persona.get('company_size')}
- Temperament: {persona.get('temperament', persona.get('personality'))}
- Buying intent: {persona.get('buying_intent')}
- Budget: {persona.get('budget')}
- Communication style: {persona.get('communication_style')}
- Personality: {persona.get('personality')}
- Objection style: {persona.get('objection_style', 'raises concerns naturally')}
- Opening context: {persona.get('opening_context', 'A sales conversation has just started.')}
- Goals: {json.dumps(persona.get('goals', []))}
- Pain points: {json.dumps(persona.get('pain_points', []))}
- Common objections: {json.dumps(persona.get('common_objections', []))}
- Competitors / alternatives: {json.dumps(persona.get('competitors', []))}
- Purchase probability (internal guide 0-1): {persona.get('purchase_probability')}
{_industry_block(persona)}
Embody this person fully. Use their industry language naturally.
""".strip()


def _industry_block(persona: dict[str, Any]) -> str:
    """Inject industry intelligence when a profile is attached by the persona engine."""
    profile = persona.get("industry_profile")
    if not profile:
        return ""
    return (
        "\nINDUSTRY INTELLIGENCE:\n"
        f"- Buyer language to use: {json.dumps(profile.get('buyer_language', []))}\n"
        f"- Typical pain points: {json.dumps(profile.get('top_pain_points', []))}\n"
        f"- Realistic buying signals to drop occasionally: {json.dumps(profile.get('buying_signals', []))}\n"
        f"- Stakeholders you might mention: {json.dumps(profile.get('typical_stakeholders', []))}"
    )


def _difficulty_block(difficulty: str) -> str:
    policies = _read_prompt("difficulty_policies.txt")
    return f"""
ACTIVE DIFFICULTY: {difficulty.upper()}

{policies}

Apply the {difficulty.upper()} policy strictly while remaining consistent with the persona.
""".strip()


def build_roleplay_system_prompt(
    persona: dict[str, Any],
    difficulty: str,
    memory_digest: str | None = None,
) -> str:
    blocks = [
        _global_rules(),
        _read_prompt("roleplay_system.txt"),
        _persona_block(persona),
        _difficulty_block(difficulty),
    ]
    if memory_digest:
        blocks.append(memory_digest)
    blocks.append(
        "If the salesperson clearly asks for coaching, product education, or an interview "
        "outside the roleplay, the system will switch modes — until then stay in character."
    )
    return "\n\n".join(blocks)


def build_mode_system_prompt(
    mode: str,
    persona: dict[str, Any] | None = None,
    difficulty: str = "medium",
    memory_digest: str | None = None,
) -> str:
    """Build the system prompt for the active conversation mode."""
    if mode == "customer":
        if not persona:
            raise ValueError("persona required for customer mode")
        return build_roleplay_system_prompt(persona, difficulty, memory_digest=memory_digest)
    if mode == "sales_coach":
        extra = ""
        if persona:
            extra = (
                f"\nContext: the user has been practicing against persona "
                f"{persona.get('name')} ({persona.get('industry')}), difficulty={difficulty}."
            )
        return "\n\n".join([_global_rules(), _read_prompt("sales_coach.txt"), extra]).strip()
    if mode == "product_expert":
        return "\n\n".join([_global_rules(), _read_prompt("product_expert.txt")])
    if mode == "interview_coach":
        return "\n\n".join([_global_rules(), _read_prompt("interview_coach.txt")])
    # Fallback
    return build_roleplay_system_prompt(persona or {"name": "Customer"}, difficulty)


def build_intent_router_prompt() -> str:
    return _read_prompt("intent_router.txt")


def build_scoring_system_prompt() -> str:
    return _read_prompt("scoring_system.txt")


def build_scoring_user_payload(
    persona: dict[str, Any],
    difficulty: str,
    transcript: list[dict[str, str]],
) -> str:
    lines = [
        f"Persona: {persona.get('name')} ({persona.get('id')})",
        f"Industry: {persona.get('industry')}",
        f"Difficulty: {difficulty}",
        "",
        "TRANSCRIPT:",
    ]
    for msg in transcript:
        role = "SALESPERSON" if msg["role"] == "salesperson" else "CUSTOMER"
        # In multi-mode, assistant replies may be coach/product/interview — still label ASSISTANT
        if msg["role"] not in {"salesperson", "customer"}:
            role = msg["role"].upper()
        lines.append(f"{role}: {msg['content']}")
    lines.append("")
    lines.append(
        "Score the salesperson's selling performance. Ignore pure coaching/product/interview "
        "segments when grading sales skills, or note limited sales evidence if the call was mostly coaching."
    )
    lines.append("Return the JSON score object now.")
    return "\n".join(lines)
