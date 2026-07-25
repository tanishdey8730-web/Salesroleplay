# DATA FLOW

End-to-end data flow for the AI Sales Roleplay platform. Read alongside
`ARCHITECTURE.md` (components) and `PROMPT_FLOW.md` (how prompts are assembled).

## 1. Session start (Landing page)

```
User picks persona + difficulty + industry
        │
        ▼
GET /personas ──► persona_service (personas/*.json)
                  + industry_service (config/industries.json)
        │
        ▼
Frontend caches choice in SettingsContext
```

## 2. A single chat turn

```
Frontend (Chat.jsx / Voice.jsx)
   │  POST /chat { session_id?, persona_id, difficulty, message, industry, provider? }
   ▼
api/chat.py ──► ChatService.chat()
   │
   ├─ prepare_turn():
   │     1. validate + persist salesperson Message (SQLite)
   │     2. load full message list; take last N as `history` (sliding window)
   │     3. intent_service.detect_mode(message, prior)  → mode
   │     4. persona_engine.compose_persona(persona_id, industry)   ← base + industry intel
   │     5. memory_service.build_digest(all_messages, window)      ← older-turn memory
   │     6. prompt_service.build_mode_system_prompt(mode, persona, difficulty, digest)
   │
   ├─ llm_service.chat(system, history)  → provider adapter (OpenAI/Gemini/Groq/OpenRouter/mock)
   │        (retries, then graceful FALLBACK_BY_MODE on failure)
   │
   ├─ persist customer Message (SQLite)
   ▼
Response { session_id, reply, mode }  ──►  Frontend renders + (Voice) speaks reply
```

Streaming (`POST /chat/stream`) is identical except the reply is emitted as
Server-Sent Events: `mode` → `delta`* → `done`, then persisted once complete.

## 3. Voice turn

```
Mic ─► STT (server Whisper if key, else browser SpeechRecognition)
     ─► transcript ─► same /voice or /chat path as above
Reply ─► TTS (server OpenAI TTS if key, else browser speechSynthesis)
```

Fallback is automatic: no API key ⇒ browser voice; the UI shows which is active.

## 4. Scoring (end of conversation)

```
POST /score/{session_id}
   ▼
scoring_service: load transcript ─► prompt_service.build_scoring_user_payload
   ▼
llm_service.chat(scoring_system, payload)  → strict JSON
   ▼
persist ScoreReport (+ details_json)  ─►  ScoreResponse (metrics + feedback)
   ▼
GET /export/{session_id}/pdf  → downloadable report
```

## 5. Persistence model (SQLite)

```
User 1───* ConversationSession 1───* Message
                     │
                     1───1 ScoreReport (overall + details_json)
```

Lightweight column migrations run on startup (`db/database.py`) so existing
SQLite files gain new columns (`user_id`, `industry`, `details_json`) safely.
