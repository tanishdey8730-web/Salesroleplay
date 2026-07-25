"""Multi-provider LLM adapter with retries and streaming.

Providers: mock | openai | anthropic | gemini | groq | openrouter
Groq and OpenRouter use OpenAI-compatible HTTP APIs.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.core.config import SUPPORTED_LLM_PROVIDERS, Settings, get_settings
from app.core.exceptions import ConfigError, LLMError

logger = logging.getLogger(__name__)


class LLMService:
    def __init__(self, settings: Settings | None = None, provider_override: str | None = None):
        self.settings = settings or get_settings()
        requested = (provider_override or self.settings.llm_provider).lower()
        # A per-request provider override is a soft preference. If the user asks
        # for a provider that has no key configured (e.g. a stale value saved in
        # the browser), fall back to the server's default provider instead of
        # failing the request. A misconfigured server default still surfaces below.
        if provider_override and not self._is_configured(requested):
            fallback = self.settings.llm_provider.lower()
            logger.warning(
                "Requested provider '%s' is not configured; falling back to server default '%s'",
                requested,
                fallback,
            )
            requested = fallback
        self.provider = requested

    def _key_for(self, provider: str) -> str | None:
        return {
            "openai": self.settings.openai_api_key,
            "anthropic": self.settings.anthropic_api_key,
            "gemini": self.settings.gemini_api_key,
            "groq": self.settings.groq_api_key,
            "openrouter": self.settings.openrouter_api_key,
        }.get(provider)

    def _is_configured(self, provider: str) -> bool:
        """True if the provider can run (mock always can; others need a key)."""
        if provider not in SUPPORTED_LLM_PROVIDERS:
            return False
        if provider == "mock":
            return True
        return bool(self._key_for(provider))

    def _ensure_configured(self) -> None:
        p = self.provider
        if p not in SUPPORTED_LLM_PROVIDERS:
            raise ConfigError(f"Unsupported LLM_PROVIDER: {p}. Use one of {SUPPORTED_LLM_PROVIDERS}")
        if p == "mock":
            return
        if not self._key_for(p):
            raise ConfigError(
                f"API key missing for provider '{p}'. Set it in .env.",
                code="missing_api_key",
            )

    def _map_messages(self, messages: list[dict[str, str]]) -> list[dict[str, str]]:
        mapped: list[dict[str, str]] = []
        for m in messages:
            role = "user" if m["role"] in {"salesperson", "user"} else "assistant"
            mapped.append({"role": role, "content": m["content"]})
        return mapped

    async def chat(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        temperature: float = 0.8,
        json_mode: bool = False,
        mock_context: dict[str, Any] | None = None,
    ) -> str:
        self._ensure_configured()
        if self.provider == "mock":
            return self._mock_chat(messages, json_mode, mock_context)
        last_error: Exception | None = None
        attempts = max(1, self.settings.llm_max_retries + 1)
        for attempt in range(attempts):
            try:
                return await self._chat_once(system, messages, temperature, json_mode)
            except (ConfigError, LLMError) as exc:
                # Don't retry auth/config errors
                if getattr(exc, "code", "") in {"missing_api_key", "invalid_api_key", "config_error"}:
                    raise
                last_error = exc
                logger.warning("LLM attempt %s/%s failed: %s", attempt + 1, attempts, exc)
                await asyncio.sleep(0.4 * (attempt + 1))
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                logger.exception("LLM attempt %s failed", attempt + 1)
                await asyncio.sleep(0.4 * (attempt + 1))
        raise self._wrap_error(last_error or Exception("LLM failed"))

    async def stream_chat(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        temperature: float = 0.8,
        mock_context: dict[str, Any] | None = None,
    ) -> AsyncIterator[str]:
        """Yield text deltas. Falls back to full chat if streaming unsupported."""
        self._ensure_configured()
        p = self.provider
        if p == "mock":
            text = self._mock_chat(messages, False, mock_context)
            for word in text.split(" "):
                yield word + " "
                await asyncio.sleep(0.02)
            return
        if p in {"openai", "groq", "openrouter"}:
            async for chunk in self._openai_compatible_stream(system, messages, temperature):
                yield chunk
            return
        # Gemini / Anthropic: non-stream fallback as single chunk
        text = await self.chat(system=system, messages=messages, temperature=temperature)
        yield text

    async def _chat_once(
        self,
        system: str,
        messages: list[dict[str, str]],
        temperature: float,
        json_mode: bool,
    ) -> str:
        p = self.provider
        if p == "mock":
            return self._mock_chat(messages, json_mode)
        if p == "openai":
            return await self._openai_compatible(
                base_url="https://api.openai.com/v1",
                api_key=self.settings.openai_api_key,
                model=self.settings.openai_model,
                system=system,
                messages=messages,
                temperature=temperature,
                json_mode=json_mode,
            )
        if p == "groq":
            return await self._openai_compatible(
                base_url="https://api.groq.com/openai/v1",
                api_key=self.settings.groq_api_key,
                model=self.settings.groq_model,
                system=system,
                messages=messages,
                temperature=temperature,
                json_mode=json_mode,
            )
        if p == "openrouter":
            return await self._openai_compatible(
                base_url="https://openrouter.ai/api/v1",
                api_key=self.settings.openrouter_api_key,
                model=self.settings.openrouter_model,
                system=system,
                messages=messages,
                temperature=temperature,
                json_mode=json_mode,
                extra_headers={"HTTP-Referer": "http://localhost:5173", "X-Title": "SalesRoleplay"},
            )
        if p == "gemini":
            return await self._gemini_chat(system, messages, temperature, json_mode)
        if p == "anthropic":
            return await self._anthropic_chat(system, messages, temperature, json_mode)
        raise ConfigError(f"Unsupported provider: {p}")

    def _wrap_error(self, exc: Exception) -> LLMError:
        msg = str(exc).lower()
        if "rate limit" in msg or "429" in msg or "too many requests" in msg:
            return LLMError("LLM rate limit exceeded. Please wait and try again.", code="rate_limit", status_code=429)
        if "timeout" in msg or "timed out" in msg or "504" in msg:
            return LLMError("LLM request timed out.", code="timeout", status_code=504)
        if (
            "401" in msg
            or "403" in msg
            or "unauthorized" in msg
            or "invalid api key" in msg
            or "incorrect api key" in msg
            or "authentication" in msg
        ):
            return LLMError("Invalid or unauthorized API key.", code="invalid_api_key", status_code=401)
        return LLMError(f"LLM provider error: {exc}", code="llm_error")

    def _mock_chat(
        self,
        messages: list[dict[str, str]],
        json_mode: bool,
        context: dict[str, Any] | None = None,
    ) -> str:
        # Used ONLY when LLM_PROVIDER=mock. Real OpenAI/other providers never hit this.
        if json_mode:
            return json.dumps(
                {
                    "overall": 78,
                    "communication": 80,
                    "confidence": 76,
                    "objection_handling": 74,
                    "persuasion": 77,
                    "listening_skills": 81,
                    "closing_skills": 70,
                    "professionalism": 85,
                    "empathy": 79,
                    "product_knowledge": 72,
                    "rapport_building": 75,
                    "speaking_pace": 80,
                    "fillers_used": ["um", "you know"],
                    "grammar_mistakes": [],
                    "missed_opportunities": ["Did not ask about decision timeline"],
                    "strengths": ["Clear opening", "Professional tone"],
                    "weaknesses": ["Soft close", "Light discovery"],
                    "improvements": ["Probe budget earlier", "Ask for a next step"],
                    "learning_resources": ["SPIN Selling — Neil Rackham"],
                    "summary": "Solid practice with room to tighten discovery and closing.",
                }
            )
        # Dynamic, context-driven customer simulation (persona + industry +
        # difficulty + full history), so offline mode is never canned.
        if context and context.get("persona"):
            from app.services import mock_customer

            return mock_customer.generate_customer_reply(
                messages,
                context["persona"],
                context.get("difficulty", "medium"),
            )

        # Last-resort fallback if no context was supplied (should not happen in
        # the normal chat path).
        last_user = next(
            (m["content"] for m in reversed(messages) if m["role"] in {"salesperson", "user"}),
            "",
        )
        snippets = [
            "Interesting — we're evaluating a few options. What makes yours different?",
            "Budget is tight this quarter. Can you talk ROI in concrete numbers?",
            "We've been burned before. Do you have a case study in our industry?",
            "I like the direction, but I'd need a pilot before any annual commit.",
            "Our team is busy. How long does onboarding actually take?",
        ]
        return snippets[abs(hash(last_user)) % len(snippets)]

    async def _openai_compatible(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        system: str,
        messages: list[dict[str, str]],
        temperature: float,
        json_mode: bool,
        extra_headers: dict[str, str] | None = None,
    ) -> str:
        payload_msgs = [{"role": "system", "content": system}] + self._map_messages(messages)
        body: dict[str, Any] = {
            "model": model,
            "messages": payload_msgs,
            "temperature": temperature,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        if extra_headers:
            headers.update(extra_headers)
        async with httpx.AsyncClient(timeout=self.settings.llm_timeout_seconds) as client:
            resp = await client.post(f"{base_url}/chat/completions", headers=headers, json=body)
            if resp.status_code >= 400:
                raise LLMError(f"Provider error {resp.status_code}: {resp.text[:300]}")
            data = resp.json()
            return (data["choices"][0]["message"]["content"] or "").strip()

    async def _openai_compatible_stream(
        self,
        system: str,
        messages: list[dict[str, str]],
        temperature: float,
    ) -> AsyncIterator[str]:
        p = self.provider
        if p == "openai":
            base, key, model = "https://api.openai.com/v1", self.settings.openai_api_key, self.settings.openai_model
            extra = None
        elif p == "groq":
            base, key, model = "https://api.groq.com/openai/v1", self.settings.groq_api_key, self.settings.groq_model
            extra = None
        else:
            base, key, model = (
                "https://openrouter.ai/api/v1",
                self.settings.openrouter_api_key,
                self.settings.openrouter_model,
            )
            extra = {"HTTP-Referer": "http://localhost:5173", "X-Title": "SalesRoleplay"}

        body = {
            "model": model,
            "messages": [{"role": "system", "content": system}] + self._map_messages(messages),
            "temperature": temperature,
            "stream": True,
        }
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        if extra:
            headers.update(extra)

        async with httpx.AsyncClient(timeout=self.settings.llm_timeout_seconds) as client:
            async with client.stream("POST", f"{base}/chat/completions", headers=headers, json=body) as resp:
                if resp.status_code >= 400:
                    text = await resp.aread()
                    raise LLMError(f"Stream error {resp.status_code}: {text[:300]}")
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    data = line[6:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        delta = chunk["choices"][0].get("delta", {}).get("content")
                        if delta:
                            yield delta
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue

    async def _gemini_chat(
        self,
        system: str,
        messages: list[dict[str, str]],
        temperature: float,
        json_mode: bool,
    ) -> str:
        model = self.settings.gemini_model
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={self.settings.gemini_api_key}"
        )
        contents = []
        for m in self._map_messages(messages):
            role = "user" if m["role"] == "user" else "model"
            contents.append({"role": role, "parts": [{"text": m["content"]}]})
        if not contents:
            contents = [{"role": "user", "parts": [{"text": "Begin."}]}]
        body: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": {"temperature": temperature},
        }
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        async with httpx.AsyncClient(timeout=self.settings.llm_timeout_seconds) as client:
            resp = await client.post(url, json=body)
            if resp.status_code >= 400:
                raise LLMError(f"Gemini error {resp.status_code}: {resp.text[:300]}")
            data = resp.json()
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts).strip()

    async def _anthropic_chat(
        self,
        system: str,
        messages: list[dict[str, str]],
        temperature: float,
        json_mode: bool,
    ) -> str:
        mapped = self._map_messages(messages)
        if not mapped:
            mapped = [{"role": "user", "content": "Begin."}]
        if mapped[0]["role"] != "user":
            mapped.insert(0, {"role": "user", "content": "(conversation continues)"})
        if json_mode:
            system = system + "\n\nRespond with valid JSON only."
        headers = {
            "x-api-key": self.settings.anthropic_api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        body = {
            "model": self.settings.anthropic_model,
            "max_tokens": 1024,
            "temperature": temperature,
            "system": system,
            "messages": mapped,
        }
        async with httpx.AsyncClient(timeout=self.settings.llm_timeout_seconds) as client:
            resp = await client.post("https://api.anthropic.com/v1/messages", headers=headers, json=body)
            if resp.status_code >= 400:
                raise LLMError(f"Anthropic error {resp.status_code}: {resp.text[:300]}")
            data = resp.json()
            return "".join(p.get("text", "") for p in data.get("content", []) if p.get("type") == "text").strip()


def extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise
