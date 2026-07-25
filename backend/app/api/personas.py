from fastapi import APIRouter

from app.models.schemas import PersonaListResponse, PersonaSummary
from app.services import industry_service, persona_service

router = APIRouter(tags=["personas"])


@router.get("/personas", response_model=PersonaListResponse)
async def get_personas() -> PersonaListResponse:
    items = []
    industries: set[str] = set()
    for p in persona_service.list_personas():
        industries.add(p.get("industry", ""))
        items.append(
            PersonaSummary(
                id=p["id"],
                name=p["name"],
                industry=p.get("industry", ""),
                company_size=p.get("company_size", ""),
                buying_intent=p.get("buying_intent", ""),
                budget=p.get("budget", ""),
                communication_style=p.get("communication_style", ""),
                personality=p.get("personality", ""),
                purchase_probability=float(p.get("purchase_probability", 0)),
                difficulty_hint=p.get("difficulty_hint"),
                tagline=p.get("tagline"),
                temperament=p.get("temperament"),
            )
        )
    # Merge persona industries with the industry-intelligence catalog so the
    # frontend filter can offer every industry the engine understands.
    industries.update(industry_service.list_industries())
    return PersonaListResponse(
        personas=items,
        industries=sorted(i for i in industries if i),
    )
