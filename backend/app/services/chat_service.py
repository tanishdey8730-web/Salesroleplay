"""Chat orchestration: history, intent routing, mode-aware prompts, LLM replies."""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import ConfigError, LLMError, NotFoundError, ValidationAppError
from app.db.models import ConversationSession, Message
from app.services import (
    intent_service,
    memory_service,
    persona_engine,
    persona_service,
    prompt_service,
)
from app.services.llm_service import LLMService

logger = logging.getLogger(__name__)

# Only used when the provider is mock OR as last-resort after retries — never as
# a substitute for a real OpenAI response when a key is configured.
FALLBACK_BY_MODE = {
    "customer": (
        "Sorry — I lost my train of thought for a second. Could you repeat that last point? "
        "I want to make sure I understand before we continue."
    ),
    "sales_coach": (
        "I hit a temporary connection issue. Please try again in a moment — "
        "I can still coach you on discovery, objections, or closing once the API responds."
    ),
    "product_expert": (
        "I couldn't reach the model just now. Please retry — I won't invent product facts while offline."
    ),
    "interview_coach": (
        "Interview mode briefly failed to reach the model. Please send your last answer again."
    ),
}


class ChatService:
    def __init__(self, db: AsyncSession, llm: LLMService | None = None):
        self.db = db
        self.llm = llm or LLMService()
        self.settings = get_settings()

    async def get_session(self, session_id: str) -> ConversationSession:
        result = await self.db.execute(
            select(ConversationSession)
            .where(ConversationSession.id == session_id)
            .options(
                selectinload(ConversationSession.messages),
                selectinload(ConversationSession.score),
            )
            # Force-refresh an already-identity-mapped session and its eager
            # collections; otherwise a previously loaded `messages` relationship
            # can be stale after new rows are flushed in the same transaction,
            # which would reset the conversation-stage counter.
            .execution_options(populate_existing=True)
        )
        session = result.scalar_one_or_none()
        if not session:
            raise NotFoundError(f"Session '{session_id}' not found", code="session_not_found")
        return session

    async def create_session(
        self,
        persona_id: str,
        difficulty: str,
        *,
        user_id: str | None = None,
        industry: str | None = None,
    ) -> ConversationSession:
        persona = persona_service.get_persona(persona_id)
        if difficulty not in {"easy", "medium", "hard"}:
            raise ValidationAppError("difficulty must be easy, medium, or hard")

        session = ConversationSession(
            id=str(uuid.uuid4()),
            user_id=user_id,
            persona_id=persona_id,
            difficulty=difficulty,
            industry=industry or persona.get("industry", ""),
            status="active",
        )
        self.db.add(session)
        await self.db.flush()
        return session

    async def prepare_turn(
        self,
        *,
        session_id: str | None,
        persona_id: str,
        difficulty: str,
        message: str,
        user_id: str | None = None,
        industry: str | None = None,
        provider: str | None = None,
    ) -> tuple[ConversationSession, str, list[dict[str, str]], str, dict]:
        """Persist user message; return (session, system_prompt, history, mode, persona)."""
        if len(message) > self.settings.max_message_length:
            raise ValidationAppError("Message exceeds maximum length")

        if session_id:
            session = await self.get_session(session_id)
            if session.status != "active":
                raise ValidationAppError(
                    "Session is not active. Start a new conversation.",
                    code="session_inactive",
                )
            persona_id = session.persona_id
            difficulty = session.difficulty
        else:
            session = await self.create_session(
                persona_id, difficulty, user_id=user_id, industry=industry
            )

        self.db.add(Message(session_id=session.id, role="salesperson", content=message))
        await self.db.flush()

        session = await self.get_session(session.id)
        window = self.settings.max_history_messages
        all_messages = [{"role": m.role, "content": m.content} for m in session.messages]
        history = all_messages[-window:]
        # History for the model excludes the just-added user message duplicate handling:
        # history already includes it from DB.

        if provider:
            self.llm = LLMService(provider_override=provider)

        # Detect mode from the latest user message + prior context (without the new msg twice)
        prior = history[:-1] if history else []
        mode = await intent_service.detect_mode(message, prior, llm=self.llm, default="customer")

        # Dynamic persona engine: base persona + industry intelligence for this session.
        persona = persona_engine.compose_persona(
            persona_id, industry=session.industry or industry
        )
        # Conversation memory: digest of turns older than the sliding window.
        digest = memory_service.build_digest(all_messages, window)
        system = prompt_service.build_mode_system_prompt(
            mode, persona, difficulty, memory_digest=digest
        )
        logger.info(
            "prepare_turn session=%s mode=%s provider=%s history=%s",
            session.id,
            mode,
            self.llm.provider,
            len(history),
        )
        return session, system, history, mode, persona

    async def chat(
        self,
        *,
        session_id: str | None,
        persona_id: str,
        difficulty: str,
        message: str,
        user_id: str | None = None,
        industry: str | None = None,
        provider: str | None = None,
    ) -> tuple[ConversationSession, str, str]:
        session, system, history, mode, persona = await self.prepare_turn(
            session_id=session_id,
            persona_id=persona_id,
            difficulty=difficulty,
            message=message,
            user_id=user_id,
            industry=industry,
            provider=provider,
        )
        try:
            reply = await self.llm.chat(
                system=system,
                messages=history,
                temperature=0.7,
                mock_context={"persona": persona, "difficulty": session.difficulty, "mode": mode},
            )
        except (ConfigError, LLMError):
            # Surface missing/invalid key and provider errors to the API layer
            raise
        except Exception:
            logger.exception("LLM failed; graceful fallback for mode=%s", mode)
            reply = FALLBACK_BY_MODE.get(mode, FALLBACK_BY_MODE["customer"])

        # Persist assistant turn — keep role "customer" for schema compatibility;
        # mode is returned separately for the UI.
        self.db.add(Message(session_id=session.id, role="customer", content=reply))
        await self.db.flush()
        session = await self.get_session(session.id)
        return session, reply, mode

    async def stream_chat(
        self,
        *,
        session_id: str | None,
        persona_id: str,
        difficulty: str,
        message: str,
        user_id: str | None = None,
        industry: str | None = None,
        provider: str | None = None,
    ) -> AsyncIterator[tuple[str, str | None]]:
        """Yield ('mode', mode), ('delta', text)…, ('done', session_id)."""
        session, system, history, mode, persona = await self.prepare_turn(
            session_id=session_id,
            persona_id=persona_id,
            difficulty=difficulty,
            message=message,
            user_id=user_id,
            industry=industry,
            provider=provider,
        )
        yield ("mode", mode)
        parts: list[str] = []
        try:
            async for delta in self.llm.stream_chat(
                system=system,
                messages=history,
                temperature=0.7,
                mock_context={"persona": persona, "difficulty": session.difficulty, "mode": mode},
            ):
                parts.append(delta)
                yield ("delta", delta)
        except (ConfigError, LLMError) as exc:
            yield ("error", str(exc))
            return
        except Exception:
            logger.exception("Stream LLM failed")
            fb = FALLBACK_BY_MODE.get(mode, FALLBACK_BY_MODE["customer"])
            parts = [fb]
            yield ("delta", fb)

        reply = "".join(parts).strip() or FALLBACK_BY_MODE.get(mode, FALLBACK_BY_MODE["customer"])
        self.db.add(Message(session_id=session.id, role="customer", content=reply))
        await self.db.flush()
        yield ("done", session.id)

    async def reset(self, session_id: str) -> ConversationSession:
        session = await self.get_session(session_id)
        session.status = "reset"
        session.ended_at = datetime.now(timezone.utc)
        await self.db.flush()
        return session

    async def end(self, session_id: str) -> ConversationSession:
        session = await self.get_session(session_id)
        session.status = "ended"
        session.ended_at = datetime.now(timezone.utc)
        await self.db.flush()
        return session
