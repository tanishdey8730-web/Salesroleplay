# Architecture — AI Sales Roleplay Voice Bot

This document explains the data flow, the separation of concerns, and the key
tradeoffs — written so it can be defended in a technical interview and modified
live without AI assistance.

---

## 1. Objective

A bot you can **talk to** that roleplays as a **customer** (not an assistant),
so a salesperson can practice pitching. It stays in character, pushes back,
raises objections, and negotiates like a real prospect. After the call it can
score the conversation.

---

## 2. Voice approach chosen — and why

**Chosen: option (b), a self-built pipeline, running half-duplex (push-to-talk).**

```
Browser mic ──record──▶ React ──POST /voice (audio)──▶ FastAPI
                                                          │
                                    ┌─────────────────────┼──────────────────────┐
                                    ▼                     ▼                      ▼
                                 STT (Whisper)      chat_service          TTS (OpenAI/11L)
                                    │             (persona+difficulty        │
                              transcript            + history + LLM)      audio bytes
                                    └──────────────────┬───────────────────┘
                                                       ▼
                              React ◀──{transcript, reply, audio_base64}── FastAPI
                                 │
                          play audio + captions
```

### Why (b) over (a) managed voice-agent API (Vapi / Retell / ElevenLabs CAI)

| Factor | (b) Self-built pipeline *(chosen)* | (a) Managed voice-agent API |
|--------|-----------------------------------|-----------------------------|
| **Explainability / live edits** | Every hop is our own code — trivial to explain and modify live | Core loop hidden behind vendor config + LLM webhooks |
| **Reuse** | Shares the exact persona / difficulty / scoring / memory modules with text chat | Persona injection must be re-implemented inside the vendor's custom-LLM webhook |
| **Latency** | We control and can optimize each stage | Lower out-of-the-box, but internals are opaque |
| **Demo setup** | One API key (OpenAI) | Vendor account + agent/phone config + public webhook tunnel |
| **Interview signal** | Shows real engineering: audio capture, streaming, error handling | Shows integration skill, less depth |

**Reason in one line:** control + explainability + reuse of an already-clean
backend, within the assignment's time budget.

### Why half-duplex (push-to-talk), not full-duplex streaming

Full-duplex (barge-in, voice-activity detection, WebSocket audio streaming) is
both hard to build and hard to defend live. Half-duplex — hold to talk, release,
bot replies — is still a genuine spoken conversation, keeps latency predictable,
and every failure mode is easy to reason about.

**Upgrade path (documented, not built):** swap the `POST /voice` request/response
for a WebSocket that streams mic audio to a streaming STT, streams LLM tokens
into a streaming TTS, and plays audio incrementally — adding VAD for barge-in.
The persona/difficulty/scoring modules would not change.

---

## 3. Separation of concerns (three prompt modules)

This is the core design point. **WHO / HOW-HARD / GRADING are three separate files**,
so none of them bleeds into the others:

| Concern | Lives in | Answers |
|---------|----------|---------|
| **Persona (WHO)** | `personas/*.json` + persona block in `prompt_service.py` | Who is this customer? industry, temperament, objection_style, opening_context |
| **Difficulty (HOW HARD)** | `prompts/difficulty_policies.txt` | How tough today? objections/turn, patience, closeability, concession_rate |
| **Roleplay frame (STAY IN CHARACTER)** | `prompts/roleplay_system.txt` | Global rules: never break character, never admit AI, be concise |
| **Scoring (GRADING)** | `prompts/scoring_system.txt` (separate LLM call, `temperature` low, JSON mode) | Grade the *salesperson*; never runs during roleplay |

`prompt_service.build_roleplay_system_prompt()` composes persona + difficulty +
frame at runtime. Scoring uses a **completely separate** system prompt via
`POST /score`, so grading logic can never leak into the live conversation.

Adding a 9th persona = **add one JSON file**. No code change.

---

## 4. Where state lives

| State | Store | Notes |
|-------|-------|-------|
| Persona content | `personas/*.json` (read-only config) | Loaded + cached by `persona_service` |
| Difficulty policy | `prompts/difficulty_policies.txt` | Behavior knobs, referenced by the prompt |
| Session + full transcript | **SQLite** (`sessions`, `messages`) | Keyed by `session_id`; survives a mid-call reconnect |
| Score report | SQLite (`scores`) | Cached so re-scoring is idempotent |
| Client-side session id / captions | React `SessionContext` (sessionStorage) | Lets the browser resume after a refresh |

The backend is otherwise **stateless per request** — the same session can be
continued by any worker because history is read from SQLite each turn.

---

## 5. Request lifecycle — one voice turn

1. Browser records one utterance (`MediaRecorder`, webm/opus).
2. `POST /voice` (multipart: `audio`, `persona_id`, `difficulty`, `session_id?`).
3. `STTService.transcribe()` → text. Empty/silent → `needs_retry`, **no LLM call**.
4. `ChatService.chat()` appends the salesperson turn, builds the persona+difficulty
   prompt from history, calls the LLM (Claude or OpenAI), appends the reply.
5. `TTSService.synthesize()` → MP3 bytes (persona-specific voice if set).
6. Response: `{ user_transcript, reply, audio_base64, ... }`.
7. Browser plays audio and renders captions.

---

## 6. Failure modes (explicit, graceful)

| Failure | Where handled | Behavior |
|---------|---------------|----------|
| Mic permission denied | `useVoiceRecorder` | Banner + text-chat fallback link; no crash |
| Browser can't record (no HTTPS/mic) | `useVoiceRecorder` | `unsupported`/`nodevice` banner |
| STT silence / timeout | `voice.py` + `stt_service` | `needs_retry=true`, "Didn't catch that", no LLM call |
| STT provider error / bad key | `stt_service` → `AppError` | Mapped HTTP error (401/429/504), shown in UI |
| TTS failure | `tts_service` returns `None` | Conversation continues **text-only** (`voice_available=false`) |
| LLM rate limit / bad key | `llm_service` | Mapped error surfaced to UI |
| Session drop mid-call | SQLite + client `session_id` | Reconnect resumes history |

---

## 7. Provider swappability

All three AI stages are behind env flags, so nothing but `.env` changes to swap:

- Reasoning: `LLM_PROVIDER=anthropic|openai|mock`
- STT: `STT_PROVIDER=openai|mock`
- TTS: `TTS_PROVIDER=openai|elevenlabs|mock`

`mock` mode makes the entire loop run **without any API key** (deterministic
transcript, canned replies, captions-only) — useful for tests and offline demos.

---

## 8. Incremental build order (as delivered)

1. **Voice loop end-to-end** — `/voice` (STT → LLM → TTS) + hold-to-talk UI, one persona.
2. **Persona + difficulty configurability** — wired to the existing selector; difficulty
   changes behavior via the policy file, not flavor text.
3. **Scoring** — end-call → separate `/score` prompt → results dashboard.
