"""Auth routes: signup, login, me. Google OAuth is stubbed for future wiring."""

from __future__ import annotations

import logging
import re
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.exceptions import AppError, ValidationAppError
from app.core.security import create_access_token, hash_password, verify_password
from app.db.database import get_db
from app.db.models import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SignupRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    name: str = Field("", max_length=120)


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class ForgotPasswordRequest(BaseModel):
    email: str


@router.post("/signup", response_model=AuthResponse)
async def signup(payload: SignupRequest, db: AsyncSession = Depends(get_db)) -> AuthResponse:
    email = payload.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise ValidationAppError("Invalid email address")
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none():
        raise AppError("Email already registered", code="email_taken", status_code=409)

    user = User(
        id=str(uuid.uuid4()),
        email=email,
        name=payload.name.strip() or email.split("@")[0],
        password_hash=hash_password(payload.password),
        provider="local",
    )
    db.add(user)
    await db.flush()
    token = create_access_token(user_id=user.id, email=user.email, is_admin=user.is_admin)
    logger.info("signup user=%s", user.email)
    return AuthResponse(
        access_token=token,
        user={"id": user.id, "email": user.email, "name": user.name, "is_admin": user.is_admin},
    )


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> AuthResponse:
    email = payload.email.strip().lower()
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise AppError("Invalid email or password", code="invalid_credentials", status_code=401)
    token = create_access_token(user_id=user.id, email=user.email, is_admin=user.is_admin)
    return AuthResponse(
        access_token=token,
        user={"id": user.id, "email": user.email, "name": user.name, "is_admin": user.is_admin},
    )


@router.get("/me")
async def me(user: User = Depends(get_current_user)) -> dict:
    return {"id": user.id, "email": user.email, "name": user.name, "is_admin": user.is_admin}


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest) -> dict:
    """Stub: production would email a reset link. Never reveal whether email exists."""
    return {
        "status": "ok",
        "message": "If that email exists, a password reset link would be sent. (Configure SMTP to enable.)",
        "email": payload.email.strip().lower(),
    }


@router.post("/google")
async def google_login_stub() -> dict:
    """Placeholder for Google OAuth — wire GOOGLE_CLIENT_ID/SECRET in a follow-up."""
    raise AppError(
        "Google Login is not configured yet. Use email/password signup, or set GOOGLE_CLIENT_ID.",
        code="google_not_configured",
        status_code=501,
    )
