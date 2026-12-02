"""Structured-output schemas the LLM must conform to."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Capability = Literal["data_query", "statistics", "prediction", "document", "unsupported"]


class IntentDecision(BaseModel):
    capability: Capability = "data_query"
    needs_clarification: bool = False
    clarification: str = Field(default="", description="Question to ask when ambiguous.")
    rationale: str = ""


class SQLGeneration(BaseModel):
    sql: str = ""
    explanation: str = Field(default="", description="Plain-language description of the query.")


class AnalysisChoice(BaseModel):
    method: Literal[
        "describe", "missing_values", "correlation", "group_aggregate", "outliers", "t_test"
    ] = "describe"
    columns: list[str] = Field(default_factory=list)
    group_by: str = ""
    metric: str = ""
    agg: Literal["sum", "mean", "min", "max", "count", "median"] = "sum"
    column: str = ""
    group_col: str = ""
    rationale: str = ""


class MLChoice(BaseModel):
    task: Literal["regression", "classification", "clustering", "anomaly_detection", "forecast"] = (
        "regression"
    )
    target: str = ""
    features: list[str] = Field(default_factory=list)
    k: int = 3
    time_col: str = ""
    value_col: str = ""
    rationale: str = ""


class NumericClaim(BaseModel):
    label: str
    value: float


class AnswerDraft(BaseModel):
    answer: str = ""
    claims: list[NumericClaim] = Field(
        default_factory=list, description="Every numeric figure stated in the answer."
    )
