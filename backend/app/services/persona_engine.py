"""Dynamic persona engine.

Composes the effective customer persona at runtime from three layers:
  1. Base persona (personas/*.json)          — WHO the buyer is
  2. Industry profile (config/industries.json) — WHERE they operate (industry intelligence)
  3. Optional session overrides                — per-session tweaks

This lets one persona adapt across industries without duplicating JSON files,
and supports fully dynamic personas generated from a temperament + industry.
"""

from __future__ import annotations

import logging
from typing import Any

from app.services import industry_service, persona_service

logger = logging.getLogger(__name__)

# Temperament archetypes for on-the-fly persona synthesis.
_TEMPERAMENTS: dict[str, dict[str, Any]] = {
    "friendly": {
        "name": "Friendly Buyer",
        "personality": "Warm, collaborative, open to ideas",
        "objection_style": "gentle, cooperative",
        "buying_intent": "high",
        "purchase_probability": 0.65,
    },
    "skeptical": {
        "name": "Skeptical Buyer",
        "personality": "Analytical, distrusts hype, needs proof",
        "objection_style": "evidence-driven, demands proof",
        "buying_intent": "medium",
        "purchase_probability": 0.4,
    },
    "budget": {
        "name": "Budget-Conscious Buyer",
        "personality": "Frugal, ROI-obsessed",
        "objection_style": "price-anchored, asks for discounts",
        "buying_intent": "medium",
        "purchase_probability": 0.45,
    },
    "busy": {
        "name": "Time-Pressed Buyer",
        "personality": "Impatient, outcome-focused",
        "objection_style": "wants the point in one line",
        "buying_intent": "low-to-medium",
        "purchase_probability": 0.3,
    },
    "technical": {
        "name": "Technical Buyer",
        "personality": "Detail-oriented, probes architecture",
        "objection_style": "asks about APIs, security, edge cases",
        "buying_intent": "medium",
        "purchase_probability": 0.4,
    },
}


def compose_persona(
    persona_id: str,
    *,
    industry: str | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the effective persona: base + industry intelligence + overrides."""
    base = dict(persona_service.get_persona(persona_id))  # copy
    effective_industry = industry or base.get("industry")
    profile = industry_service.get_industry_profile(effective_industry)

    if effective_industry:
        base["industry"] = effective_industry
    if profile:
        base["industry_profile"] = profile
        # Enrich (don't overwrite) persona objections with industry-specific ones.
        merged_obj = list(dict.fromkeys([*base.get("common_objections", []), *profile.get("common_objections", [])]))
        base["common_objections"] = merged_obj[:6]

    if overrides:
        base.update({k: v for k, v in overrides.items() if v is not None})

    return base


def synthesize_persona(
    temperament: str,
    industry: str,
    *,
    company_size: str = "100-500 employees",
) -> dict[str, Any]:
    """Build a brand-new persona from a temperament archetype + industry."""
    arch = _TEMPERAMENTS.get(temperament.lower(), _TEMPERAMENTS["skeptical"])
    profile = industry_service.get_industry_profile(industry) or {}
    return {
        "id": f"dynamic_{temperament.lower()}_{industry.lower().replace(' ', '_')}",
        "name": arch["name"],
        "industry": industry,
        "company_size": company_size,
        "temperament": temperament,
        "personality": arch["personality"],
        "objection_style": arch["objection_style"],
        "buying_intent": arch["buying_intent"],
        "purchase_probability": arch["purchase_probability"],
        "budget": "context-dependent",
        "communication_style": arch["objection_style"],
        "goals": profile.get("top_pain_points", [])[:2] or ["Solve a real problem", "Reduce risk"],
        "pain_points": profile.get("top_pain_points", []),
        "common_objections": profile.get("common_objections", []),
        "competitors": ["Incumbent tool", "Status quo"],
        "opening_context": f"A sales conversation just started in the {industry} industry.",
        "industry_profile": profile,
    }
