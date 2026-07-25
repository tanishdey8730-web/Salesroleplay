"""Basic API and persona loading tests (no live LLM required for persona/health)."""

import sys
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402
from app.services import persona_service  # noqa: E402
from app.services.prompt_service import build_roleplay_system_prompt  # noqa: E402


@pytest.fixture(autouse=True)
async def _init_db(monkeypatch):
    # Tests always run on mock so they don't need a live OpenAI key.
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("STT_PROVIDER", "mock")
    monkeypatch.setenv("TTS_PROVIDER", "mock")
    from app.core.config import get_settings
    from app.db.database import init_db

    get_settings.cache_clear()
    await init_db()
    yield
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_health():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_personas_list():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/personas")
    assert res.status_code == 200
    personas = res.json()["personas"]
    assert len(personas) >= 8
    ids = {p["id"] for p in personas}
    assert "skeptical" in ids
    assert "silent" in ids
    assert "curious" in ids
    assert "decision_maker" in ids
    assert "industries" in res.json()


def test_persona_files_load():
    personas = persona_service.list_personas()
    assert len(personas) >= 8
    friendly = persona_service.get_persona("friendly")
    assert friendly["name"]


def test_prompt_includes_persona_and_difficulty():
    persona = persona_service.get_persona("budget")
    prompt = build_roleplay_system_prompt(persona, "hard")
    assert "Budget Customer" in prompt
    assert "HARD" in prompt
    assert "NOT an AI assistant" in prompt or "CUSTOMER" in prompt


@pytest.mark.asyncio
async def test_voice_turn_mock_loop():
    """End-to-end voice loop using mock STT/LLM/TTS (no API key needed)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/voice",
            files={"audio": ("speech.webm", b"\x00\x01\x02fake-audio", "audio/webm")},
            data={"persona_id": "skeptical", "difficulty": "hard"},
        )
    assert res.status_code == 200
    body = res.json()
    assert body["user_transcript"]  # mock STT returns a canned transcript
    assert body["reply"]  # mock LLM returns a canned in-character reply
    assert body["needs_retry"] is False
    assert body["session_id"]


@pytest.mark.asyncio
async def test_chat_then_score_flow():
    """Regression: chat + score must not hit an async lazy-load 500."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        chat_res = await client.post(
            "/chat",
            json={
                "persona_id": "friendly",
                "difficulty": "easy",
                "message": "Hi, I'd love to show you how we can help.",
            },
        )
        assert chat_res.status_code == 200
        session_id = chat_res.json()["session_id"]

        score_res = await client.post("/score", json={"session_id": session_id})
    assert score_res.status_code == 200
    body = score_res.json()
    assert 0 <= body["overall"] <= 100
    assert isinstance(body["strengths"], list)
    assert body["total_messages"] >= 2


@pytest.mark.asyncio
async def test_chat_rejects_empty_message():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/chat",
            json={
                "persona_id": "friendly",
                "difficulty": "easy",
                "message": "   ",
            },
        )
    assert res.status_code == 422
