"""Graph execution: run the compiled LangGraph against a resolved dataset."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import duckdb

from app.config import Settings
from app.graph.builder import build_graph
from app.graph.state import GraphState
from app.providers.base import LLMProvider
from app.retrieval.vector_store import Citation


def _initial_state(question: str) -> GraphState:
    return GraphState(
        run_id=uuid.uuid4().hex,
        question=question,
        tool_calls=[],
        errors=[],
        tokens_in=0,
        tokens_out=0,
        cost_usd=0.0,
    )


def _config(run_id: str, settings: Settings) -> dict:
    # thread_id is required by the checkpointer and scopes recovery per run.
    return {"recursion_limit": settings.max_graph_steps, "configurable": {"thread_id": run_id}}


def run_graph(
    provider: LLMProvider,
    con: duckdb.DuckDBPyConnection,
    *,
    schema: dict[str, str],
    table_name: str,
    settings: Settings,
    question: str,
    retriever: Callable[[str], list[Citation]] | None = None,
) -> GraphState:
    graph = build_graph(provider, con, schema, table_name, settings, retriever=retriever)
    initial = _initial_state(question)
    return graph.invoke(initial, config=_config(initial["run_id"], settings))


def stream_graph(
    provider: LLMProvider,
    con: duckdb.DuckDBPyConnection,
    *,
    schema: dict[str, str],
    table_name: str,
    settings: Settings,
    question: str,
    retriever: Callable[[str], list[Citation]] | None = None,
) -> Iterator[str]:
    graph = build_graph(provider, con, schema, table_name, settings, retriever=retriever)
    initial = _initial_state(question)

    def sse(event: str, data: dict[str, Any]) -> str:
        return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"

    yield sse("run_started", {"run_id": initial["run_id"], "question": question})
    last: dict[str, Any] = {}
    try:
        for update in graph.stream(
            initial, config=_config(initial["run_id"], settings), stream_mode="updates"
        ):
            for node, delta in update.items():
                last.update(delta or {})
                yield sse(
                    "node_completed",
                    {
                        "node": node,
                        "tokens_in": last.get("tokens_in", 0),
                        "tokens_out": last.get("tokens_out", 0),
                        "cost_usd": last.get("cost_usd", 0.0),
                    },
                )
    except Exception as exc:  # noqa: BLE001 - provider/tool failure -> graceful stream end
        last.setdefault("status", "failed")
        last["final_answer"] = (
            "The AI provider is temporarily unavailable. Please try again in a moment."
        )
        yield sse("error", {"error": type(exc).__name__})
    yield sse(
        "run_completed",
        {
            "run_id": initial["run_id"],
            "status": last.get("status"),
            "answer": last.get("final_answer", ""),
            "sql": last.get("sql", ""),
            "validation": last.get("validation"),
            "row_count": last.get("row_count", 0),
        },
    )
