"""Personal dashboard statistics strictly scoped to the authenticated user (FR-DSH-04)."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.models import Analysis, Submission, User
from app.db.session import get_db
from app.schemas.analysis import VERDICT_LABELS

router = APIRouter(tags=["Dashboard"])


@router.get("/dashboard")
async def get_dashboard(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    total = (
        await db.execute(
            select(func.count(Analysis.id)).join(Submission).where(Submission.user_id == user.id)
        )
    ).scalar_one()

    verdict_rows = (
        await db.execute(
            select(Analysis.verdict, func.count(Analysis.id))
            .join(Submission)
            .where(Submission.user_id == user.id, Analysis.verdict.is_not(None))
            .group_by(Analysis.verdict)
        )
    ).all()
    by_verdict = {k: 0 for k in VERDICT_LABELS}
    for v, count in verdict_rows:
        if v in by_verdict:
            by_verdict[v] = count

    lang_rows = (
        await db.execute(
            select(Submission.language, func.count(Analysis.id))
            .join(Submission)
            .where(Submission.user_id == user.id)
            .group_by(Submission.language)
        )
    ).all()
    by_language = {lang: count for lang, count in lang_rows}

    since = datetime.now(timezone.utc) - timedelta(days=30)
    day_col = func.date_trunc("day", Analysis.created_at).label("day")
    activity_rows = (
        await db.execute(
            select(day_col, func.count(Analysis.id))
            .join(Submission)
            .where(Submission.user_id == user.id, Analysis.created_at >= since)
            .group_by(day_col)
            .order_by(day_col)
        )
    ).all()
    activity = [{"date": d.date().isoformat(), "count": c} for d, c in activity_rows]

    recent_rows = (
        await db.execute(
            select(Analysis, Submission)
            .join(Submission)
            .where(Submission.user_id == user.id)
            .order_by(desc(Analysis.created_at))
            .limit(10)
        )
    ).all()
    recent = [
        {
            "id": str(a.id),
            "title": s.title,
            "language": s.language,
            "status": a.status,
            "verdict": a.verdict,
            "verdict_label": VERDICT_LABELS.get(a.verdict) if a.verdict else None,
            "model_confidence": float(a.confidence) if a.confidence is not None else None,
            "created_at": a.created_at.isoformat(),
        }
        for a, s in recent_rows
    ]

    return {
        "total_analyses": total,
        "by_verdict": by_verdict,
        "by_language": by_language,
        "activity_30d": activity,
        "recent_analyses": recent,
    }
