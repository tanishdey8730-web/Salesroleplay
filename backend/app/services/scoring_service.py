"""Sales performance scoring engine using structured LLM JSON output."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import LLMError, ValidationAppError
from app.db.models import ScoreReport
from app.services import persona_service, prompt_service
from app.services.chat_service import ChatService
from app.services.llm_service import LLMService, extract_json_object

logger = logging.getLogger(__name__)


def _clamp(value: float) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(100.0, round(n, 1)))


def _as_str_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(x) for x in value if str(x).strip()]


class ScoringService:
    def __init__(self, db: AsyncSession, llm: LLMService | None = None):
        self.db = db
        self.llm = llm or LLMService()
        self.chat_service = ChatService(db, self.llm)

    async def score(self, session_id: str) -> dict:
        session = await self.chat_service.get_session(session_id)
        salesperson_msgs = [m for m in session.messages if m.role == "salesperson"]
        if not salesperson_msgs:
            raise ValidationAppError(
                "Cannot score an empty conversation. Send at least one message first.",
                code="empty_conversation",
            )

        if session.status == "active":
            await self.chat_service.end(session_id)
            session = await self.chat_service.get_session(session_id)

        if session.score:
            return self._to_response(session, session.score)

        persona = persona_service.get_persona(session.persona_id)
        transcript = [{"role": m.role, "content": m.content} for m in session.messages]
        system = prompt_service.build_scoring_system_prompt()
        user_payload = prompt_service.build_scoring_user_payload(
            persona, session.difficulty, transcript
        )

        raw = await self.llm.chat(
            system=system,
            messages=[{"role": "user", "content": user_payload}],
            temperature=0.3,
            json_mode=True,
        )
        try:
            data = extract_json_object(raw)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.error("Scoring returned unparseable JSON: %s", raw[:300])
            raise LLMError(
                "The scoring model returned an unreadable response. Please try scoring again.",
                code="score_parse_error",
            ) from exc

        details = {
            "empathy": _clamp(data.get("empathy", data.get("listening_skills", 0))),
            "product_knowledge": _clamp(data.get("product_knowledge", data.get("persuasion", 0))),
            "rapport_building": _clamp(data.get("rapport_building", data.get("communication", 0))),
            "speaking_pace": _clamp(data.get("speaking_pace", 75)),
            "fillers_used": _as_str_list(data.get("fillers_used")),
            "grammar_mistakes": _as_str_list(data.get("grammar_mistakes")),
            "missed_opportunities": _as_str_list(data.get("missed_opportunities")),
        }

        report = ScoreReport(
            session_id=session.id,
            overall=_clamp(data.get("overall", 0)),
            communication=_clamp(data.get("communication", 0)),
            confidence=_clamp(data.get("confidence", 0)),
            objection_handling=_clamp(data.get("objection_handling", 0)),
            persuasion=_clamp(data.get("persuasion", 0)),
            listening_skills=_clamp(data.get("listening_skills", 0)),
            closing_skills=_clamp(data.get("closing_skills", 0)),
            professionalism=_clamp(data.get("professionalism", 0)),
            strengths_json=json.dumps(_as_str_list(data.get("strengths"))),
            weaknesses_json=json.dumps(_as_str_list(data.get("weaknesses"))),
            improvements_json=json.dumps(_as_str_list(data.get("improvements"))),
            resources_json=json.dumps(_as_str_list(data.get("learning_resources"))),
            summary=str(data.get("summary") or ""),
            details_json=json.dumps(details),
        )
        self.db.add(report)
        await self.db.flush()
        return self._to_response(session, report)

    def _to_response(self, session, score) -> dict:
        started = session.created_at
        ended = session.ended_at or datetime.now(timezone.utc)
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        if ended.tzinfo is None:
            ended = ended.replace(tzinfo=timezone.utc)
        duration = max(0, int((ended - started).total_seconds()))
        try:
            details = json.loads(score.details_json or "{}")
        except json.JSONDecodeError:
            details = {}

        return {
            "session_id": session.id,
            "persona_id": session.persona_id,
            "difficulty": session.difficulty,
            "overall": score.overall,
            "communication": score.communication,
            "confidence": score.confidence,
            "objection_handling": score.objection_handling,
            "persuasion": score.persuasion,
            "listening_skills": score.listening_skills,
            "closing_skills": score.closing_skills,
            "professionalism": score.professionalism,
            "empathy": details.get("empathy", score.listening_skills),
            "product_knowledge": details.get("product_knowledge", score.persuasion),
            "rapport_building": details.get("rapport_building", score.communication),
            "speaking_pace": details.get("speaking_pace", 75),
            "fillers_used": details.get("fillers_used", []),
            "grammar_mistakes": details.get("grammar_mistakes", []),
            "missed_opportunities": details.get("missed_opportunities", []),
            "strengths": json.loads(score.strengths_json),
            "weaknesses": json.loads(score.weaknesses_json),
            "improvements": json.loads(score.improvements_json),
            "learning_resources": json.loads(score.resources_json),
            "summary": score.summary,
            "duration_seconds": duration,
            "total_messages": len(session.messages),
            "transcript": [
                {"role": m.role, "content": m.content, "created_at": m.created_at}
                for m in session.messages
            ],
        }
