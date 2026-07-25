# Changelog — v2.2 Dynamic persona engine + industry intelligence + memory

## Added (v2.2)
- **Dynamic persona engine** (`backend/app/services/persona_engine.py`): composes
  base persona + industry profile at runtime; can synthesize personas from a
  temperament archetype + industry.
- **Industry intelligence** (`config/industries.json` + `industry_service.py`): 8
  industries with buyer language, pain points, objections, buying signals,
  stakeholders — injected into the roleplay prompt via `_industry_block`.
- **Conversation memory digest** (`memory_service.py`): deterministic summary of
  turns older than the sliding window (prices/promises/turn counts) injected into
  the system prompt so long conversations stay consistent.
- `/personas` now returns the full industry catalog (persona + engine industries).
- Docs: `DATA_FLOW.md`, `PROMPT_FLOW.md`, `DESIGN_DECISIONS.md`.
- Tests: `backend/tests/test_persona_engine.py` (11 total, all passing).

---

# Changelog — v2.1 OpenAI-first multi-mode platform

## Configuration
- Default `LLM_PROVIDER=openai`, `OPENAI_MODEL=gpt-5`
- Default `STT_PROVIDER=openai`, `TTS_PROVIDER=openai` (Whisper + OpenAI TTS)
- Anthropic / Gemini / Groq / OpenRouter / mock still supported via env
- Keys never hardcoded — set `OPENAI_API_KEY` in `.env`

## Multi-mode AI (intent routing)
- **customer** — in-character sales roleplay (persona + difficulty)
- **sales_coach** — tips, frameworks, strategies
- **product_expert** — product explanations; safe educational tone for medicines
- **interview_coach** — mock interviews + feedback
- Heuristic + LLM classifier; history-aware; no invented facts (global rules)

## Behavior
- Real LLM responses whenever a provider key is present
- Mock snippets only when `LLM_PROVIDER=mock` (tests)
- Missing/invalid key → clear API error (friendly UI message)
- Conversation memory retained; scoring still separate prompt

## Files touched
- `.env`, `.env.example`, `config/defaults.json`
- `backend/app/core/config.py`
- `backend/app/services/intent_service.py` (new)
- `backend/app/services/prompt_service.py`, `chat_service.py`, `llm_service.py`
- `backend/app/api/chat.py`, `voice.py`
- `backend/app/models/schemas.py`
- `backend/tests/test_api.py`
- `prompts/global_rules.txt`, `sales_coach.txt`, `product_expert.txt`, `interview_coach.txt`, `intent_router.txt` (new)
- `frontend/src/pages/Chat.jsx`
- `CHANGELOG.md` (this file)
