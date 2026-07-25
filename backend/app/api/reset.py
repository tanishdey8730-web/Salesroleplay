import logging

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.schemas import ResetRequest, ResetResponse
from app.services.chat_service import ChatService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["session"])


@router.post("/reset", response_model=ResetResponse)
async def reset(payload: ResetRequest, db: AsyncSession = Depends(get_db)) -> ResetResponse:
    """Mark a session as reset so the user can start a fresh conversation."""
    service = ChatService(db)
    session = await service.reset(payload.session_id)
    logger.info("reset session=%s", session.id)
    return ResetResponse(
        status="reset",
        session_id=session.id,
        message="Session cleared. Start a new conversation from the landing page.",
    )
