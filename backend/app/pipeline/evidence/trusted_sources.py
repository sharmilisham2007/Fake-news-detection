"""Admin-managed trusted & satire source lookup from PostgreSQL."""

from typing import Optional
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Source


async def lookup_source_by_url(db: AsyncSession, url: Optional[str]) -> Optional[Source]:
    if not url:
        return None
    hostname = (urlparse(url).hostname or "").lower().removeprefix("www.")
    if not hostname:
        return None
    rows = (await db.execute(select(Source).where(Source.enabled.is_(True)))).scalars().all()
    for src in rows:
        d = src.domain.lower().removeprefix("www.")
        if hostname == d or hostname.endswith("." + d):
            return src
    return None


async def count_enabled_sources(db: AsyncSession) -> int:
    return (await db.execute(select(func.count(Source.id)).where(Source.enabled.is_(True)))).scalar_one()
