"""Voice roleplay: Whisper STT -> multi-mode LLM -> OpenAI TTS (with graceful TTS fallback)."""

import base64
import logging

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.schemas import VoiceResponse
from app.services import persona_service
from app.services.chat_service import ChatService
from app.services.stt_service import STTService
from app.services.tts_service import TTSService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["voice"])


@router.post("/voice", response_model=VoiceResponse)
async def voice_turn(
    audio: UploadFile = File(...),
    persona_id: str = Form(...),
    difficulty: str = Form("medium"),
    session_id: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
) -> VoiceResponse:
    audio_bytes = await audio.read()
    filename = audio.filename or "speech.webm"

    stt = STTService()
    transcript = await stt.transcribe(audio_bytes, filename=filename)

    if not transcript:
        return VoiceResponse(
            session_id=session_id or "",
            persona_id=persona_id,
            difficulty=difficulty,
            user_transcript="",
            reply="",
            audio_base64=None,
            message_count=0,
            needs_retry=True,
            voice_available=True,
            notice="Didn't catch that — please try speaking again.",
            mode="customer",
        )

    chat = ChatService(db)
    session, reply, mode = await chat.chat(
        session_id=session_id,
        persona_id=persona_id,
        difficulty=difficulty,
        message=transcript,
    )

    persona = persona_service.get_persona(session.persona_id)
    persona_voice = persona.get("voice")

    tts = TTSService()
    audio_out = await tts.synthesize(reply, voice=persona_voice)
    audio_b64 = base64.b64encode(audio_out).decode("ascii") if audio_out else None

    logger.info(
        "voice turn session=%s mode=%s voice=%s",
        session.id,
        mode,
        "on" if audio_b64 else "off",
    )

    notice = None
    if not audio_b64:
        notice = (
            "Server TTS unavailable — use browser speech playback or set OPENAI_API_KEY / TTS_PROVIDER."
        )

    return VoiceResponse(
        session_id=session.id,
        persona_id=session.persona_id,
        difficulty=session.difficulty,
        user_transcript=transcript,
        reply=reply,
        audio_base64=audio_b64,
        message_count=len(session.messages),
        needs_retry=False,
        voice_available=audio_b64 is not None,
        notice=notice,
        mode=mode,
    )
