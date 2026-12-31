"""Exact (SHA-256) and near-duplicate (token Jaccard) detection."""

from datetime import datetime, timedelta, timezone
import re
from typing import Optional
import uuid

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Analysis, Submission

_WORD_RE = re.compile(r"[\w\u0b80-\u0bff]+", re.UNICODE)


def _token_set(text: str) -> set[str]:
    return {t.lower() for t in _WORD_RE.findall(text) if len(t) > 2}


def jaccard_similarity(a: str, b: str) -> float:
    sa, sb = _token_set(a), _token_set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


async def find_recent_duplicate(
    db: AsyncSession,
    content_hash: str,
    content: str,
    exclude_analysis_id: Optional[uuid.UUID] = None,
    threshold: float = 0.85,
) -> Optional[Analysis]:
    """Look for a completed/partial duplicate within DUPLICATE_CACHE_HOURS."""
    since = datetime.now(timezone.utc) - timedelta(hours=settings.DUPLICATE_CACHE_HOURS)

    # 1. Exact SHA-256 match
    stmt = (
        select(Analysis)
        .join(Submission)
        .where(
            Submission.content_hash == content_hash,
            Analysis.status.in_(["completed", "partial"]),
            Analysis.created_at >= since,
        )
        .order_by(desc(Analysis.created_at))
        .limit(1)
    )
    if exclude_analysis_id:
        stmt = stmt.where(Analysis.id != exclude_analysis_id)
    exact = (await db.execute(stmt)).scalar_one_or_none()
    if exact:
        return exact

    # 2. Near-duplicate check across recent 50 analyses
    near_stmt = (
        select(Analysis, Submission.content)
        .join(Submission)
        .where(
            Analysis.status.in_(["completed", "partial"]),
            Analysis.created_at >= since,
        )
        .order_by(desc(Analysis.created_at))
        .limit(50)
    )
    if exclude_analysis_id:
        near_stmt = near_stmt.where(Analysis.id != exclude_analysis_id)

    for analysis, other_content in (await db.execute(near_stmt)).all():
        if jaccard_similarity(content, other_content) >= threshold:
            return analysis

    return None
