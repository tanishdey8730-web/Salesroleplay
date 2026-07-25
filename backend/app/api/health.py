from fastapi import APIRouter

from app.core.config import SUPPORTED_LLM_PROVIDERS, get_settings
from app.models.schemas import ConfigResponse, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(status="ok", app=settings.app_name, version=settings.app_version)


@router.get("/config", response_model=ConfigResponse)
async def config() -> ConfigResponse:
    s = get_settings()
    openai_key = bool(s.openai_api_key)
    anthropic_key = bool(s.anthropic_api_key)
    gemini_key = bool(s.gemini_api_key)
    groq_key = bool(s.groq_api_key)
    openrouter_key = bool(s.openrouter_api_key)

    server_tts = (s.tts_provider.lower() == "openai" and openai_key) or (
        s.tts_provider.lower() == "elevenlabs" and bool(s.elevenlabs_api_key)
    )
    llm_ready = (
        (s.llm_provider == "openai" and openai_key)
        or (s.llm_provider == "anthropic" and anthropic_key)
        or (s.llm_provider == "gemini" and gemini_key)
        or (s.llm_provider == "groq" and groq_key)
        or (s.llm_provider == "openrouter" and openrouter_key)
        or s.llm_provider == "mock"
    )

    return ConfigResponse(
        llm_provider=s.llm_provider,
        stt_provider=s.stt_provider,
        tts_provider=s.tts_provider,
        openai_key_present=openai_key,
        anthropic_key_present=anthropic_key,
        gemini_key_present=gemini_key,
        groq_key_present=groq_key,
        openrouter_key_present=openrouter_key,
        server_tts_available=server_tts,
        llm_ready=llm_ready,
        supported_providers=list(SUPPORTED_LLM_PROVIDERS),
        auth_required=s.auth_required,
    )
