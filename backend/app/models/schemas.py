"""Pydantic request/response schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


Difficulty = Literal["easy", "medium", "hard"]


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str


class ConfigResponse(BaseModel):
    llm_provider: str
    stt_provider: str
    tts_provider: str
    openai_key_present: bool
    anthropic_key_present: bool
    gemini_key_present: bool
    groq_key_present: bool
    openrouter_key_present: bool
    server_tts_available: bool
    llm_ready: bool
    supported_providers: list[str]
    auth_required: bool


class PersonaSummary(BaseModel):
    id: str
    name: str
    industry: str
    company_size: str
    buying_intent: str
    budget: str
    communication_style: str
    personality: str
    purchase_probability: float
    difficulty_hint: str | None = None
    tagline: str | None = None
    temperament: str | None = None


class PersonaListResponse(BaseModel):
    personas: list[PersonaSummary]
    industries: list[str]


class ChatRequest(BaseModel):
    session_id: str | None = None
    persona_id: str = Field(..., min_length=1)
    difficulty: Difficulty = "medium"
    message: str = Field(..., min_length=1, max_length=4000)
    industry: str | None = None
    provider: str | None = None

    @field_validator("message")
    @classmethod
    def strip_message(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty")
        return cleaned


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    persona_id: str
    difficulty: str
    message_count: int
    mode: str = "customer"


class ScoreRequest(BaseModel):
    session_id: str = Field(..., min_length=1)


class TranscriptMessage(BaseModel):
    role: str
    content: str
    created_at: datetime | None = None


class ScoreResponse(BaseModel):
    session_id: str
    persona_id: str
    difficulty: str
    overall: float
    communication: float
    confidence: float
    objection_handling: float
    persuasion: float
    listening_skills: float
    closing_skills: float
    professionalism: float
    empathy: float = 0
    product_knowledge: float = 0
    rapport_building: float = 0
    speaking_pace: float = 75
    fillers_used: list[str] = []
    grammar_mistakes: list[str] = []
    missed_opportunities: list[str] = []
    strengths: list[str]
    weaknesses: list[str]
    improvements: list[str]
    learning_resources: list[str]
    summary: str
    duration_seconds: int
    total_messages: int
    transcript: list[TranscriptMessage]


class VoiceResponse(BaseModel):
    session_id: str
    persona_id: str
    difficulty: str
    user_transcript: str
    reply: str
    audio_base64: str | None = None
    audio_content_type: str = "audio/mpeg"
    message_count: int
    needs_retry: bool = False
    voice_available: bool = True
    notice: str | None = None
    mode: str = "customer"


class ResetRequest(BaseModel):
    session_id: str = Field(..., min_length=1)


class ResetResponse(BaseModel):
    status: str
    session_id: str
    message: str


class ErrorResponse(BaseModel):
    detail: str
    code: str
