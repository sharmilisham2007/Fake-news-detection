"""Redis-backed sliding window rate limiter with safe in-memory fallback (SEC-05)."""

import logging
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

import redis.asyncio as aioredis
from fastapi import status

from app.core.config import settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

_redis_client: Optional[aioredis.Redis] = None
_memory_buckets: Dict[str, Deque[float]] = defaultdict(deque)


async def get_redis() -> Optional[aioredis.Redis]:
    global _redis_client
    if _redis_client is None:
        try:
            _redis_client = aioredis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
            await _redis_client.ping()
        except Exception as exc:
            logger.warning("Redis unavailable (%s); falling back to in-memory rate limiting", exc)
            _redis_client = None
    return _redis_client


async def enforce_rate_limit(key: str, limit: int, window_seconds: int) -> None:
    """Enforce at most `limit` requests per `window_seconds` for `key`."""
    now = time.time()
    client = await get_redis()

    if client is not None:
        redis_key = f"rl:{key}"
        try:
            pipe = client.pipeline()
            pipe.zremrangebyscore(redis_key, 0, now - window_seconds)
            pipe.zadd(redis_key, {f"{now}:{time.monotonic_ns()}": now})
            pipe.zcard(redis_key)
            pipe.expire(redis_key, window_seconds)
            _, _, count, _ = await pipe.execute()
            if count > limit:
                raise AppError(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    code="RATE_LIMITED",
                    message=f"Rate limit exceeded ({limit} requests per {window_seconds}s). Please try again later.",
                    headers={"Retry-After": str(window_seconds)},
                )
            return
        except AppError:
            raise
        except Exception as exc:
            logger.warning("Redis rate limit failed (%s); using in-memory fallback", exc)

    # In-memory fallback for single-process dev/testing
    bucket = _memory_buckets[key]
    cutoff = now - window_seconds
    while bucket and bucket[0] <= cutoff:
        bucket.popleft()
    if len(bucket) >= limit:
        raise AppError(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="RATE_LIMITED",
            message=f"Rate limit exceeded ({limit} requests per {window_seconds}s). Please try again later.",
            headers={"Retry-After": str(window_seconds)},
        )
    bucket.append(now)
