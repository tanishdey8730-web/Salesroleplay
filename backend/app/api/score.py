import logging

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.schemas import ScoreRequest, ScoreResponse
from app.services.scoring_service import ScoringService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["scoring"])


@router.post("/score", response_model=ScoreResponse)
async def score(payload: ScoreRequest, db: AsyncSession = Depends(get_db)) -> ScoreResponse:
    """
    End the conversation (if still active) and generate a structured performance report.
    """
    service = ScoringService(db)
    result = await service.score(payload.session_id)
    logger.info("scored session=%s overall=%s", payload.session_id, result.get("overall"))
    return ScoreResponse(**result)
