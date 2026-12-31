"""Core analyses routes: submit, upload, poll status/report, history, cancel, delete, feedback."""

from datetime import datetime, timezone
import hashlib
from typing import Optional
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Header, Query, Request, UploadFile, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.deps import get_client_ip, get_current_user, get_optional_user
from app.core.config import MANDATORY_DISCLAIMER, settings
from app.core.exceptions import AppError
from app.core.rate_limit import enforce_rate_limit
from app.core.security import constant_time_equals, generate_opaque_token, hash_token
from app.db.models import Analysis, Claim, Feedback, Submission, User
from app.db.session import get_db
from app.schemas.analysis import (
    AnalysisCreateRequest,
    AnalysisListItem,
    AnalysisQueuedResponse,
    AnalysisReportResponse,
    ClaimOut,
    EvidenceOut,
    FeedbackCreateRequest,
    PaginatedAnalysesResponse,
    SubmissionSummary,
    VERDICT_LABELS,
)
from app.schemas.auth import MessageResponse
from app.services.content_extractor import extract_from_html, extract_from_upload
from app.services.ssrf_guard import fetch_url_safely
from app.pipeline.orchestrator import run_analysis_pipeline

router = APIRouter(tags=["Analyses"])


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()


def _quick_language_detect(text: str) -> str:
    """Lightweight Unicode script heuristic (refined in Phase 3 pipeline)."""
    tamil_chars = sum(1 for c in text if "\u0b80" <= c <= "\u0bff")
    latin_chars = sum(1 for c in text if ("a" <= c.lower() <= "z"))
    if tamil_chars >= 5 and tamil_chars >= latin_chars * 0.2:
        return "ta"
    if latin_chars >= 5:
        return "en"
    return "unsupported"


def _verify_access(analysis: Analysis, user: Optional[User], guest_token: Optional[str]) -> None:
    sub = analysis.submission
    if user and (user.role == "admin" or (sub.user_id is not None and sub.user_id == user.id)):
        return
    if guest_token and sub.guest_token_hash and constant_time_equals(hash_token(guest_token), sub.guest_token_hash):
        return
    raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You do not have permission to view this analysis.")


def _serialize_report(analysis: Analysis) -> AnalysisReportResponse:
    sub = analysis.submission
    claims_out = [
        ClaimOut(
            id=c.id,
            claim_text=c.claim_text,
            claim_order=c.claim_order,
            check_worthiness=float(c.check_worthiness),
            status=c.status,
            evidence=[EvidenceOut.model_validate(e) for e in c.evidence_items],
        )
        for c in analysis.claims
    ]
    return AnalysisReportResponse(
        id=analysis.id,
        status=analysis.status,
        progress={
            "current_stage": analysis.current_stage,
            "total_stages": 5,
            "stages": analysis.stage_details or [],
        },
        submission=SubmissionSummary(
            input_type=sub.input_type,
            title=sub.title,
            url=sub.url,
            publisher=sub.publisher,
            author=sub.author,
            published_at=sub.published_at,
            language=sub.language,
            is_recirculated=sub.is_recirculated,
        ),
        verdict=analysis.verdict,
        verdict_label=VERDICT_LABELS.get(analysis.verdict) if analysis.verdict else None,
        model_confidence=float(analysis.confidence) if analysis.confidence is not None else None,
        tags=analysis.tags or [],
        explanation=analysis.explanation,
        missing_evidence=analysis.missing_evidence or [],
        sources_unavailable=analysis.sources_unavailable or [],
        claims=claims_out,
        disclaimer=MANDATORY_DISCLAIMER,
        analyzed_at=analysis.completed_at,
        created_at=analysis.created_at,
    )


async def _load_analysis(db: AsyncSession, analysis_id: uuid.UUID) -> Analysis:
    stmt = (
        select(Analysis)
        .options(
            selectinload(Analysis.submission),
            selectinload(Analysis.claims).selectinload(Claim.evidence_items),
        )
        .where(Analysis.id == analysis_id)
    )
    analysis = (await db.execute(stmt)).scalar_one_or_none()
    if analysis is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Analysis record not found.")
    return analysis


