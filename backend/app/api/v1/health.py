"""Health and readiness probes."""

from fastapi import APIRouter

from app.core.config import settings
from app.core.rate_limit import get_redis
from app.db.session import check_db_health

router = APIRouter(tags=["Health"])


@router.get("/health")
async def liveness():
    return {"status": "ok", "service": settings.APP_NAME}


@router.get("/health/ready")
async def readiness():
    db_ok = await check_db_health()
    redis_ok = (await get_redis()) is not None
    return {
        "status": "ready" if db_ok else "degraded",
        "database": "connected" if db_ok else "unavailable",
        "redis": "connected" if redis_ok else "fallback_memory",
        "model_mode": settings.MODEL_MODE,
        "providers": {
            "google_factcheck": "configured" if settings.GOOGLE_FACTCHECK_API_KEY else "missing_key",
            "search_api": settings.SEARCH_API_PROVIDER if settings.SEARCH_API_KEY else "missing_key",
            "mock_evidence_allowed": settings.ALLOW_MOCK_EVIDENCE,
        },
    }
