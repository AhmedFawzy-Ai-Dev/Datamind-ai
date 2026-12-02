"""Compiled LangGraph for one analysis run, with capability routing.

Flow:
  input_validation -> classify_intent -> (route by capability)
     -> sql_agent | python_agent | ml_agent | finalize
     -> build_viz -> draft_answer -> validate -> finalize -> END
with a bounded validate->draft_answer retry loop and a MemorySaver checkpointer
(swap for langgraph-checkpoint-postgres in production for durable recovery).
"""

from __future__ import annotations

from collections.abc import Callable

import duckdb
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.config import Settings
from app.graph.nodes import Nodes
from app.graph.state import GraphState
from app.providers.base import LLMProvider
from app.retrieval.vector_store import Citation

_CAP_TO_NODE = {
    "data_query": "sql_agent",
    "statistics": "python_agent",
    "prediction": "ml_agent",
    "document": "rag_agent",
}


def _route_after_input(state: GraphState) -> str:
    return "finalize" if state.get("status") == "failed" else "classify_intent"


def _route_by_capability(state: GraphState) -> str:
    if state.get("needs_clarification"):
        return "finalize"
    return _CAP_TO_NODE.get(state.get("capability", ""), "finalize")


def _route_after_agent(state: GraphState) -> str:
    return "finalize" if state.get("agent_failed") else "build_viz"


def build_graph(
    provider: LLMProvider,
    con: duckdb.DuckDBPyConnection,
    schema: dict[str, str],
    table_name: str,
    settings: Settings,
    retriever: Callable[[str], list[Citation]] | None = None,
):
    nodes = Nodes(provider, con, schema, table_name, settings, retriever=retriever)
    g: StateGraph = StateGraph(GraphState)

    for name, fn in [
        ("input_validation", nodes.input_validation),
        ("classify_intent", nodes.classify_intent),
        ("sql_agent", nodes.sql_agent),
        ("python_agent", nodes.python_agent),
        ("ml_agent", nodes.ml_agent),
        ("rag_agent", nodes.rag_agent),
        ("build_viz", nodes.build_viz),
        ("draft_answer", nodes.draft_answer),
        ("validate", nodes.validate),
        ("finalize", nodes.finalize),
    ]:
        g.add_node(name, fn)

    g.add_edge(START, "input_validation")
    g.add_conditional_edges(
        "input_validation",
        _route_after_input,
        {"classify_intent": "classify_intent", "finalize": "finalize"},
    )
    g.add_conditional_edges(
        "classify_intent",
        _route_by_capability,
        {
            "sql_agent": "sql_agent",
            "python_agent": "python_agent",
            "ml_agent": "ml_agent",
            "rag_agent": "rag_agent",
            "finalize": "finalize",
        },
    )
    for agent in ("sql_agent", "python_agent", "ml_agent", "rag_agent"):
        g.add_conditional_edges(
            agent, _route_after_agent, {"build_viz": "build_viz", "finalize": "finalize"}
        )
    g.add_edge("build_viz", "draft_answer")
    g.add_edge("draft_answer", "validate")

    def _route_after_validate(state: GraphState) -> str:
        if state.get("validation", {}).get("grounded"):
            return "finalize"
        return (
            "draft_answer"
            if state.get("retry_count", 0) <= settings.max_retries_per_node
            else "finalize"
        )

    g.add_conditional_edges(
        "validate", _route_after_validate, {"draft_answer": "draft_answer", "finalize": "finalize"}
    )
    g.add_edge("finalize", END)

    return g.compile(checkpointer=MemorySaver())
