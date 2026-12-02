"""Typed LangGraph state for a single analysis run.

Nodes return partial updates; list fields are replaced wholesale by nodes that
read-then-extend, so last-write-wins merging is correct.
"""

from __future__ import annotations

from typing import Any, TypedDict


class GraphState(TypedDict, total=False):
    # identity
    run_id: str
    workspace_id: str
    session_id: str
    # input
    question: str
    dataset_id: str
    table_name: str
    schema: dict[str, str]
    # reasoning
    capability: str
    needs_clarification: bool
    clarification: str
    # agent output (unified evidence)
    agent: str
    agent_failed: bool
    evidence_summary: str
    grounded_numbers: list[float]
    metrics: dict[str, Any]
    chart_spec: dict[str, Any]
    # sql agent
    sql: str
    sql_explanation: str
    sql_failed: bool
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    # answer + validation
    answer_draft: str
    declared_claims: list[float]
    validation: dict[str, Any]
    retry_count: int
    # output
    final_answer: str
    citations: list[dict[str, Any]]
    # bookkeeping
    tool_calls: list[dict[str, Any]]
    errors: list[dict[str, Any]]
    tokens_in: int
    tokens_out: int
    cost_usd: float
    budget_exceeded: bool
    status: str  # succeeded | failed | needs_clarification
