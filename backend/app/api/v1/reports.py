"""Share link and PDF export routes (FR-REP-01..03)."""

from datetime import datetime, timedelta, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, Header, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.analyses import _load_analysis, _serialize_report, _verify_access
from app.api.v1.deps import get_current_user, get_optional_user
from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import generate_opaque_token, hash_token
from app.db.models import Analysis, Claim, ShareLink, User
from app.db.session import get_db
from app.schemas.analysis import AnalysisReportResponse
from app.schemas.auth import MessageResponse
from app.services.pdf_service import render_pdf_bytes

router = APIRouter(tags=["Reports"])


class ShareCreateRequest(BaseModel):
    expires_in_days: int = Field(default=30, ge=1, le=365)


@router.get("/analyses/{analysis_id}/pdf")
async def download_pdf(
    analysis_id: uuid.UUID,
    user: Optional[User] = Depends(get_optional_user),
    x_guest_token: Optional[str] = Header(default=None, alias="X-Guest-Token"),
    db: AsyncSession = Depends(get_db),
):
    analysis = await _load_analysis(db, analysis_id)
    _verify_access(analysis, user, x_guest_token)
    pdf_bytes = render_pdf_bytes(analysis)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="verification-report-{str(analysis.id)[:8]}.pdf"'},
    )


@router.post("/analyses/{analysis_id}/share", status_code=status.HTTP_201_CREATED)
async def create_share_link(
    analysis_id: uuid.UUID,
    payload: ShareCreateRequest = ShareCreateRequest(),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    analysis = await _load_analysis(db, analysis_id)
    if user.role != "admin" and analysis.submission.user_id != user.id:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Only the report owner can create a share link.")

    raw_token = generate_opaque_token("sh_")
    expires_at = datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days)
    db.add(
        ShareLink(
            analysis_id=analysis.id,
            created_by=user.id,
            token_hash=hash_token(raw_token),
            expires_at=expires_at,
            revoked=False,
        )
    )
    await db.commit()
    return {
        "token": raw_token,
        "url": f"{settings.FRONTEND_URL}/share/{raw_token}",
        "expires_at": expires_at.isoformat(),
    }


@router.delete("/share/{token}", response_model=MessageResponse)
async def revoke_share_link(
    token: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    link = (await db.execute(select(ShareLink).where(ShareLink.token_hash == hash_token(token)))).scalar_one_or_none()
    if link is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Share link not found.")
    if user.role != "admin" and link.created_by != user.id:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You can only revoke your own share links.")
    link.revoked = True
    link.revoked_at = datetime.now(timezone.utc)
    await db.commit()
    return MessageResponse(message="Share link revoked.")


@router.get("/share/{token}", response_model=AnalysisReportResponse)
async def get_shared_report(token: str, db: AsyncSession = Depends(get_db)):
    now = datetime.now(timezone.utc)
    link = (await db.execute(select(ShareLink).where(ShareLink.token_hash == hash_token(token)))).scalar_one_or_none()
    if link is None or link.revoked or link.expires_at < now:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "This shared report link is invalid, expired, or has been revoked.")

    # Properly eager-load claims -> evidence_items without exposing submitter user PII
    stmt = (
        select(Analysis)
        .options(
            selectinload(Analysis.submission),
            selectinload(Analysis.claims).selectinload(Claim.evidence_items),
        )
        .where(Analysis.id == link.analysis_id)
    )
    analysis = (await db.execute(stmt)).scalar_one_or_none()
    if analysis is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Report not found.")
    return _serialize_report(analysis)
