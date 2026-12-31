"""Append-only audit log writer (FR-ADM-07, SEC-11)."""

from typing import Any, Dict, Optional
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog

_SENSITIVE_KEYS = {"password", "password_hash", "token", "access_token", "refresh_token", "secret", "api_key"}


def _sanitize(meta: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not meta:
        return {}
    return {k: ("[REDACTED]" if k.lower() in _SENSITIVE_KEYS else v) for k, v in meta.items()}


async def record_audit(
    db: AsyncSession,
    action: str,
    actor_id: Optional[uuid.UUID] = None,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> None:
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        metadata_=_sanitize(metadata),
        ip_address=ip_address,
    )
    db.add(entry)
    await db.flush()
