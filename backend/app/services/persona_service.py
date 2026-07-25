"""Load and serve customer personas from JSON files."""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import PERSONAS_DIR
from app.core.exceptions import NotFoundError

logger = logging.getLogger(__name__)


@lru_cache
def _load_all_personas() -> dict[str, dict[str, Any]]:
    personas: dict[str, dict[str, Any]] = {}
    if not PERSONAS_DIR.exists():
        logger.warning("Personas directory missing: %s", PERSONAS_DIR)
        return personas

    for path in sorted(PERSONAS_DIR.glob("*.json")):
        with path.open(encoding="utf-8") as f:
            data = json.load(f)
        persona_id = data.get("id") or path.stem
        data["id"] = persona_id
        personas[persona_id] = data
        logger.info("Loaded persona: %s", persona_id)
    return personas


def reload_personas() -> None:
    _load_all_personas.cache_clear()


def list_personas() -> list[dict[str, Any]]:
    return list(_load_all_personas().values())


def get_persona(persona_id: str) -> dict[str, Any]:
    personas = _load_all_personas()
    if persona_id not in personas:
        raise NotFoundError(f"Persona '{persona_id}' not found", code="persona_not_found")
    return personas[persona_id]
