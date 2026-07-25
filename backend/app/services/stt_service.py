"""Speech-to-Text service.

Converts recorded browser audio into a transcript. Kept deliberately small and
provider-agnostic so the voice pipeline (see api/voice.py) never depends on a
specific vendor. Currently supports OpenAI Whisper, with a "mock" mode for
demos/tests that must run without an API key.
"""

from __future__ import annotations

import logging

from app.core.config import Settings, get_settings
from app.core.exceptions import ConfigError, LLMError

logger = logging.getLogger(__name__)

# Transcripts at or below this length (after trimming) are treated as "silence"
# so we never send an empty/near-empty utterance to the LLM.
MIN_TRANSCRIPT_CHARS = 2


class STTService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    def _provider(self) -> str:
        return self.settings.stt_provider.lower()

    async def transcribe(self, audio_bytes: bytes, filename: str = "speech.webm") -> str:
        """Return the recognized text for the given audio, or "" if silence.

        Raises ConfigError (missing key) or LLMError (provider failure) so the
        caller can degrade gracefully instead of crashing.
        """
        provider = self._provider()

        if provider == "mock":
            # Deterministic phrase so the whole loop can be demoed without a key.
            return "Hi, I'd like to tell you how our product can help your team."

        if provider == "openai":
            return await self._openai_transcribe(audio_bytes, filename)

        raise ConfigError(f"Unsupported STT_PROVIDER: {provider}")

    async def _openai_transcribe(self, audio_bytes: bytes, filename: str) -> str:
        if not self.settings.openai_api_key:
            raise ConfigError(
                "OPENAI_API_KEY is missing (required for Whisper STT).",
                code="missing_api_key",
            )
        if not audio_bytes:
            return ""

        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=self.settings.openai_api_key,
            timeout=self.settings.voice_timeout_seconds,
        )
        try:
            # The SDK accepts a (filename, bytes, content_type) tuple as the file.
            result = await client.audio.transcriptions.create(
                model=self.settings.stt_model,
                file=(filename, audio_bytes, "audio/webm"),
            )
            text = (result.text or "").strip()
            logger.info("STT transcript length=%d", len(text))
            return text if len(text) >= MIN_TRANSCRIPT_CHARS else ""
        except Exception as exc:  # noqa: BLE001
            logger.exception("STT failed")
            msg = str(exc).lower()
            if "rate" in msg or "429" in msg:
                raise LLMError("Speech-to-text rate limit hit. Try again.", code="rate_limit", status_code=429) from exc
            if "timeout" in msg:
                raise LLMError("Speech-to-text timed out.", code="timeout", status_code=504) from exc
            if "auth" in msg or "api key" in msg or "401" in msg:
                raise LLMError("Invalid API key for speech-to-text.", code="invalid_api_key", status_code=401) from exc
            raise LLMError(f"Speech-to-text failed: {exc}", code="stt_error") from exc
