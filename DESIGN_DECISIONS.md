# DESIGN DECISIONS

Rationale behind the key choices, framed so you can defend them in a live
technical assessment. Each entry: **decision → why → trade-off → how to change it.**

## 1. Prompts and personas live as data, not code
- **Why:** Non-engineers can tune behavior; changes need no redeploy; the LLM
  layer stays generic. Directly demonstrates prompt-engineering discipline.
- **Trade-off:** Slightly more file I/O (mitigated with `lru_cache`).
- **Change it:** edit `prompts/*.txt`, `personas/*.json`, `config/industries.json`.

## 2. Router → Service → Data layering (FastAPI)
- **Why:** Each router is thin; business logic sits in `services/`; data access in
  `db/`. Easy to unit-test services without HTTP.
- **Trade-off:** More files than a monolithic handler.
- **Change it:** add a service in `app/services/`, wire it in the router.

## 3. Dynamic persona engine + industry intelligence (new)
- **Why:** The assignment values *automation thinking*. Instead of writing one
  JSON per persona×industry (5×8 = 40 files), one persona is **composed** with an
  industry profile at runtime. Adding an industry = one JSON entry, instantly
  usable by every persona.
- **Trade-off:** Composition logic to explain vs. static files.
- **Change it:** `config/industries.json` (data) or `persona_engine.py` (logic).

## 4. Conversation memory = sliding window + deterministic digest (new)
- **Why:** Full history in every prompt is expensive and hits context limits.
  We send the last N turns and inject a **cheap, no-LLM digest** of older turns
  (prices/promises/turn counts) so the persona stays consistent on long calls.
- **Trade-off:** The digest is heuristic, not a semantic summary. Chosen because
  it is deterministic, free, and easy to explain — no extra LLM call/latency.
- **Change it:** `memory_service.build_digest` (swap in an LLM summary if desired).

## 5. Two-tier intent routing (heuristic → LLM)
- **Why:** 90% of turns stay in roleplay; a regex catches explicit requests for
  0 cost, and only ambiguous cases pay for an LLM classification.
- **Trade-off:** Regex can miss creative phrasings (LLM fallback covers this).
- **Change it:** `intent_service.heuristic_mode` patterns / `intent_router.txt`.

## 6. Multi-provider LLM adapter (OpenAI default)
- **Why:** Avoids vendor lock-in; OpenAI/Groq/OpenRouter share an OpenAI-compatible
  path, Gemini has its own. Provider is selectable per request.
- **Trade-off:** A thin abstraction to maintain.
- **Change it:** `llm_service.py`; keys/models in `.env` + `core/config.py`.

## 7. Voice: server-first, browser-fallback
- **Why:** Best quality with an API key (Whisper + OpenAI TTS); still fully usable
  with **zero keys** via the browser Web Speech API. No dead-ends for the grader.
- **Trade-off:** Two code paths + a UI indicator of which is active.
- **Change it:** `useBrowserVoice.js` (browser) / `voice.py` + services (server).

## 8. SQLite by default, Postgres-ready
- **Why:** Zero-setup local run for a reviewer; async SQLAlchemy means switching to
  Postgres is only a `DATABASE_URL` change.
- **Trade-off:** SQLite lacks some concurrency features (fine for this scope).
- **Change it:** set `DATABASE_URL` to a Postgres DSN.

## 9. Graceful degradation everywhere
- **Why:** Missing keys, provider errors, and mic/permission failures never crash
  the app — they surface as clear messages or fall back (mock reply, browser voice).
  CORS headers are set even on 500s so the browser shows the real error, not a
  generic "network error."
- **Change it:** `FALLBACK_BY_MODE` (chat), `main.py` error handlers.

## How assignment requirements map to the code

| Requirement | Where it lives |
|---|---|
| Customer roleplay (not assistant) | `prompts/roleplay_system.txt`, `chat_service` |
| Objections / negotiation | persona JSON + `difficulty_policies.txt` + industry objections |
| Multiple configurable personas | `personas/*.json` + `persona_engine` (dynamic) |
| Industry intelligence | `config/industries.json` + `industry_service` + `_industry_block` |
| Difficulty control | `difficulty_policies.txt` + `_difficulty_block` |
| Conversation memory | sliding window + `memory_service` digest |
| Modular prompt builder | `prompt_service` (block functions) |
| Performance scoring | `scoring_service` + `scoring_system.txt` + PDF export |
| Voice conversation | `voice.py`, `useBrowserVoice.js`, server/browser fallback |
| Error handling / logging | `core/exceptions.py`, `main.py`, per-service logging |
| Explainability | this file + `DATA_FLOW.md` + `PROMPT_FLOW.md` |
