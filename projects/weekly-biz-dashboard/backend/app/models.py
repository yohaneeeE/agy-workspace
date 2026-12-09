"""Pydantic models for API payloads, parsed records, and AI outputs."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class ExtractedMetric(BaseModel):
    """Normalized single business metric extracted from an email or file."""

    week_start: str = Field(..., description="ISO date (YYYY-MM-DD) for the Monday/start of the week")
    metric_name: str = Field(..., min_length=1, max_length=120)
    category: str = Field(default="General", max_length=80)
    value_num: Optional[float] = Field(default=None, description="Numeric value when parseable")
    value_text: str = Field(default="", description="Raw or formatted value text")
    unit: str = Field(default="", max_length=40)
    notes: str = Field(default="", max_length=500)


class ExtractedReport(BaseModel):
    """Structured output returned by AI or deterministic parsers."""

    week_start: str
    summary_hint: str = ""
    metrics: list[ExtractedMetric] = Field(default_factory=list)


class TextIngestRequest(BaseModel):
    """Payload for pasting or simulating an email body in test mode."""

    subject: str = Field(default="Weekly Business Update", max_length=200)
    sender: str = Field(default="manual-test@local", max_length=160)
    week_start: Optional[str] = Field(default=None, description="Optional YYYY-MM-DD override")
    body: str = Field(..., min_length=1)
    auto_sync_sheets: bool = True
    auto_analyze: bool = True


class AIAnalysisPayload(BaseModel):
    """Structured weekly executive summary and anomaly alerts."""

    summary: str
    highlights: list[str] = Field(default_factory=list)
    anomalies: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    """User question for the business data AI Q&A assistant."""

    question: str = Field(..., min_length=1, max_length=1500)
    week_start: Optional[str] = None


class ChatMessageOut(BaseModel):
    """Serialized chat history entry."""

    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: str


class AnalysisGenerateRequest(BaseModel):
    """Optional request body to regenerate analysis for a specific week."""

    week_start: Optional[str] = None
