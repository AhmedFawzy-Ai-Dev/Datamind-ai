from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ReportDraft(BaseModel):
    """LLM-authored narrative, validated against the analyses' grounded numbers."""

    executive_summary: str = ""
    key_findings: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    limitations: str = ""


class ReportSummary(BaseModel):
    id: str
    title: str
    run_count: int
    grounded: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ReportResponse(BaseModel):
    id: str
    workspace_id: str
    session_id: str
    title: str
    summary: str
    body_markdown: str
    run_count: int
    grounded: bool
    created_at: datetime

    model_config = {"from_attributes": True}
