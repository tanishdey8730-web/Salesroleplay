# AI Sales Roleplay Chatbot

Practice sales conversations against realistic AI customer personas. The model stays in character, raises objections, negotiates, and scores your performance when you end the call.

Built for an Automation Engineer interview assignment — modular FastAPI backend, React frontend, prompt-engineered personas, SQLite conversation memory, and structured JSON scoring.

## Features

- Premium landing page with persona selector, difficulty levels, industry filter, and dark/light theme
- 11 customer personas (JSON) including Silent, Curious, Decision Maker
- **Dynamic persona engine**: any persona × any industry, composed at runtime (no file explosion)
- **Industry intelligence**: 8 industries with buyer language, pain points, objections, buying signals
- **Conversation memory**: sliding window + deterministic digest of older turns (prices/promises)
- Multi-provider LLM: OpenAI, Anthropic, Gemini, Groq, OpenRouter (+ mock)
- Multi-mode AI: customer roleplay, sales coach, product expert, interview coach (auto-routed)
- Streaming chat (`POST /chat/stream`), retries, graceful fallbacks
- Browser voice (STT/TTS) + optional Whisper/OpenAI TTS
- Extended scoring + TXT/PDF reports
- Analytics dashboard (streak, graphs, leaderboard)
- Optional JWT auth (signup/login); guest mode by default
- Settings: provider, voice, mute, speed, volume, continuous listening

See `CHANGELOG.md` for the full upgrade list and stubs (Google OAuth, SMTP reset).

## Documentation

- `ARCHITECTURE.md` — components and boundaries
- `DATA_FLOW.md` — end-to-end request/response flow
- `PROMPT_FLOW.md` — how each system prompt is assembled
- `DESIGN_DECISIONS.md` — rationale + assignment-requirement mapping

## Architecture

```text
React (Vite)  --REST/SSE-->  FastAPI  --prompts+history-->  OpenAI / Gemini / Groq / …
                              |
                           SQLite (or Postgres via DATABASE_URL)
                              |
                     personas/ + prompts/
```

### API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Liveness check |
| GET | `/personas` | List customer personas |
| POST | `/chat` | Send salesperson message (text), get customer reply |
| POST | `/voice` | Send recorded audio → transcript + in-character reply + synthesized audio |
| POST | `/score` | Generate performance report for a session |
| POST | `/reset` | Mark session reset for a fresh run |

### Voice mode

Real-time (half-duplex, push-to-talk) spoken roleplay: browser mic → Whisper STT
→ Claude/OpenAI (in character) → OpenAI/ElevenLabs TTS → audio played back with
live captions. See `ARCHITECTURE.md` for the data flow and the voice-approach
tradeoffs. From the landing page choose **Start Voice Call**; tap the mic to start talking,
tap again to send. In Chrome/Edge it uses the browser's built-in speech
recognition + synthesis (no API key needed); with an OpenAI key it uses
Whisper + OpenAI TTS for higher quality.

> Voice requires a real `OPENAI_API_KEY` (Whisper + TTS). With `STT_PROVIDER=mock`
> / `TTS_PROVIDER=mock` the loop still runs (canned transcript, captions only) so
> the UI is demoable without a key.

Interactive docs: `http://127.0.0.1:8000/docs`

## Project structure

```text
backend/          FastAPI app, services, SQLite
frontend/         React + Vite + Tailwind UI
personas/         Customer persona JSON files
prompts/          System + scoring prompt templates
config/           Non-secret defaults
```

## Prerequisites

- Python 3.11+
- Node.js 20+
- An OpenAI API key (or Anthropic key if using Claude)

## Local setup

### 1. Environment

```bash
cp .env.example .env
```

For a **full UI demo without an API key**, temporarily set:

```env
LLM_PROVIDER=mock
STT_PROVIDER=mock
TTS_PROVIDER=mock
```

For **real OpenAI-powered replies** (default):

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-5
STT_PROVIDER=openai
TTS_PROVIDER=openai
```

Never commit real keys. Copy from `.env.example`.

### 2. Backend

```bash
cd backend
python -m venv .venv

# Windows
.\.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Docker

```bash
cp .env.example .env
# set OPENAI_API_KEY in .env
docker compose up --build
```

- Frontend: http://localhost:5173  
- Backend: http://localhost:8000  

## Conversation lifecycle

1. Choose persona + difficulty on the landing page
2. Chat via `POST /chat` (session memory accumulates in SQLite)
3. Click **End Conversation** → `POST /score`
4. Review dashboard; download report; restart via `POST /reset`

## Prompt engineering

- `prompts/roleplay_system.txt` — hard rules to stay in character as the customer
- `prompts/difficulty_policies.txt` — easy / medium / hard behavior
- `prompts/scoring_system.txt` — structured JSON rubric for the salesperson only
- Persona JSON is injected at runtime by `prompt_service.py`

## Switching to Claude

In `.env`:

```env
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=your-key
```

## Testing

```bash
cd backend
.\.venv\Scripts\activate   # or source .venv/bin/activate
pytest -q
```

## Manual test checklist

- [ ] `/health` returns ok
- [ ] `/personas` returns 8 personas
- [ ] Landing loads personas and theme toggle works
- [ ] Chat returns in-character customer replies
- [ ] Empty message is rejected
- [ ] End conversation produces scores 0–100 and feedback lists
- [ ] Download report works
- [ ] Restart clears local session and returns to landing
- [ ] Missing API key returns a clear error (not a stack trace in UI)

## Security notes

- Never commit `.env`
- API keys live only on the backend
- CORS is restricted to configured frontend origins
- Inputs are validated with Pydantic (length, required fields)

## Interview talking points

- Separation of routers vs services vs prompts/personas
- Why SQLite for v1 and how you’d swap to MongoDB/Postgres
- How difficulty and persona injection change model behavior without code branches
- Structured outputs for scoring and Pydantic validation
- Error mapping for rate limits, timeouts, and invalid keys
