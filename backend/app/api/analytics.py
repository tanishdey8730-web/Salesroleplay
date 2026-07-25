"""Analytics + admin summary endpoints."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_current_user_optional
from app.core.exceptions import AppError
from app.db.database import get_db
from app.db.models import ConversationSession, ScoreReport, User

router = APIRouter(tags=["analytics"])


@router.get("/analytics/summary")
async def analytics_summary(
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
) -> dict:
    """Aggregate practice stats (scoped to user when logged in, else global demo)."""
    q = select(ConversationSession).options(
        selectinload(ConversationSession.score),
        selectinload(ConversationSession.messages),
    )
    if user:
        q = q.where(ConversationSession.user_id == user.id)
    result = await db.execute(q.order_by(ConversationSession.created_at.desc()).limit(200))
    sessions = list(result.scalars().all())

    scored = [s for s in sessions if s.score]
    scores = [s.score.overall for s in scored]
    total_calls = len(sessions)
    avg = round(sum(scores) / len(scores), 1) if scores else 0.0
    total_score = round(sum(scores), 1)

    # Practice streak: consecutive days with at least one session ending today backwards
    days = sorted(
        {
            (s.created_at.replace(tzinfo=timezone.utc) if s.created_at.tzinfo is None else s.created_at)
            .astimezone(timezone.utc)
            .date()
            for s in sessions
        },
        reverse=True,
    )
    streak = 0
    cursor = datetime.now(timezone.utc).date()
    for d in days:
        if d == cursor or d == cursor - timedelta(days=streak):
            if d == cursor - timedelta(days=streak):
                streak += 1
            elif d == cursor:
                streak = max(streak, 1)
            cursor = d
        else:
            break
    if days and days[0] == datetime.now(timezone.utc).date():
        # recompute properly
        streak = 0
        expected = datetime.now(timezone.utc).date()
        for d in days:
            if d == expected:
                streak += 1
                expected = expected - timedelta(days=1)
            elif d < expected:
                break

    # Weekly averages (last 8 weeks)
    weekly: dict[str, list[float]] = defaultdict(list)
    for s in scored:
        created = s.created_at if s.created_at.tzinfo else s.created_at.replace(tzinfo=timezone.utc)
        week = created.strftime("%Y-W%W")
        weekly[week].append(s.score.overall)
    weekly_analytics = [
        {"week": w, "avg_score": round(sum(v) / len(v), 1), "calls": len(v)}
        for w, v in sorted(weekly.items())[-8:]
    ]

    monthly: dict[str, list[float]] = defaultdict(list)
    for s in scored:
        created = s.created_at if s.created_at.tzinfo else s.created_at.replace(tzinfo=timezone.utc)
        month = created.strftime("%Y-%m")
        monthly[month].append(s.score.overall)
    monthly_analytics = [
        {"month": m, "avg_score": round(sum(v) / len(v), 1), "calls": len(v)}
        for m, v in sorted(monthly.items())[-6:]
    ]

    recent = []
    for s in sessions[:10]:
        recent.append(
            {
                "session_id": s.id,
                "persona_id": s.persona_id,
                "difficulty": s.difficulty,
                "status": s.status,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "overall": s.score.overall if s.score else None,
                "messages": len(s.messages),
            }
        )

    improvement = [
        {"session_id": s.id, "overall": s.score.overall, "created_at": s.created_at.isoformat()}
        for s in reversed(scored[-12:])
    ]

    return {
        "total_calls": total_calls,
        "practice_streak": streak,
        "total_score": total_score,
        "average_score": avg,
        "improvement_graph": improvement,
        "weekly_analytics": weekly_analytics,
        "monthly_analytics": monthly_analytics,
        "recent_sessions": recent,
    }


@router.get("/analytics/leaderboard")
async def leaderboard(db: AsyncSession = Depends(get_db)) -> dict:
    """Top users by average score (requires scored sessions with user_id)."""
    result = await db.execute(
        select(
            User.id,
            User.name,
            User.email,
            func.count(ScoreReport.id).label("calls"),
            func.avg(ScoreReport.overall).label("avg_score"),
        )
        .join(ConversationSession, ConversationSession.user_id == User.id)
        .join(ScoreReport, ScoreReport.session_id == ConversationSession.id)
        .group_by(User.id)
        .order_by(func.avg(ScoreReport.overall).desc())
        .limit(20)
    )
    rows = result.all()
    return {
        "leaderboard": [
            {
                "user_id": r.id,
                "name": r.name or r.email.split("@")[0],
                "calls": r.calls,
                "avg_score": round(float(r.avg_score or 0), 1),
            }
            for r in rows
        ]
    }


@router.get("/admin/overview")
async def admin_overview(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    if not user.is_admin:
        raise AppError("Admin only", code="forbidden", status_code=403)
    users = (await db.execute(select(func.count(User.id)))).scalar() or 0
    sessions = (await db.execute(select(func.count(ConversationSession.id)))).scalar() or 0
    scores = (await db.execute(select(func.count(ScoreReport.id)))).scalar() or 0
    return {"users": users, "sessions": sessions, "scores": scores}
