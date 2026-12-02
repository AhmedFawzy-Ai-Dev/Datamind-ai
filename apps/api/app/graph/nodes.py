"""Graph node implementations.

Deterministic nodes (input validation, routing, viz building, validation,
finalize) make no LLM call. The supervisor and the three specialist agents go
through the provider abstraction and accumulate token/cost usage.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import duckdb

from app.agents.ml_agent import run_ml_agent
from app.agents.prompts import ANSWER_SYSTEM, RAG_ANSWER_SYSTEM
from app.agents.python_agent import run_python_agent
from app.agents.rag_agent import run_rag_agent
from app.agents.sql_agent import run_sql_agent
from app.agents.supervisor import classify_intent
from app.config import Settings
from app.graph.budgets import apply_usage
from app.graph.state import GraphState
from app.providers.base import LLMProvider
from app.retrieval.vector_store import Citation
from app.schemas.llm import AnswerDraft
from app.security.validation import grounded_value_set, validate_numeric_grounding
from app.tools.results import ToolResult
from app.tools.viz_tools import build_chart_spec, validate_chart_spec

ANALYSIS_ROW_CAP = 500_000


def _results_block(columns: list[str], rows: list[list[Any]], limit: int = 30) -> str:
    if not columns:
        return ""
    header = " | ".join(str(c) for c in columns)
    lines = [header, "-" * len(header)]
    for row in rows[:limit]:
        lines.append(" | ".join("" if v is None else str(v) for v in row))
    more = f"\n... ({len(rows) - limit} more rows)" if len(rows) > limit else ""
    return "\n".join(lines) + more


class Nodes:
    def __init__(
        self,
        provider: LLMProvider,
        con: duckdb.DuckDBPyConnection,
        schema: dict[str, str],
        table_name: str,
        settings: Settings,
        retriever: Callable[[str], list[Citation]] | None = None,
    ) -> None:
        self.provider = provider
        self.con = con
        self.schema = schema
        self.table_name = table_name
        self.s = settings
        self.retriever = retriever

    def _df(self):
        return self.con.execute(
            f'SELECT * FROM "{self.table_name}" LIMIT {ANALYSIS_ROW_CAP}'
        ).fetchdf()

    # ---- deterministic ----
    def input_validation(self, state: GraphState) -> dict[str, Any]:
        q = (state.get("question") or "").strip()
        if not q:
            return {"status": "failed", "errors": [{"stage": "input", "msg": "Question is empty."}]}
        if not self.schema or not self.table_name:
            return {
                "status": "failed",
                "errors": [{"stage": "input", "msg": "Dataset is not available."}],
            }
        return {"retry_count": 0}

    # ---- LLM: capability classification ----
    def classify_intent(self, state: GraphState) -> dict[str, Any]:
        res = classify_intent(
            self.provider, question=state["question"], table=self.table_name, schema=self.schema
        )
        d = res.value
        upd = apply_usage(state, res.usage)
        upd.update(
            {
                "capability": d.capability,
                "needs_clarification": d.needs_clarification,
                "clarification": d.clarification,
            }
        )
        return upd

    # ---- specialist agents ----
    def sql_agent(self, state: GraphState) -> dict[str, Any]:
        result = run_sql_agent(
            self.provider,
            self.con,
            question=state["question"],
            table_name=self.table_name,
            schema=self.schema,
            max_rows=self.s.sql_max_rows,
            max_retries=self.s.max_retries_per_node,
        )
        upd = apply_usage(state, result.usage)
        upd["tool_calls"] = state.get("tool_calls", []) + result.tool_calls
        upd["agent"] = "sql"
        if not result.ok:
            upd.update(
                {
                    "agent_failed": True,
                    "sql_failed": True,
                    "errors": state.get("errors", []) + [{"stage": "sql", "msg": result.error}],
                }
            )
            return upd
        grounded = grounded_value_set(result.columns, result.rows)
        upd.update(
            {
                "agent_failed": False,
                "sql_failed": False,
                "sql": result.executed_sql,
                "sql_explanation": result.explanation,
                "columns": result.columns,
                "rows": result.rows,
                "row_count": result.row_count,
                "evidence_summary": "Query results:\n"
                + _results_block(result.columns, result.rows),
                "grounded_numbers": grounded,
            }
        )
        return upd

    def python_agent(self, state: GraphState) -> dict[str, Any]:
        result, usage, error = run_python_agent(
            self.provider,
            self._df(),
            schema=self.schema,
            table=self.table_name,
            question=state["question"],
        )
        return self._evidence_update(state, result, usage, error, agent="python")

    def ml_agent(self, state: GraphState) -> dict[str, Any]:
        result, usage, error = run_ml_agent(
            self.provider,
            self._df(),
            schema=self.schema,
            table=self.table_name,
            question=state["question"],
        )
        return self._evidence_update(state, result, usage, error, agent="ml")

    def rag_agent(self, state: GraphState) -> dict[str, Any]:
        if self.retriever is None:
            return {
                "agent": "rag",
                "agent_failed": True,
                "errors": state.get("errors", [])
                + [{"stage": "rag", "msg": "No documents available."}],
            }
        summary, numbers, citations, error = run_rag_agent(self.retriever, state["question"])
        if error:
            return {
                "agent": "rag",
                "agent_failed": True,
                "errors": state.get("errors", []) + [{"stage": "rag", "msg": error}],
            }
        return {
            "agent": "rag",
            "agent_failed": False,
            "evidence_summary": summary,
            "grounded_numbers": numbers,
            "citations": [
                {
                    "type": "document",
                    "document_id": c.document_id,
                    "document_name": c.document_name,
                    "chunk_id": c.chunk_id,
                    "score": c.score,
                    "snippet": c.text[:240],
                }
                for c in citations
            ],
        }

    def _evidence_update(
        self, state: GraphState, result: ToolResult | None, usage, error: str, *, agent: str
    ) -> dict[str, Any]:
        upd = apply_usage(state, usage)
        upd["agent"] = agent
        if error or result is None:
            upd.update(
                {
                    "agent_failed": True,
                    "errors": state.get("errors", []) + [{"stage": agent, "msg": error}],
                }
            )
            return upd
        upd.update(
            {
                "agent_failed": False,
                "evidence_summary": result.summary,
                "grounded_numbers": result.numbers,
                "columns": result.columns,
                "rows": result.rows,
                "metrics": result.metrics,
            }
        )
        return upd

    # ---- deterministic visualization ----
    def build_viz(self, state: GraphState) -> dict[str, Any]:
        columns, rows = state.get("columns", []), state.get("rows", [])
        spec = build_chart_spec(columns, rows)
        if spec is None:
            return {}
        grounded = state.get("grounded_numbers", []) or grounded_value_set(columns, rows)
        ok, _ = validate_chart_spec(spec, grounded)
        return {"chart_spec": spec.model_dump()} if ok else {}

    # ---- LLM: draft answer ----
    def draft_answer(self, state: GraphState) -> dict[str, Any]:
        strict = ""
        if state.get("retry_count", 0) > 0:
            strict = (
                "\n\nIMPORTANT: your previous answer contained a number not present in the "
                "evidence. Use ONLY values that appear in the evidence below."
            )
        user = f"Question: {state['question']}\n\nEvidence:\n{state.get('evidence_summary', '')}{strict}"
        system = RAG_ANSWER_SYSTEM if state.get("capability") == "document" else ANSWER_SYSTEM
        res = self.provider.structured(
            purpose="answer", system=system, user=user, schema=AnswerDraft
        )
        upd = apply_usage(state, res.usage)
        upd.update(
            {
                "answer_draft": res.value.answer,
                "declared_claims": [c.value for c in res.value.claims],
            }
        )
        return upd

    # ---- deterministic validation gate ----
    def validate(self, state: GraphState) -> dict[str, Any]:
        report = validate_numeric_grounding(
            state.get("answer_draft", ""),
            state.get("columns", []),
            state.get("rows", []),
            declared=state.get("declared_claims", []),
            grounded_numbers=state.get("grounded_numbers", []),
        )
        upd: dict[str, Any] = {
            "validation": {
                "grounded": report.grounded,
                "checked": report.checked,
                "ungrounded": report.ungrounded,
                "detail": report.detail,
            }
        }
        if not report.grounded:
            upd["retry_count"] = state.get("retry_count", 0) + 1
        return upd

    # ---- deterministic finalize ----
    def finalize(self, state: GraphState) -> dict[str, Any]:
        citations: list[dict[str, Any]] = list(state.get("citations", []))  # RAG sources
        if state.get("sql"):
            citations.append({"type": "sql", "query": state["sql"]})
        if state.get("metrics"):
            citations.append({"type": "metrics", "detail": state["metrics"]})

        if state.get("status") == "failed":
            msg = "; ".join(e.get("msg", "") for e in state.get("errors", [])) or "Request failed."
            return {"final_answer": f"I couldn't complete this request: {msg}", "status": "failed"}

        if state.get("needs_clarification"):
            return {
                "final_answer": state.get("clarification") or "Could you clarify your question?",
                "status": "needs_clarification",
            }

        if state.get("capability") == "unsupported":
            return {
                "final_answer": "That question can't be answered from this dataset.",
                "status": "failed",
            }

        if state.get("agent_failed"):
            return {
                "final_answer": (
                    "I started the analysis but it could not be completed safely, so I won't guess. "
                    "Please refine the question."
                ),
                "status": "failed",
                "citations": citations,
            }

        validation = state.get("validation", {})
        if validation.get("grounded"):
            return {
                "final_answer": state.get("answer_draft", ""),
                "status": "succeeded",
                "citations": citations,
            }

        return {
            "final_answer": (
                "I verified the numbers against the computed results and could not ground a "
                "narrative answer, so I'm returning the evidence instead (no figures invented). "
                f"Validation note: {validation.get('detail', '')}"
            ),
            "status": "succeeded",
            "citations": citations,
        }
