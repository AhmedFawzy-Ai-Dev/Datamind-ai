"""Execution-budget accounting helpers (bounded orchestration)."""

from __future__ import annotations

from app.graph.state import GraphState
from app.providers.base import Usage


def apply_usage(state: GraphState, usage: Usage) -> dict[str, object]:
    """Return state-update dict accumulating token/cost usage."""
    return {
        "tokens_in": state.get("tokens_in", 0) + usage.input_tokens,
        "tokens_out": state.get("tokens_out", 0) + usage.output_tokens,
        "cost_usd": round(state.get("cost_usd", 0.0) + usage.cost_usd, 8),
    }


def over_budget(state: GraphState, *, max_tokens: int, max_cost: float) -> bool:
    tokens = state.get("tokens_in", 0) + state.get("tokens_out", 0)
    return tokens > max_tokens or state.get("cost_usd", 0.0) > max_cost
