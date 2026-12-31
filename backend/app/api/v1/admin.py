"""Administration routes — strictly protected by server-side RBAC (FR-AUTH-10, FR-ADM-01..07)."""

from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_client_ip, require_admin
from app.core.exceptions import AppError
from app.db.models import Analysis, AuditLog, Feedback, ModelVersion, Source, Submission, User
from app.db.session import get_db
from app.schemas.admin import (
    AdminUserUpdateRequest,
    FlagReviewRequest,
    ModelVersionOut,
    SourceCreateRequest,
    SourceOut,
    SourceUpdateRequest,
)
from app.schemas.auth import UserPublic
from app.services.audit_service import record_audit

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get("/users")
async def list_users(
    q: Optional[str] = Query(default=None),
    user_status: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    filters = []
    if q:
        pat = f"%{q.strip()}%"
        filters.append(or_(User.name.ilike(pat), User.email.ilike(pat)))
    if user_status:
        filters.append(User.status == user_status)

    total = (await db.execute(select(func.count(User.id)).where(*filters))).scalar_one()
    users = (
        await db.execute(
            select(User).where(*filters).order_by(desc(User.created_at)).offset((page - 1) * page_size).limit(page_size)
        )
    ).scalars().all()
    return {"items": [UserPublic.model_validate(u) for u in users], "total": total, "page": page, "page_size": page_size}


@router.patch("/users/{user_id}", response_model=UserPublic)
async def update_user_status(
    user_id: uuid.UUID,
    payload: AdminUserUpdateRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if target is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "User not found.")
    if target.id == admin.id and payload.status == "suspended":
        raise AppError(status.HTTP_400_BAD_REQUEST, "INVALID_ACTION", "Administrators cannot suspend themselves.")

    target.status = payload.status
    await record_audit(
        db,
        f"admin.user.{payload.status}",
        actor_id=admin.id,
        target_type="user",
        target_id=str(target.id),
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(target)
    return UserPublic.model_validate(target)


@router.get("/submissions")
async def list_submissions(
    language: Optional[str] = None,
    verdict: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    filters = []
    if language:
        filters.append(Submission.language == language)
    if verdict:
        filters.append(Analysis.verdict == verdict)

    total = (await db.execute(select(func.count(Analysis.id)).join(Submission).where(*filters))).scalar_one()
    rows = (
        await db.execute(
            select(Analysis, Submission)
            .join(Submission)
            .where(*filters)
            .order_by(desc(Analysis.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return {
        "items": [
            {
                "analysis_id": str(a.id),
                "title": s.title,
                "input_type": s.input_type,
                "language": s.language,
                "status": a.status,
                "verdict": a.verdict,
                "confidence": float(a.confidence) if a.confidence is not None else None,
                "latency_ms": a.latency_ms,
                "created_at": a.created_at.isoformat(),
            }
            for a, s in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/sources", response_model=list[SourceOut])
async def list_sources(_: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Source).order_by(Source.category, Source.name))).scalars().all()
    return [SourceOut.model_validate(r) for r in rows]


@router.post("/sources", response_model=SourceOut, status_code=status.HTTP_201_CREATED)
async def create_source(
    payload: SourceCreateRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    domain_norm = payload.domain.strip().lower().removeprefix("https://").removeprefix("http://").strip("/")
    existing = (await db.execute(select(Source).where(func.lower(Source.domain) == domain_norm))).scalar_one_or_none()
    if existing:
        raise AppError(status.HTTP_409_CONFLICT, "DOMAIN_EXISTS", "A source with this domain already exists.")
    src = Source(
        name=payload.name.strip(),
        domain=domain_norm,
        category=payload.category,
        language=payload.language,
        reliability_weight=payload.reliability_weight,
        justification=payload.justification.strip(),
        enabled=True,
        updated_by=admin.id,
    )
    db.add(src)
    await db.flush()
    await record_audit(
        db,
        "admin.source.created",
        actor_id=admin.id,
        target_type="source",
        target_id=str(src.id),
        metadata={"domain": domain_norm, "category": payload.category},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(src)
    return SourceOut.model_validate(src)


@router.patch("/sources/{source_id}", response_model=SourceOut)
async def update_source(
    source_id: uuid.UUID,
    payload: SourceUpdateRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    src = (await db.execute(select(Source).where(Source.id == source_id))).scalar_one_or_none()
    if src is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Source not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(src, field, val)
    src.updated_by = admin.id
    await record_audit(
        db,
        "admin.source.updated",
        actor_id=admin.id,
        target_type="source",
        target_id=str(src.id),
        metadata=payload.model_dump(exclude_unset=True),
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(src)
    return SourceOut.model_validate(src)


@router.get("/flags")
async def list_flags(
    flag_status: Optional[str] = Query(default=None, alias="status"),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Feedback).order_by(desc(Feedback.created_at))
    if flag_status:
        stmt = stmt.where(Feedback.status == flag_status)
    rows = (await db.execute(stmt.limit(100))).scalars().all()
    return {
        "items": [
            {
                "id": str(f.id),
                "analysis_id": str(f.analysis_id),
                "user_id": str(f.user_id),
                "issue_type": f.issue_type,
                "reason": f.reason,
                "reference_url": f.reference_url,
                "status": f.status,
                "review_note": f.review_note,
                "reviewed_at": f.reviewed_at.isoformat() if f.reviewed_at else None,
                "created_at": f.created_at.isoformat(),
            }
            for f in rows
        ]
    }


@router.patch("/flags/{flag_id}")
async def review_flag(
    flag_id: uuid.UUID,
    payload: FlagReviewRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    flag = (await db.execute(select(Feedback).where(Feedback.id == flag_id))).scalar_one_or_none()
    if flag is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Feedback item not found.")
    flag.status = payload.status
    flag.review_note = payload.review_note.strip()
    flag.reviewed_by = admin.id
    flag.reviewed_at = datetime.now(timezone.utc)
    await record_audit(
        db,
        f"admin.flag.{payload.status}",
        actor_id=admin.id,
        target_type="feedback",
        target_id=str(flag.id),
        metadata={"analysis_id": str(flag.analysis_id)},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    return {"id": str(flag.id), "status": flag.status, "review_note": flag.review_note}


@router.get("/models", response_model=list[ModelVersionOut])
async def list_models(_: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(ModelVersion).order_by(desc(ModelVersion.created_at)))).scalars().all()
    return [ModelVersionOut.model_validate(r) for r in rows]


@router.get("/analytics")
async def system_analytics(_: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    total_users = (await db.execute(select(func.count(User.id)))).scalar_one()
    total_analyses = (await db.execute(select(func.count(Analysis.id)))).scalar_one()
    pending_flags = (
        await db.execute(select(func.count(Feedback.id)).where(Feedback.status == "pending"))
    ).scalar_one()
    status_rows = (
        await db.execute(select(Analysis.status, func.count(Analysis.id)).group_by(Analysis.status))
    ).all()
    avg_latency = (
        await db.execute(select(func.avg(Analysis.latency_ms)).where(Analysis.latency_ms.is_not(None)))
    ).scalar_one()

    return {
        "total_users": total_users,
        "total_analyses": total_analyses,
        "pending_flags": pending_flags,
        "by_status": {s: c for s, c in status_rows},
        "avg_latency_ms": round(float(avg_latency), 1) if avg_latency is not None else None,
    }


@router.get("/audit-logs")
async def list_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    total = (await db.execute(select(func.count(AuditLog.id)))).scalar_one()
    rows = (
        await db.execute(
            select(AuditLog).order_by(desc(AuditLog.created_at)).offset((page - 1) * page_size).limit(page_size)
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": str(r.id),
                "actor_id": str(r.actor_id) if r.actor_id else None,
                "action": r.action,
                "target_type": r.target_type,
                "target_id": r.target_id,
                "metadata": r.metadata_,
                "ip_address": str(r.ip_address) if r.ip_address else None,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }
