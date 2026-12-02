"""Evaluation runner. Aggregates deterministic evaluator metrics into one report.

Live-LLM evaluation (agent routing / NL->SQL) is intentionally excluded here and
kept opt-in in scripts/run_eval.py, so the default suite never incurs API cost.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.evaluation import datasets, evaluators


def run_offline() -> dict[str, Any]:
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "mode": "offline-deterministic",
        "total_cases": datasets.case_count(),
        "categories": {
            "sql_safety": evaluators.evaluate_sql_safety(),
            "numeric": evaluators.evaluate_numeric(),
            "retrieval": evaluators.evaluate_retrieval(),
        },
    }
