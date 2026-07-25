import json
import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_auth_if_configured
from app.db.database import get_db
from app.db.models import User
from app.models.schemas import ChatRequest, ChatResponse
from app.services.chat_service import ChatService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(require_auth_if_configured),
) -> ChatResponse:
    service = ChatService(db)
    session, reply, mode = await service.chat(
        session_id=payload.session_id,
        persona_id=payload.persona_id,
        difficulty=payload.difficulty,
        message=payload.message,
        user_id=user.id if user else None,
        industry=payload.industry,
        provider=payload.provider,
    )
    logger.info("chat session=%s persona=%s mode=%s messages=%s", session.id, session.persona_id, mode, len(session.messages))
    return ChatResponse(
        session_id=session.id,
        reply=reply,
        persona_id=session.persona_id,
        difficulty=session.difficulty,
        message_count=len(session.messages),
        mode=mode,
    )


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(require_auth_if_configured),
):
    """SSE stream of customer reply tokens, then a final done event with session_id."""
    service = ChatService(db)

    async def event_gen():
        async for kind, value in service.stream_chat(
            session_id=payload.session_id,
            persona_id=payload.persona_id,
            difficulty=payload.difficulty,
            message=payload.message,
            user_id=user.id if user else None,
            industry=payload.industry,
            provider=payload.provider,
        ):
            if kind == "mode":
                yield f"data: {json.dumps({'type': 'mode', 'mode': value})}\n\n"
            elif kind == "delta":
                yield f"data: {json.dumps({'type': 'delta', 'text': value})}\n\n"
            elif kind == "error":
                yield f"data: {json.dumps({'type': 'error', 'detail': value})}\n\n"
            else:
                yield f"data: {json.dumps({'type': 'done', 'session_id': value})}\n\n"
        yield "data: {\"type\": \"end\"}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")
