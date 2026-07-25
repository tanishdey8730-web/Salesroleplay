"""Text-to-Speech service.

Turns the customer's reply text into audio bytes (MP3). Provider-agnostic so the
customer's "voice" can be swapped (OpenAI TTS <-> ElevenLabs) via env only.

Design choice: TTS failure must NOT break the conversation. The /voice endpoint
still returns the transcript + reply text so the UI can show captions even when
audio synthesis is unavailable. This service therefore returns None on failure
rather than raising, and logs the reason.
"""

from __future__ import annotations

import logging

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class TTSService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    def _provider(self) -> str:
        return self.settings.tts_provider.lower()

    async def synthesize(self, text: str, voice: str | None = None) -> bytes | None:
        """Return MP3 audio bytes for `text`, or None if TTS is unavailable.

        Never raises for provider failures — the caller degrades to text-only.
        """
        text = (text or "").strip()
        if not text:
            return None

        provider = self._provider()
        try:
            if provider == "mock":
                return None  # No audio in mock mode; UI shows captions only.
            if provider == "openai":
                return await self._openai_tts(text, voice)
            if provider == "elevenlabs":
                return await self._elevenlabs_tts(text, voice)
            logger.warning("Unsupported TTS_PROVIDER: %s", provider)
            return None
        except Exception:  # noqa: BLE001
            # Graceful degradation: log and fall back to text-only.
            logger.exception("TTS failed; continuing without audio")
            return None

    async def _openai_tts(self, text: str, voice: str | None) -> bytes | None:
        if not self.settings.openai_api_key:
            logger.warning("OPENAI_API_KEY missing; skipping TTS")
            return None

        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=self.settings.openai_api_key,
            timeout=self.settings.voice_timeout_seconds,
        )
        response = await client.audio.speech.create(
            model=self.settings.tts_model,
            voice=voice or self.settings.tts_voice,
            input=text,
            response_format="mp3",
        )
        # The binary response exposes bytes via .content (sync property).
        content = getattr(response, "content", None)
        if content:
            return content
        # Fallback for SDK variants that only expose read().
        read = getattr(response, "read", None)
        if read is not None:
            return await read() if _is_awaitable(read) else read()
        return None

    async def _elevenlabs_tts(self, text: str, voice: str | None) -> bytes | None:
        if not self.settings.elevenlabs_api_key:
            logger.warning("ELEVENLABS_API_KEY missing; skipping TTS")
            return None

        import httpx

        voice_id = voice or self.settings.elevenlabs_voice_id
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        headers = {
            "xi-api-key": self.settings.elevenlabs_api_key,
            "accept": "audio/mpeg",
            "content-type": "application/json",
        }
        body = {
            "text": text,
            "model_id": "eleven_turbo_v2_5",
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
        }
        async with httpx.AsyncClient(timeout=self.settings.voice_timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=body)
            if resp.status_code >= 400:
                logger.warning("ElevenLabs error %s: %s", resp.status_code, resp.text[:200])
                return None
            return resp.content


def _is_awaitable(fn) -> bool:
    import inspect

    return inspect.iscoroutinefunction(fn)
