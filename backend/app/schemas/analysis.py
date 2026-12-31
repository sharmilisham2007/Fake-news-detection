"""Pydantic v2 schemas for news submissions, analyses, reports, and feedback."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, Field, model_validator

VERDICT_LABELS = {
    "likely_credible": "Likely Credible",
    "potentially_misleading": "Potentially Misleading",
    "likely_false": "Likely False",
    "unverified": "Unverified / Insufficient Evidence",
}


class AnalysisCreateRequest(BaseModel):
    input_type: Literal["headline", "text", "url"]
    content: str = Field(..., min_length=1, max_length=20000)
    force_reanalyze: bool = False

    @model_validator(mode="after")
    def validate_by_type(self) -> "AnalysisCreateRequest":
        text = self.content.strip()
        if self.input_type == "headline" and not (10 <= len(text) <= 300):
            raise ValueError("Headline must be between 10 and 300 characters.")
        if self.input_type == "text" and not (50 <= len(text) <= 20000):
            raise ValueError("Article text must be between 50 and 20,000 characters.")
        if self.input_type == "url" and not (text.startswith("http://") or text.startswith("https://")):
            raise ValueError("URL must start with http:// or https://.")
        self.content = text
        return self


class AnalysisQueuedResponse(BaseModel):
    id: uuid.UUID
    status: str
    duplicate_of: Optional[uuid.UUID] = None
    guest_token: Optional[str] = None
    poll_url: str


class EvidenceOut(BaseModel):
    id: uuid.UUID
    provider: str
    source_name: str
    source_category: str
    url: str
    title: str
    excerpt: str
    stance: str
    similarity: float
    is_mock: bool = False
    published_at: Optional[datetime] = None
    retrieved_at: datetime

    model_config = {"from_attributes": True}


class ClaimOut(BaseModel):
    id: uuid.UUID
    claim_text: str
    claim_order: int
    check_worthiness: float
    status: str
    evidence: List[EvidenceOut] = []


class SubmissionSummary(BaseModel):
    input_type: str
    title: Optional[str] = None
    url: Optional[str] = None
    publisher: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[datetime] = None
    language: str
    is_recirculated: bool = False


class AnalysisReportResponse(BaseModel):
    id: uuid.UUID
    status: str
    progress: Dict[str, Any]
    submission: SubmissionSummary
    verdict: Optional[str] = None
    verdict_label: Optional[str] = None
    model_confidence: Optional[float] = None
    confidence_note: str = (
        "Reflects evidence agreement and model calibration — not the probability that the news is true."
    )
    tags: List[str] = []
    explanation: Optional[str] = None
    missing_evidence: List[str] = []
    sources_unavailable: List[str] = []
    claims: List[ClaimOut] = []
    disclaimer: str
    analyzed_at: Optional[datetime] = None
    created_at: datetime


class AnalysisListItem(BaseModel):
    id: uuid.UUID
    title: Optional[str]
    input_type: str
    language: str
    status: str
    verdict: Optional[str]
    verdict_label: Optional[str]
    model_confidence: Optional[float]
    tags: List[str]
    created_at: datetime
    completed_at: Optional[datetime]


class PaginatedAnalysesResponse(BaseModel):
    items: List[AnalysisListItem]
    total: int
    page: int
    page_size: int


class FeedbackCreateRequest(BaseModel):
    issue_type: Literal["verdict", "claim", "source", "explanation", "other"]
    reason: str = Field(..., min_length=10, max_length=2000)
    reference_url: Optional[str] = Field(None, max_length=1000)
