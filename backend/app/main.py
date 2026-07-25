"""FastAPI application entrypoint."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import analytics, auth, chat, export, health, personas, reset, score, voice
from app.core.config import get_settings, validate_runtime_config
from app.core.exceptions import AppError
from app.core.logging import setup_logging
from app.db.database import init_db

settings = get_settings()
setup_logging(settings.debug)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    for warning in validate_runtime_config(settings):
        logger.warning("CONFIG: %s", warning)
    logger.info("%s v%s ready (llm=%s)", settings.app_name, settings.app_version, settings.llm_provider)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI Sales Roleplay — multi-provider LLM, voice, scoring, analytics.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(personas.router)
app.include_router(chat.router)
app.include_router(voice.router)
app.include_router(score.router)
app.include_router(reset.router)
app.include_router(analytics.router)
app.include_router(export.router)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "code": exc.code},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error")
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {exc}", "code": "internal_error"},
    )


@app.get("/")
async def root() -> dict:
    return {"app": settings.app_name, "version": settings.app_version, "docs": "/docs", "health": "/health"}
