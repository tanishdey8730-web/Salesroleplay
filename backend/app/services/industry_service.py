"""Industry intelligence: inject industry-specific buyer context into prompts.

Kept separate from persona content so the SAME persona (e.g. "Skeptical Customer")
behaves authentically across different industries without editing persona JSON.
This is the "industry intelligence" layer of the persona engine.
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from typing import Any

from app.core.config import ROOT_DIR

logger = logging.getLogger(__name__)

_INDUSTRIES_PATH = ROOT_DIR / "config" / "industries.json"


@lru_cache
def _load_industries() -> dict[str, dict[str, Any]]:
    try:
        with _INDUSTRIES_PATH.open(encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        logger.warning("industries.json missing or invalid: %s", _INDUSTRIES_PATH)
        return {}


def reload_industries() -> None:
    _load_industries.cache_clear()


def list_industries() -> list[str]:
    return sorted(_load_industries().keys())


def get_industry_profile(industry: str | None) -> dict[str, Any] | None:
    if not industry:
        return None
    profiles = _load_industries()
    # Case-insensitive / partial match so "saas" or "SaaS platform" both resolve.
    if industry in profiles:
        return profiles[industry]
    low = industry.lower()
    for name, profile in profiles.items():
        if name.lower() == low or low in name.lower() or name.lower() in low:
            return profile
    return None
