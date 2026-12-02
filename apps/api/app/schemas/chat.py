"""Chat request/response models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    # Optional override; otherwise the session's bound dataset is used.
    dataset_id: str | None = None


class ValidationInfo(BaseModel):
    grounded: bool = False
    checked: int = 0
    ungrounded: list[float] = Field(default_factory=list)
    detail: str = ""


class ChatResponse(BaseModel):
    run_id: str
    status: str
    answer: str
    intent: str | None = None
    needs_clarification: bool = False
    sql: str | None = None
    sql_explanation: str | None = None
    columns: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)
    row_count: int = 0
    validation: ValidationInfo | None = None
    citations: list[dict[str, Any]] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    chart_spec: dict[str, Any] | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
