"""Auth dependencies and optional protection."""

from __future__ import annotations

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import decode_token
from app.db.database import get_db
from app.db.models import User


async def get_current_user_optional(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = decode_token(token)
    except ValueError:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_current_user(
    user: User | None = Depends(get_current_user_optional),
) -> User:
    if not user:
        raise AppError("Authentication required", code="unauthorized", status_code=401)
    return user


async def require_auth_if_configured(
    user: User | None = Depends(get_current_user_optional),
) -> User | None:
    """If AUTH_REQUIRED=true, demand a logged-in user; otherwise allow guests."""
    if get_settings().auth_required and not user:
        raise AppError("Authentication required", code="unauthorized", status_code=401)
    return user