@router.post("/analyses", response_model=AnalysisQueuedResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_analysis(
    payload: AnalysisCreateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    ip = get_client_ip(request)
    if user:
        await enforce_rate_limit(f"analyses:u:{user.id}", settings.RATE_LIMIT_ANALYSES_PER_HOUR_USER, 3600)
    else:
        await enforce_rate_limit(f"analyses:ip:{ip}", settings.RATE_LIMIT_ANALYSES_PER_HOUR_GUEST, 3600)

    title: Optional[str] = None
    content = payload.content
    final_url: Optional[str] = None
    publisher: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[datetime] = None

    if payload.input_type == "url":
        final_url, _, html = await fetch_url_safely(payload.content)
        extracted = extract_from_html(html, final_url)
        if len(extracted.content) < 30:
            raise AppError(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "URL_UNREACHABLE",
                "Could not extract enough readable article text from this URL. Please paste the article text instead.",
            )
        title, content = extracted.title, extracted.content
        publisher, author, published_at = extracted.publisher, extracted.author, extracted.published_at
    elif payload.input_type == "headline":
        title = content[:300]
    else:
        title = content.splitlines()[0][:200] if content else None

    language = _quick_language_detect(f"{title or ''} {content}")
    if language == "unsupported":
        raise AppError(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "UNSUPPORTED_LANGUAGE",
            "Only English (en) and Tamil (தமிழ்) content are currently supported.",
        )

    raw_guest_token: Optional[str] = None
    guest_hash: Optional[str] = None
    if user is None:
        raw_guest_token = generate_opaque_token("gt_")
        guest_hash = hash_token(raw_guest_token)

    submission = Submission(
        user_id=user.id if user else None,
        guest_token_hash=guest_hash,
        input_type=payload.input_type,
        url=final_url,
        title=title,
        content=content,
        language=language,
        content_hash=_sha256_text(content),
        publisher=publisher,
        author=author,
        published_at=published_at,
    )
    db.add(submission)
    await db.flush()

    analysis = Analysis(
        submission_id=submission.id,
        status="queued",
        current_stage=0,
        stage_details=[],
    )
    db.add(analysis)
    await db.commit()
    await db.refresh(analysis)
    background_tasks.add_task(run_analysis_pipeline, analysis.id, payload.force_reanalyze)

    return AnalysisQueuedResponse(
        id=analysis.id,
        status=analysis.status,
        guest_token=raw_guest_token,
        poll_url=f"{settings.API_V1_PREFIX}/analyses/{analysis.id}",
    )


@router.post("/analyses/upload", response_model=AnalysisQueuedResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_analysis(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    ip = get_client_ip(request)
    if user:
        await enforce_rate_limit(f"analyses:u:{user.id}", settings.RATE_LIMIT_ANALYSES_PER_HOUR_USER, 3600)
    else:
        await enforce_rate_limit(f"analyses:ip:{ip}", settings.RATE_LIMIT_ANALYSES_PER_HOUR_GUEST, 3600)

    # Read up to max_upload_bytes + 1 to reject oversized payloads early
    data = await file.read(settings.max_upload_bytes + 1)
    extracted = extract_from_upload(file.filename or "", data)
    language = _quick_language_detect(extracted.content)
    if language == "unsupported":
        raise AppError(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "UNSUPPORTED_LANGUAGE",
            "Only English (en) and Tamil (தமிழ்) documents are currently supported.",
        )

    raw_guest_token: Optional[str] = None
    guest_hash: Optional[str] = None
    if user is None:
        raw_guest_token = generate_opaque_token("gt_")
        guest_hash = hash_token(raw_guest_token)

    submission = Submission(
        user_id=user.id if user else None,
        guest_token_hash=guest_hash,
        input_type="file",
        original_filename=(file.filename or "")[:255],
        title=extracted.title,
        content=extracted.content,
        language=language,
        content_hash=_sha256_text(extracted.content),
    )
    db.add(submission)
    await db.flush()

    analysis = Analysis(submission_id=submission.id, status="queued", current_stage=0, stage_details=[])
    db.add(analysis)
    await db.commit()
    await db.refresh(analysis)
    background_tasks.add_task(run_analysis_pipeline, analysis.id, False)

    return AnalysisQueuedResponse(
        id=analysis.id,
        status=analysis.status,
        guest_token=raw_guest_token,
        poll_url=f"{settings.API_V1_PREFIX}/analyses/{analysis.id}",
    )


@router.get("/analyses/{analysis_id}", response_model=AnalysisReportResponse)
async def get_analysis(
    analysis_id: uuid.UUID,
    user: Optional[User] = Depends(get_optional_user),
    x_guest_token: Optional[str] = Header(default=None, alias="X-Guest-Token"),
    db: AsyncSession = Depends(get_db),
):
    analysis = await _load_analysis(db, analysis_id)
    _verify_access(analysis, user, x_guest_token)
    return _serialize_report(analysis)


@router.get("/analyses", response_model=PaginatedAnalysesResponse)
async def list_analyses(
    q: Optional[str] = Query(default=None, max_length=200),
    verdict: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None, alias="from"),
    date_to: Optional[datetime] = Query(default=None, alias="to"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    filters = [Submission.user_id == user.id]
    if q:
        pattern = f"%{q.strip()}%"
        filters.append(or_(Submission.title.ilike(pattern), Submission.content.ilike(pattern)))
    if verdict:
        filters.append(Analysis.verdict == verdict)
    if language:
        filters.append(Submission.language == language)
    if date_from:
        filters.append(Analysis.created_at >= date_from)
    if date_to:
        filters.append(Analysis.created_at <= date_to)

    total = (
        await db.execute(select(func.count(Analysis.id)).join(Submission).where(*filters))
    ).scalar_one()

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

    items = [
        AnalysisListItem(
            id=a.id,
            title=s.title,
            input_type=s.input_type,
            language=s.language,
            status=a.status,
            verdict=a.verdict,
            verdict_label=VERDICT_LABELS.get(a.verdict) if a.verdict else None,
            model_confidence=float(a.confidence) if a.confidence is not None else None,
            tags=a.tags or [],
            created_at=a.created_at,
            completed_at=a.completed_at,
        )
        for a, s in rows
    ]
    return PaginatedAnalysesResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("/analyses/{analysis_id}/cancel", response_model=MessageResponse)
async def cancel_analysis(
    analysis_id: uuid.UUID,
    user: Optional[User] = Depends(get_optional_user),
    x_guest_token: Optional[str] = Header(default=None, alias="X-Guest-Token"),
    db: AsyncSession = Depends(get_db),
):
    analysis = await _load_analysis(db, analysis_id)
    _verify_access(analysis, user, x_guest_token)
    if analysis.status not in ("queued", "processing"):
        raise AppError(status.HTTP_400_BAD_REQUEST, "INVALID_STATE", "Only queued or processing analyses can be cancelled.")
    analysis.status = "cancelled"
    analysis.completed_at = datetime.now(timezone.utc)
    await db.commit()
    return MessageResponse(message="Analysis cancelled.")


@router.post("/analyses/{analysis_id}/retry", response_model=AnalysisQueuedResponse, status_code=status.HTTP_202_ACCEPTED)
async def retry_analysis(
    analysis_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    user: Optional[User] = Depends(get_optional_user),
    x_guest_token: Optional[str] = Header(default=None, alias="X-Guest-Token"),
    db: AsyncSession = Depends(get_db),
):
    analysis = await _load_analysis(db, analysis_id)
    _verify_access(analysis, user, x_guest_token)
    if analysis.status not in ("failed", "cancelled"):
        raise AppError(status.HTTP_400_BAD_REQUEST, "INVALID_STATE", "Only failed or cancelled analyses can be retried.")
    analysis.status = "queued"
    analysis.current_stage = 0
    analysis.stage_details = []
    analysis.error_message = None
    analysis.retry_count += 1
    await db.commit()
    background_tasks.add_task(run_analysis_pipeline, analysis.id, True)
    return AnalysisQueuedResponse(
        id=analysis.id,
        status="queued",
        poll_url=f"{settings.API_V1_PREFIX}/analyses/{analysis.id}",
    )


@router.delete("/analyses/{analysis_id}", response_model=MessageResponse)
async def delete_analysis(
    analysis_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    analysis = await _load_analysis(db, analysis_id)
    if user.role != "admin" and analysis.submission.user_id != user.id:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You can only delete your own reports.")
    await db.delete(analysis.submission)
    await db.commit()
    return MessageResponse(message="Report deleted.")


@router.post("/analyses/{analysis_id}/feedback", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def submit_feedback(
    analysis_id: uuid.UUID,
    payload: FeedbackCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    analysis = await _load_analysis(db, analysis_id)
    if user.role != "admin" and analysis.submission.user_id != user.id:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Access denied.")
    db.add(
        Feedback(
            analysis_id=analysis.id,
            user_id=user.id,
            issue_type=payload.issue_type,
            reason=payload.reason.strip(),
            reference_url=payload.reference_url.strip() if payload.reference_url else None,
            status="pending",
        )
    )
    await db.commit()
    return MessageResponse(message="Feedback submitted to the administrator review queue.")
