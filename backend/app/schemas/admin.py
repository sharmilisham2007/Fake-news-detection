"""Pydantic v2 schemas for administration endpoints."""

from datetime import datetime
from typing import Any, Dict, Literal, Optional
import uuid

from pydantic import BaseModel, Field


class AdminUserUpdateRequest(BaseModel):
    status: Literal["active", "suspended"]


class SourceCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    domain: str = Field(..., min_length=3, max_length=255)
    category: Literal["official", "news", "fact_checker", "academic", "satire"]
    language: Literal["en", "ta", "multi"] = "en"
    reliability_weight: float = Field(0.80, ge=0.0, le=1.0)
    justification: str = Field(..., min_length=5, max_length=1000)


class SourceUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    category: Optional[Literal["official", "news", "fact_checker", "academic", "satire"]] = None
    language: Optional[Literal["en", "ta", "multi"]] = None
    reliability_weight: Optional[float] = Field(None, ge=0.0, le=1.0)
    justification: Optional[str] = Field(None, min_length=5, max_length=1000)
    enabled: Optional[bool] = None


class SourceOut(BaseModel):
    id: uuid.UUID
    name: str
    domain: str
    category: str
    language: str
    reliability_weight: float
    justification: str
    enabled: bool
    updated_at: datetime

    model_config = {"from_attributes": True}


class FlagReviewRequest(BaseModel):
    status: Literal["accepted", "dismissed"]
    review_note: str = Field(..., min_length=3, max_length=1000)


class ModelVersionOut(BaseModel):
    id: uuid.UUID
    task: str
    name: str
    version: str
    language: str
    dataset: Optional[str]
    licence: Optional[str]
    metrics: Dict[str, Any]
    active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
