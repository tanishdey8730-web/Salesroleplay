"""Vercel serverless entrypoint for the FastAPI backend.

Every request to ``/api/*`` is routed here by ``vercel.json``. The real
application lives in ``backend/app/main.py``; we mount it under ``/api`` so its
routes (``/health``, ``/chat``, ...) are served at ``/api/health``,
``/api/chat``, ... in production — without changing the app for local
development, where it still runs at the root via ``uvicorn app.main:app``.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

# Make the backend package importable from inside the Vercel bundle.
BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI  # noqa: E402
from fastapi.requests import Request  # noqa: E402

from app.db.database import init_db  # noqa: E402
from app.main import app as backend_app  # noqa: E402

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

_db_ready = False
_db_lock = asyncio.Lock()


@app.middleware("http")
async def _ensure_db_initialized(request: Request, call_next):
    # Serverless cold starts don't reliably fire ASGI lifespan events, and the
    # SQLite file lives in the ephemeral /tmp dir, so guarantee the schema exists
    # before the first request each cold start.
    global _db_ready
    if not _db_ready:
        async with _db_lock:
            if not _db_ready:
                await init_db()
                _db_ready = True
    return await call_next(request)


# Mounting strips the "/api" prefix, so the backend app keeps serving "/health",
# "/chat", etc. exactly as it does locally.
app.mount("/api", backend_app)
