"""Application settings loaded from environment variables."""

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
PERSONAS_DIR = ROOT_DIR / "personas"
PROMPTS_DIR = ROOT_DIR / "prompts"

# On serverless platforms (e.g. Vercel) the project filesystem is read-only and
# only /tmp is writable, so keep anything written at runtime (the SQLite db)
# there. Locally we keep the data alongside the backend as before.
IS_SERVERLESS = bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))
DATA_DIR = Path("/tmp/sales-roleplay-data") if IS_SERVERLESS else ROOT_DIR / "backend" / "data"

SUPPORTED_LLM_PROVIDERS = (
    "mock",
    "openai",
    "anthropic",
    "gemini",
    "groq",
    "openrouter",
)


class Settings(BaseSettings):
    """Central configuration for the Sales Roleplay API."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Sales Roleplay"
    app_version: str = "2.1.0"
    debug: bool = True

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # LLM — default OpenAI; alternatives: anthropic | gemini | groq | openrouter | mock
    llm_provider: str = "openai"
    openai_api_key: str = ""
    openai_model: str = "gpt-5"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    openrouter_api_key: str = ""
    openrouter_model: str = "openai/gpt-4o-mini"

    llm_max_retries: int = 2
    llm_timeout_seconds: float = 60.0

    # Voice — default OpenAI Whisper + TTS
    stt_provider: str = "openai"
    stt_model: str = "whisper-1"
    tts_provider: str = "openai"
    tts_model: str = "gpt-4o-mini-tts"
    tts_voice: str = "onyx"
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = "21m00Tcm4TlvDq8ikWAM"
    voice_timeout_seconds: float = 60.0

    max_message_length: int = 4000
    max_history_messages: int = 40

    # Auth (optional — guest mode still works)
    jwt_secret: str = "dev-change-me-in-production-sales-roleplay"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7
    auth_required: bool = False  # if True, chat/voice/score require login

    # DB — sqlite by default; set DATABASE_URL for Postgres (asyncpg)
    # e.g. postgresql+asyncpg://user:pass@host:5432/salesroleplay
    database_url: str = f"sqlite+aiosqlite:///{(DATA_DIR / 'roleplay.db').as_posix()}"

    # Rate limiting (simple in-memory)
    rate_limit_per_minute: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    # Defensive: never let a read-only filesystem crash app import.
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return Settings()


_PROVIDER_KEY_FIELD = {
    "openai": "openai_api_key",
    "anthropic": "anthropic_api_key",
    "gemini": "gemini_api_key",
    "groq": "groq_api_key",
    "openrouter": "openrouter_api_key",
}

_DEFAULT_JWT_SECRET = "dev-change-me-in-production-sales-roleplay"


def validate_runtime_config(settings: Settings | None = None) -> list[str]:
    """Return a list of human-readable configuration warnings.

    Non-fatal by design: the app still boots (so mock/demo mode works), but each
    warning is logged at startup so a missing key surfaces immediately instead of
    only when the first chat/voice/score request fails.
    """
    s = settings or get_settings()
    warnings: list[str] = []

    provider = s.llm_provider.lower()
    if provider not in SUPPORTED_LLM_PROVIDERS:
        warnings.append(
            f"LLM_PROVIDER='{s.llm_provider}' is not supported. "
            f"Choose one of: {', '.join(SUPPORTED_LLM_PROVIDERS)}."
        )
    elif provider != "mock":
        key_field = _PROVIDER_KEY_FIELD.get(provider)
        if key_field and not getattr(s, key_field, ""):
            warnings.append(
                f"LLM_PROVIDER='{provider}' but no API key is set "
                f"({key_field.upper()}). Chat/voice/score will fail until you add it, "
                f"or set LLM_PROVIDER=mock for a keyless demo."
            )

    stt = s.stt_provider.lower()
    if stt == "openai" and not s.openai_api_key:
        warnings.append(
            "STT_PROVIDER='openai' but OPENAI_API_KEY is missing. "
            "Voice input will fall back to browser speech or fail; set the key or STT_PROVIDER=mock."
        )
    elif stt not in {"openai", "mock"}:
        warnings.append(f"STT_PROVIDER='{s.stt_provider}' is not supported (use openai or mock).")

    tts = s.tts_provider.lower()
    if tts == "openai" and not s.openai_api_key:
        warnings.append(
            "TTS_PROVIDER='openai' but OPENAI_API_KEY is missing. "
            "Server audio playback is disabled; the UI will use browser speech (captions still work)."
        )
    elif tts == "elevenlabs" and not s.elevenlabs_api_key:
        warnings.append("TTS_PROVIDER='elevenlabs' but ELEVENLABS_API_KEY is missing.")
    elif tts not in {"openai", "elevenlabs", "mock"}:
        warnings.append(f"TTS_PROVIDER='{s.tts_provider}' is not supported (use openai, elevenlabs, or mock).")

    if s.auth_required and s.jwt_secret == _DEFAULT_JWT_SECRET:
        warnings.append(
            "AUTH_REQUIRED=true but JWT_SECRET is still the built-in default. "
            "Set a strong, unique JWT_SECRET in .env before exposing auth."
        )

    return warnings
